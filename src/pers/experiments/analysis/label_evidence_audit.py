"""Read-only Validation provenance follow-up: missing identity and outside catalog."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import gzip
import json
from pathlib import Path
import re

import duckdb
import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _reference, _environment, source_files
from pers.data.datasets import _exact_keys, _path, _problem, _json, _sha
from pers.data.freeze import _reference as _data_reference
from pers.data.run_inputs import _verified_validation
from pers.data.temporal import _choose, _choose_calendar, _query_rows
from pers.evaluation.labels import _label_reader
from pers.evaluation.run_inputs import load_validation_labels
from pers.experiments.analysis.acmsguru_replay import replay_user, verified_keys
from pers.experiments.analysis.temporal_label_audit import _first_rejection, _write
from pers.recommendation.candidates import _read_view, _build_candidates


def raw_identity(sub):
    """Classify observed key fields. Hints never become repaired identities."""
    problem=sub.get('problem') or {}
    if not isinstance(problem,dict):raise ValueError('raw problem is not an object')
    cid,index=problem.get('contestId'),problem.get('index')
    try:pid=_problem(problem)
    except ValueError:pid=None;category='raw_invalid_key_fields'
    else:
        if pid is not None:category='raw_valid_key_normalized_missing'
        elif cid is None and problem.get('problemsetName'):category='named_problemset_without_contest_id'
        elif cid is None and index is None:category='raw_missing_both_key_fields'
        elif cid is None:
            category=('top_level_contest_id_hint_requires_review'
                if type(sub.get('contestId')) is int and sub['contestId']>0 and isinstance(index,str) and index
                else 'raw_missing_contest_id')
        else:category='raw_missing_index'
    return dict(category=category,raw_problem_id=pid,raw_contest_id=cid,raw_index=index,raw_name=problem.get('name'),
        raw_problemset_name=problem.get('problemsetName'),top_level_contest_id=sub.get('contestId'),
        raw_rating=problem.get('rating'),automatic_repair_applied=False)


def match_raw_payload(compressed,targets,window_end):
    body=json.loads(gzip.decompress(compressed))
    if body.get('status')!='OK' or not isinstance(body.get('result'),list):
        raise ValueError('raw user.status envelope required')
    end=utc_datetime(window_end,'Validation end')
    ids={sid for sid,_ in targets};found={}
    for sub in body['result']:
        if sub.get('id') not in ids:continue  # do not inspect unrelated future submissions
        timestamp=sub.get('creationTimeSeconds')
        if timestamp is not None:
            if type(timestamp) is not int or timestamp<0:raise ValueError('invalid raw event time')
            if datetime.fromtimestamp(timestamp,timezone.utc)>=end:
                raise ValueError('target raw submission reaches Validation end')
        key=(sub['id'],_sha(_json(sub).encode()))
        if key in targets:found[key]=raw_identity(sub)
    if set(found)!=set(targets):raise ValueError('target raw submission payload checksum mismatch')
    return found


def classify_outside(cutoff,earliest_event,archive_before,calendar):
    cutoff=utc_datetime(cutoff,'cutoff')
    earliest=utc_datetime(earliest_event,'earliest event') if earliest_event is not None else None
    before=bool(archive_before) or earliest is not None and earliest<cutoff
    start=end=None
    if calendar and calendar.get('start_time') is not None:
        start=utc_datetime(calendar['start_time'],'contest start')
        duration=calendar.get('duration_seconds')
        if type(duration) is int and duration>0:end=start+timedelta(seconds=duration)
    if before and start is not None and start>=cutoff:category='conflicting_time_evidence'
    elif before:category='pre_cutoff_presence_evidence'
    elif start is not None and start>=cutoff:category='contest_starts_at_or_after_cutoff'
    elif end is not None and end<cutoff:category='contest_ended_before_cutoff_only'
    elif end is not None:category='contest_spans_cutoff_or_not_ended'
    else:category='insufficient_time_evidence'
    return dict(category=category,submission_before_cutoff=earliest is not None and earliest<cutoff,
        earlier_archive_presence=bool(archive_before),
        earliest_observed_submission_event=earliest.isoformat() if earliest else None,
        contest_start=start.isoformat() if start else None,contest_end=end.isoformat() if end else None,
        calendar_observed_time=calendar.get('observed_time') if calendar else None,
        historical_availability_proven=False)


def _selected(rows,cutoff,end):
    groups=defaultdict(list)
    for row in rows:
        if row['event_time'] is not None and utc_datetime(row['event_time'],'event')>=end:
            raise ValueError('observed rows reach Validation end')
        if row['problem_id'] and row['event_time'] is not None and row['attribution_verified']:
            groups[row['submission_id']].append(row)
    by_problem=defaultdict(list)
    for versions in groups.values():
        if len({(r['problem_id'],r['event_time']) for r in versions})!=1:
            raise ValueError('conflicting label submission identity')
        row,_=_choose(versions,cutoff);by_problem[row['problem_id']].append(row)
    return by_problem


def _load_funnel(path,pins):
    manifest=json.loads(path.read_text(encoding='utf-8'))
    if (manifest.get('status')!='complete'
        or manifest.get('artifact_kind')!='temporal_validation_label_funnel_audit'
        or manifest.get('test_labels_loaded') is not False
        or set(manifest.get('outputs',{}))!={'report.md','summary.json','per_user.json'}):
        raise ValueError('completed Validation funnel required')
    for name,sha in manifest['outputs'].items():
        p=path.parent/name
        if _digest(p)!=sha:raise ValueError('funnel output checksum mismatch')
        pins[p]=sha
    summary=json.loads((path.parent/'summary.json').read_text(encoding='utf-8'))
    users=json.loads((path.parent/'per_user.json').read_text(encoding='utf-8'))
    if summary.get('baseline_label_parity') is not True:raise ValueError('funnel baseline parity required')
    return manifest,summary,users


def _raw_missing(sources,cohort,cutoff,end,root,*,include_training_evidence=False):
    """Open only raw files referenced by bounded missing-key observations."""
    boundary=cutoff.observed_through
    columns = (' ,v.observed_time, v.verdict, v.train_eligible_type, o.attribution_verified'
               if include_training_evidence else '')
    with duckdb.connect() as db:
        rows=list(_query_rows(db,f'''SELECT to_json(t) FROM (SELECT o.user_id,v.submission_id,v.version_id,v.event_time,
            v.payload_sha256,o.source_reference{columns} FROM read_parquet(?) v
            JOIN read_parquet(?) o USING(version_id)
            WHERE (v.problem_id IS NULL OR v.problem_id='') AND v.observed_time<=?::TIMESTAMPTZ
            AND (v.event_time IS NULL OR v.event_time<?::TIMESTAMPTZ)
            AND o.user_id IN (SELECT unnest(?)) ORDER BY o.source_reference,o.user_id,v.submission_id) t''',
            [str(sources.tables['submission_versions']),str(sources.tables['submission_observations']),
             boundary.isoformat(),end.isoformat(),list(cohort)]))
    files=defaultdict(list)
    for row in rows:files[_path(root,row['source_reference'])].append(row)
    result=[]
    for path,observations in sorted(files.items(),key=lambda pair:str(pair[0])):
        if path not in sources.inputs or _digest(path)!=sources.inputs[path]:
            raise ValueError('target raw source not pinned or changed')
        targets={(r['submission_id'],r['payload_sha256']) for r in observations}
        matched=match_raw_payload(path.read_bytes(),targets,end)
        for row in observations:
            result.append({**row, 'source_reference': record_path(path,root),
                           **matched[(row['submission_id'],row['payload_sha256'])]})
    return result


def _known_versions(sources, missing, view, end):
    ids = sorted({row['submission_id'] for row in missing})
    if not ids:
        return set()
    with duckdb.connect() as db:
        return {sid for sid, in db.execute(
            """SELECT DISTINCT submission_id FROM read_parquet(?)
            WHERE submission_id IN (SELECT unnest(?))
            AND problem_id IS NOT NULL AND problem_id <> ''
            AND observed_time <= ?::TIMESTAMPTZ
            AND (event_time IS NULL OR event_time < ?::TIMESTAMPTZ)""",
            [str(sources.tables['submission_versions']), ids,
             view.observed_through.isoformat(), end.isoformat()]).fetchall()}


def run_audit(config_path):
    path=Path(config_path).resolve();root=config_root(path)
    data=yaml.safe_load(path.read_text(encoding='utf-8'))
    optional = tuple(key for key in ('replay_acmsguru', 'compare_contest')
                     if isinstance(data, dict) and key in data)
    _exact_keys(data,('schema_version','run_id','output_root','run_config','label_policy','funnel_manifest',
        'expected_freeze_id','expected_users',*optional),'label evidence config')
    replay = data.get('replay_acmsguru', False)
    compare_contest = data.get('compare_contest', False)
    if (data['schema_version']!='0.1' or not isinstance(data['run_id'],str)
        or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',data['run_id'])
        or type(data['expected_users']) is not int or data['expected_users']<1 or type(replay) is not bool):
        raise ValueError('invalid label evidence config')
    if type(compare_contest) is not bool or (compare_contest and not replay):
        raise ValueError('contest comparison requires acmsguru replay')
    output=resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()):raise ValueError('audit output escapes workspace')
    if output.exists():raise ValueError('audit output already exists')
    refs={name:_reference(root,data[name],name) for name in ('run_config','label_policy','funnel_manifest')}
    pins={path:_digest(path),**{p:sha for p,sha in refs.values()}}
    sources={p:_digest(p) for p in source_files()}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pins,**sources}.items()):
            raise ValueError('audit input/source checksum mismatch')
    verify();started=datetime.now(timezone.utc).isoformat();environment=_environment(root)
    features,recipe,recipe_root,frozen=_verified_validation(refs['run_config'][0])
    if features.freeze_id!=data['expected_freeze_id'] or len(features.user_ids)!=data['expected_users']:
        raise ValueError('audit frozen cohort mismatch')
    end=utc_datetime(frozen['cutoffs']['t_test'],'Validation end');view=features.as_of
    policy=yaml.safe_load(refs['label_policy'][0].read_text(encoding='utf-8'))
    if utc_datetime(policy['window_end'],'policy end')!=end:
        raise ValueError('audit must use Validation only, never temporal Test')
    fm,fs,fu=_load_funnel(refs['funnel_manifest'][0],pins)
    expected_funnel={r['user_id']:r for r in fu}
    if (fm.get('context_id')!=features.context_id or fm.get('freeze_id')!=features.freeze_id
        or len(expected_funnel)!=len(fu) or set(expected_funnel)!=set(features.user_ids)
        or utc_datetime(fs['cutoff'],'funnel cutoff')!=view.cutoff or utc_datetime(fs['window_end'],'funnel end')!=end):
        raise ValueError('funnel context/cohort/window mismatch')
    tables=_read_view(view,include_events=False);historical={r['problem_id'] for r in tables['problems']}
    norm,publication=_data_reference(recipe_root,recipe['normalized_manifest'],{})
    pins[norm]=recipe['normalized_manifest']['sha256'];snapshot=SnapshotManifest.from_dict(publication['contract'])
    expected={r.user_id:(r.candidate_set_id,set(r.problem_ids),set(r.sensitivity_problem_ids))
        for r in load_validation_labels(refs['run_config'][0],expected_context_id=features.context_id).labels}
    history=defaultdict(list)
    with duckdb.connect() as db:
        for user,pid,verdict in db.execute("SELECT DISTINCT user_id,problem_id,verdict FROM read_parquet(?) "
            "WHERE verdict IN ('OK','SKIPPED')",[str(view.views['events'])]).fetchall():
            history[user].append(dict(user_id=user,problem_id=pid,verdict=verdict))
    outside=Counter();ambiguous=Counter();earliest={};observed_missing=Counter()
    print('Auditing bounded raw identity and catalog time evidence; no repair, train or Test.',flush=True)
    replay_rows = []
    with _label_reader(snapshot,view.cutoff,end,refs['label_policy'][0]) as (_,_,build):
        missing = _raw_missing(build.sources,features.user_ids,view,end,root)
        keys = verified_keys(missing, _known_versions(build.sources, missing, view, end)) if replay else {}
        for index,user in enumerate(features.user_ids,1):
            candidate=_build_candidates(view,user,None,{**tables,'events':history[user]});labels=build(candidate)
            if (candidate.candidate_set_id,set(labels.problem_ids),set(labels.sensitivity_problem_ids))!=expected[user]:
                raise ValueError('labels differ from frozen Validation')
            rows=list(build.observed_rows(user))  # reused by missing counts and first-AC selection
            observed_missing[user]=sum(not r['problem_id'] for r in rows)
            selected=_selected(rows,view.cutoff,end)
            first={p for p,events in selected.items() if _first_rejection(events,view.cutoff) is None}
            target=first-historical;baseline=expected_funnel[user]
            if (len(first)!=baseline['stages']['first_ac_practice']
                or len(target)!=baseline['candidate_rejections'].get('outside_historical_catalog',0)
                or observed_missing[user]!=baseline['row_diagnostics'].get('missing_problem_rows',0)):
                raise ValueError('evidence population differs from frozen funnel: '+str(dict(
                    first=len(first),expected_first=baseline['stages']['first_ac_practice'],
                    outside=len(target),expected_outside=baseline['candidate_rejections'].get('outside_historical_catalog',0),
                    missing=observed_missing[user],expected_missing=baseline['row_diagnostics'].get('missing_problem_rows',0))))
            if replay:
                replay_rows.append(replay_user(rows, candidate, labels, keys, first,
                                               compare_contest=compare_contest))
            outside.update(target)
            ambiguous.update(p for p in target if labels.exclusion_reasons.get(p)=='incomplete_or_ambiguous_history')
            for pid,events in selected.items():
                when=min(utc_datetime(r['event_time'],'event') for r in events)
                earliest[pid]=min(earliest.get(pid,when),when)
            if index%100==0 or index==len(features.user_ids):
                print(f'Evidence {index}/{len(features.user_ids)} users; frozen/funnel parity matched.',flush=True)
        raw_counts=Counter(r['user_id'] for r in missing)
        if any(raw_counts[u]!=observed_missing[u] for u in features.user_ids):
            raise ValueError('raw provenance missing-row population differs from funnel')
        with duckdb.connect() as db:
            calendars=list(_query_rows(db,'SELECT to_json(t) FROM read_parquet(?) t WHERE observed_time<=?::TIMESTAMPTZ',
                [str(build.sources.tables['contest_versions']),view.observed_through.isoformat()]))
            archived={p for p, in db.execute("SELECT DISTINCT problem_id FROM read_parquet(?) WHERE source_kind='wayback' "
                'AND available_time<?::TIMESTAMPTZ AND observed_time<=?::TIMESTAMPTZ',
                [str(build.sources.tables['problem_versions']),view.cutoff.isoformat(),view.observed_through.isoformat()]).fetchall()}
            current={p for p, in db.execute("SELECT DISTINCT problem_id FROM read_parquet(?) WHERE source_kind='current_api' "
                'AND observed_time<=?::TIMESTAMPTZ',[str(build.sources.tables['problem_versions']),view.observed_through.isoformat()]).fetchall()}
        groups=defaultdict(list)
        for row in calendars:groups[row['contest_id']].append(row)
        calendar={cid:_choose_calendar(events,view.observed_through+timedelta(microseconds=1))[0] for cid,events in groups.items()}
        evidence=[]
        for pid,count in sorted(outside.items()):
            cid=int(pid.split('/')[0])
            evidence.append(dict(problem_id=pid,pairs=count,ambiguous_history_pairs=ambiguous[pid],
                current_api_metadata_present=pid in current,
                **classify_outside(view.cutoff,earliest.get(pid),pid in archived,calendar.get(cid))))
        pins.update(build.sources.inputs)
    final=load_validation_labels(refs['run_config'][0],expected_context_id=features.context_id)
    if {r.user_id:(r.candidate_set_id,set(r.problem_ids),set(r.sensitivity_problem_ids)) for r in final.labels}!=expected:
        raise ValueError('frozen Validation changed during audit')
    _read_view(view,include_events=False);verify()
    categories=defaultdict(lambda:dict(problems=0,pairs=0,ambiguous_history_pairs=0))
    for row in evidence:
        for key,value in [('problems',1),('pairs',row['pairs']),('ambiguous_history_pairs',row['ambiguous_history_pairs'])]:
            categories[row['category']][key]+=value
    summary=dict(frozen_label_parity=True,funnel_parity=True,users=len(features.user_ids),
        cutoff=view.cutoff.isoformat(),window_end=end.isoformat(),observed_through=view.observed_through.isoformat(),
        missing_identity=dict(observations=len(missing),users=len(raw_counts),
            unique_submissions=len({r['submission_id'] for r in missing}),
            unique_versions=len({r['version_id'] for r in missing}),
            categories_by_observation=dict(sorted(Counter(r['category'] for r in missing).items()))),
        outside_catalog=dict(pairs=sum(outside.values()),unique_problems=len(outside),
            ambiguous_history_pairs=sum(ambiguous.values()),categories=dict(sorted(categories.items()))),
        test_labels_loaded=False,automatic_repair_applied=False,labels_or_candidates_changed=False)
    if replay:
        remaining = Counter()
        for row in replay_rows:
            remaining.update(row['remaining_rejections'])
        added = sum(row['added_labels'] for row in replay_rows)
        ambiguous_pairs = sum(row['ambiguous_first_practice_pairs'] for row in replay_rows)
        resolved = sum(row['resolved_observations'] for row in replay_rows)
        if added + sum(remaining.values()) != ambiguous_pairs:
            raise ValueError('acmsguru replay counts do not reconcile')
        summary['acmsguru_validation_replay'] = dict(
            resolved_observations=resolved, unresolved_observations=len(missing)-resolved,
            resolved_submissions=len({sid for sid, _ in keys}), ambiguous_first_practice_pairs=ambiguous_pairs,
            baseline_labels=sum(row['baseline_labels'] for row in replay_rows),
            replayed_labels=sum(row['replayed_labels'] for row in replay_rows), added_labels=added,
            baseline_users=sum(row['baseline_labels'] > 0 for row in replay_rows),
            replayed_users=sum(row['replayed_labels'] > 0 for row in replay_rows),
            newly_labelled_users=sum(row['baseline_labels'] == 0 < row['replayed_labels'] for row in replay_rows),
            remaining_rejections=dict(sorted(remaining.items())))
    if compare_contest:
        practice = summary['acmsguru_validation_replay']
        combined_labels = sum(row['contest_practice_labels'] for row in replay_rows)
        combined_users = sum(row['contest_practice_labels'] > 0 for row in replay_rows)
        summary['contest_practice_comparison'] = dict(
            practice_labels=practice['replayed_labels'], contest_practice_labels=combined_labels,
            added_labels=combined_labels-practice['replayed_labels'],
            practice_users=practice['replayed_users'], contest_practice_users=combined_users,
            newly_labelled_users=combined_users-practice['replayed_users'],
            users_with_added_labels=sum(row['contest_added_labels'] > 0 for row in replay_rows))
    lines=['# Audit nguồn định danh và bằng chứng ngoài catalog','',
        'Validation only; frozen labels/candidate IDs/sensitivity và tập phân tích audit phễu đều khớp. '
        'Không sửa raw/normalized/labels/candidates, không train/scoring hoặc mở Test.','',
        '## Bản ghi thiếu problem ID','',
        f"{summary['missing_identity']['observations']} observations, {summary['missing_identity']['unique_submissions']} submission IDs, "
        f"{summary['missing_identity']['users']} user. Raw được đối chiếu ID + payload SHA256 và chỉ chiếu trường định danh, không xuất handles. ",
        '', '| Nhóm raw | Observations |','| --- | ---: |']
    lines += [f'| {k} | {v} |' for k,v in summary['missing_identity']['categories_by_observation'].items()]
    lines += ['', 'raw_valid_key_normalized_missing là dấu hiệu mất khóa trong normalize cần kiểm tra. '
        'Named problemset không có contestId có thể thuộc namespace khác; không ghép theo tên/index. '
        'Top-level contestId chỉ là gợi ý cần review, không tự phục hồi problem ID hoặc nhãn.', '',
        '## First-AC Practice ngoài historical catalog','',
        '| Nhóm bằng chứng | Unique problems | Cặp user–problem | Đồng thời history ambiguous |',
        '| --- | ---: | ---: | ---: |']
    lines += [f"| {k} | {v['problems']} | {v['pairs']} | {v['ambiguous_history_pairs']} |" for k,v in summary['outside_catalog']['categories'].items()]
    lines += ['', 'Submission trước cutoff/older archive là bằng chứng tồn tại được tái dựng, chưa tự chứng minh Practice Availability. '
        'Calendar start sau cutoff chỉ phù hợp với giả thuyết bài mới, không chứng minh ngày bài thực sự mở. '
        'Contest end trước cutoff đơn lẻ không thay thế catalog membership. Metadata/calendar quan sát lúc crawl là hồi cứu, '
        'không công bố thành feature lịch sử. Event evidence chỉ từ cohort frozen, đến trước Validation end; thiếu event trước cutoff '
        'không chứng minh bài chưa tồn tại. Các nhóm là mô tả evidence, không phải danh sách bài được phép thêm vào candidates.', '',
        'Ambiguous-history pairs là subset của outside pairs; không cộng hai nguyên nhân loại. '
        'Missing-ID observations/versions/submissions/user là các đơn vị khác nhau, không coi là số nhãn phục hồi. '
        'Không có Recall/NDCG mới hoặc kết luận split sai từ audit này.', '']
    output.mkdir(parents=True)
    if replay:
        lines += ['## Tái tạo nhãn với định danh acmsguru', '',
                  'Kết quả bổ trợ trên candidates cố định của Validation.', '',
                  '| Chỉ số | Giá trị |', '| --- | ---: |']
        lines += [f'| {key} | {value} |' for key, value in summary['acmsguru_validation_replay'].items()
                  if key != 'remaining_rejections']
        lines += ['', '| Lý do vẫn bị loại | Số cặp |', '| --- | ---: |']
        lines += [f'| {key} | {value} |' for key, value in remaining.items()]
        lines += ['']
        _write(output/'replay_per_user.json', replay_rows)
    if compare_contest:
        lines += ['## First-AC Practice và Contest + Practice', '',
                  'Cùng lịch sử đã nhận diện acmsguru, cutoff và candidates của Validation. '
                  'Contest dùng participantType CONTESTANT.', '',
                  '| Chỉ số | Giá trị |', '| --- | ---: |']
        lines += [f'| {key} | {value} |' for key, value in summary['contest_practice_comparison'].items()]
        lines += ['']
    _write(output/'summary.json',summary);_write(output/'missing_identity.json',missing);_write(output/'problem_evidence.json',evidence)
    (output/'report.md').write_text('\n'.join(lines),encoding='utf-8');verify()
    _write(output/'manifest.json',dict(status='complete',artifact_kind='validation_label_evidence_audit',
        run_id=data['run_id'],started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),
        context_id=features.context_id,freeze_id=features.freeze_id,test_labels_loaded=False,
        new_training_runs=0,new_scoring_runs=0,automatic_repair_applied=False,main_protocol_unchanged=True,
        acmsguru_validation_replay=replay,
        contest_practice_comparison=compare_contest,
        environment=environment,inputs={record_path(p,root):sha for p,sha in pins.items()},
        source_checksums={record_path(p,root):sha for p,sha in sources.items()},
        outputs={p.name:_digest(p) for p in output.iterdir()}))
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--config',required=True,type=Path)
    args=parser.parse_args();print('Complete: '+str(run_audit(args.config)),flush=True)


if __name__=='__main__':main()
