"""Explain frozen temporal Validation label attrition. No training or Test."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import duckdb
import yaml

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.core.provenance import _digest, _reference, _environment, source_files
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _reference as _data_reference
from pers.data.run_inputs import _verified_validation
from pers.data.temporal import _choose
from pers.evaluation.labels import _label_reader
from pers.evaluation.run_inputs import load_validation_labels
from pers.recommendation.candidates import _read_view, _build_candidates

STAGES=('window_activity','verified_practice','individual_practice','practice_ac',
        'first_ac_practice','valid_labels','warm_labels')
NO_LABEL_REASONS=('no_window_activity','no_verified_practice','no_individual_practice',
                  'no_individual_practice_ac','no_first_ac_practice','all_first_ac_practice_excluded')


def _first_rejection(rows,cutoff):
    accepted=[r for r in rows if r['verdict']=='OK']
    if not accepted:
        return 'no_accepted_in_observed_history'
    first_time=min(utc_datetime(r['event_time'],'event') for r in accepted)
    first=[r for r in accepted if utc_datetime(r['event_time'],'event')==first_time]
    if first_time<cutoff:return 'first_ac_before_cutoff'
    if len(first)!=1:return 'ambiguous_first_ac_time'
    row=first[0]
    if row['is_team'] is not False:return 'ambiguous_team_first_ac'
    if row['ghost'] is True:return 'ambiguous_ghost_first_ac'
    if row['participant_type'] is None:return 'first_ac_activity_unknown'
    if row['participant_type']!='PRACTICE':return 'first_ac_not_practice'
    return None


def _support_bucket(count):
    return '0' if count==0 else '1-4' if count<5 else '5-19' if count<20 else '20+'


def audit_user(rows,candidates,labels,item_support,train_ac_pairs,window_end):
    """Rows and labels are evaluator-only; production labels remain authoritative.

    The first activity stage sees timed raw observations (including unverified
    attribution); all subsequent Practice stages use production version choice
    over rows with verified attribution, timestamp and problem identity.
    """
    cutoff=candidates.cutoff
    end=utc_datetime(window_end,'Validation end')
    if labels.user_id!=candidates.user_id or labels.candidate_set_id!=candidates.candidate_set_id or labels.window_end!=end:
        raise ValueError('audit labels/candidates/window mismatch')
    if end<=cutoff:raise ValueError('invalid Validation end')
    activity=[];groups=defaultdict(list);diagnostics=Counter()
    for row in rows:
        when=utc_datetime(row['event_time'],'event') if row['event_time'] is not None else None
        if when is not None and when>=end:
            raise ValueError('audit rows reach or exceed Validation end')
        if when is not None and when>=cutoff:activity.append(row)
        if not row['problem_id']:
            diagnostics['missing_problem_rows']+=1
        elif when is None:
            diagnostics['missing_time_rows']+=1
        elif not row['attribution_verified']:
            diagnostics['unverified_attribution_rows']+=1
        else:
            groups[row['submission_id']].append(row)
    by_problem=defaultdict(list)
    for versions in groups.values():
        if len({(r['problem_id'],r['event_time']) for r in versions})!=1:
            raise ValueError('conflicting label submission identity')
        row,_=_choose(versions,cutoff)
        by_problem[row['problem_id']].append(row)
    window=[r for events in by_problem.values() for r in events
            if utc_datetime(r['event_time'],'event')>=cutoff]
    practice=[r for r in window if r['participant_type']=='PRACTICE']
    individual=[r for r in practice if r['is_team'] is False and r['ghost'] is not True]
    sets=dict(window_activity={r['problem_id'] for r in activity if r['problem_id']},
        verified_practice={r['problem_id'] for r in practice},
        individual_practice={r['problem_id'] for r in individual},
        practice_ac={r['problem_id'] for r in individual if r['verdict']=='OK'})
    first_rejections=Counter();first=set()
    for pid in sets['practice_ac']:
        reason=_first_rejection(by_problem[pid],cutoff)
        if reason is None:first.add(pid)
        else:first_rejections[reason]+=1
    sets['first_ac_practice']=first
    sets['valid_labels']=set(labels.problem_ids)
    if not sets['valid_labels']<=first:
        raise ValueError('frozen labels outside audit funnel')
    sets['warm_labels']={p for p in labels.problem_ids if item_support.get(p,0)>0}
    for before,after in zip(STAGES,STAGES[1:]):
        if not sets[after]<=sets[before]:raise ValueError('non-monotonic pair funnel')
    label_rejections=Counter(labels.exclusion_reasons.get(p,'unexplained') for p in first-sets['valid_labels'])
    if 'unexplained' in label_rejections:raise ValueError('unexplained label exclusion')
    candidate_rejections=Counter(candidates.exclusion_reasons.get(p,'outside_historical_catalog')
        for p in first-sets['valid_labels'] if p not in candidates.problem_ids)
    counts={stage:len(sets[stage]) for stage in STAGES}
    reason='has_labels'
    if not labels.problem_ids:
        active=[bool(activity)]+[bool(sets[s]) for s in STAGES[1:6]]
        reason=next(NO_LABEL_REASONS[i] for i,present in enumerate(active) if not present)
    activity_types=defaultdict(set)
    for row in activity:
        activity_types[row['participant_type'] or 'UNKNOWN'].add(row['submission_id'])
    return dict(user_id=candidates.user_id,stages=counts,window_submissions=len({r['submission_id'] for r in activity}),
        observed_window_activity_types={kind:len(ids) for kind,ids in sorted(activity_types.items())},
        contest_only_observed=set(activity_types)=={'CONTESTANT'},
        window_missing_problem_submissions=len({r['submission_id'] for r in activity if not r['problem_id']}),
        row_diagnostics=dict(diagnostics),no_label_reason=reason,
        first_ac_rejections=dict(first_rejections),label_rejections=dict(label_rejections),
        candidate_rejections=dict(candidate_rejections),train_ac_pairs=train_ac_pairs,warm_user=train_ac_pairs>0,
        label_support_buckets=dict(Counter(_support_bucket(item_support.get(p,0)) for p in labels.problem_ids)))


def aggregate(rows):
    def merged(key):
        counter=Counter()
        for row in rows:counter.update(row[key])
        return dict(sorted(counter.items()))
    stages={s:dict(users=sum((r['window_submissions']>0 if s=='window_activity' else r['stages'][s]>0) for r in rows),
                   pairs=sum(r['stages'][s] for r in rows)) for s in STAGES}
    for prev,stage in zip(STAGES,STAGES[1:]):
        stages[stage]['users_lost_from_previous']=stages[prev]['users']-stages[stage]['users']
        stages[stage]['pairs_lost_from_previous']=stages[prev]['pairs']-stages[stage]['pairs']
    no_labels=[r for r in rows if r['stages']['valid_labels']==0]
    reasons=dict(sorted(Counter(r['no_label_reason'] for r in no_labels).items()))
    if sum(reasons.values())!=len(no_labels):raise ValueError('no-label partition mismatch')
    return dict(users=len(rows),users_with_labels=len(rows)-len(no_labels),users_without_labels=len(no_labels),
        stages=stages,no_label_reasons=reasons,first_ac_rejections=merged('first_ac_rejections'),
        label_rejections=merged('label_rejections'),candidate_rejections=merged('candidate_rejections'),
        label_support_buckets=merged('label_support_buckets'),row_diagnostics=merged('row_diagnostics'),
        window_submissions=sum(r['window_submissions'] for r in rows),
        window_missing_problem_submissions=sum(r['window_missing_problem_submissions'] for r in rows),
        observed_activity_type_user_counts=dict(sorted(Counter(kind for r in rows
            for kind in r['observed_window_activity_types']).items())),
        unlabelled_users_only_contestant_observed=sum(r['contest_only_observed'] for r in no_labels),
        warm_users=sum(r['warm_user'] for r in rows),
        labelled_warm_users=sum(r['warm_user'] and r['stages']['valid_labels']>0 for r in rows),
        labelled_cold_users=sum(not r['warm_user'] and r['stages']['valid_labels']>0 for r in rows))


def _write(path,body):
    with path.open('x',encoding='utf-8') as stream:
        json.dump(body,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')


def run_audit(config_path):
    path=Path(config_path).resolve();root=config_root(path)
    data=yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data,('schema_version','run_id','output_root','run_config','label_policy',
        'expected_freeze_id','expected_users'),'temporal label audit config')
    if (data['schema_version']!='0.1' or not isinstance(data['run_id'],str)
        or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',data['run_id'])
        or type(data['expected_users']) is not int or data['expected_users']<1):
        raise ValueError('invalid temporal label audit config')
    output=resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()):raise ValueError('audit output escapes workspace')
    if output.exists():raise ValueError('audit output already exists')
    refs={name:_reference(root,data[name],name) for name in ('run_config','label_policy')}
    pins={path:_digest(path),**{p:sha for p,sha in refs.values()}}
    sources={p:_digest(p) for p in source_files()}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pins,**sources}.items()):
            raise ValueError('audit input/source checksum mismatch')
    verify();started=datetime.now(timezone.utc).isoformat();environment=_environment(root)
    features,recipe,recipe_root,frozen=_verified_validation(refs['run_config'][0])
    if features.freeze_id!=data['expected_freeze_id'] or len(features.user_ids)!=data['expected_users']:
        raise ValueError('audit frozen cohort mismatch')
    end=utc_datetime(frozen['cutoffs']['t_test'],'Validation end')
    policy=yaml.safe_load(refs['label_policy'][0].read_text(encoding='utf-8'))
    if utc_datetime(policy['window_end'],'policy end')!=end:
        raise ValueError('audit must use Validation only, never temporal Test')
    view=features.as_of;tables=_read_view(view,include_events=False)
    normalized_path,publication=_data_reference(recipe_root,recipe['normalized_manifest'],{})
    pins[normalized_path]=recipe['normalized_manifest']['sha256']
    snapshot=SnapshotManifest.from_dict(publication['contract'])
    expected={r.user_id:(r.candidate_set_id,set(r.problem_ids),set(r.sensitivity_problem_ids))
              for r in load_validation_labels(refs['run_config'][0],expected_context_id=features.context_id).labels}
    # Only cutoff-bounded Train data supplies solved exclusions and warm status.
    by_user=defaultdict(list)
    with duckdb.connect() as db:
        for user,pid,verdict in db.execute("SELECT DISTINCT user_id,problem_id,verdict FROM read_parquet(?) "
                "WHERE verdict IN ('OK','SKIPPED')",[str(view.views['events'])]).fetchall():
            by_user[user].append(dict(user_id=user,problem_id=pid,verdict=verdict))
        support=dict(db.execute("SELECT problem_id,count(DISTINCT user_id) FROM read_parquet(?) "
            "WHERE train_activity_eligible AND verdict='OK' GROUP BY problem_id",[str(view.views['events'])]).fetchall())
        train_pairs=dict(db.execute("SELECT user_id,count(DISTINCT problem_id) FROM read_parquet(?) "
            "WHERE train_activity_eligible AND verdict='OK' GROUP BY user_id",[str(view.views['events'])]).fetchall())
    rows=[]
    print('Auditing frozen Validation only; no training, scoring or Test.',flush=True)
    with _label_reader(snapshot,view.cutoff,end,refs['label_policy'][0]) as (_,_,build):
        for index,user in enumerate(features.user_ids,1):
            candidate=_build_candidates(view,user,None,{**tables,'events':by_user[user]})
            labels=build(candidate)
            if (candidate.candidate_set_id,set(labels.problem_ids),set(labels.sensitivity_problem_ids))!=expected[user]:
                raise ValueError('replayed labels differ from frozen Validation')
            rows.append(audit_user(build.observed_rows(user),candidate,labels,support,train_pairs.get(user,0),end))
            if index%100==0 or index==len(features.user_ids):
                print(f'Label funnel {index}/{len(features.user_ids)}; frozen label parity matched.',flush=True)
        pins.update(build.sources.inputs)
    # Reverify frozen metadata/labels and bounded Train tables before publishing.
    final=load_validation_labels(refs['run_config'][0],expected_context_id=features.context_id)
    if {r.user_id:(r.candidate_set_id,set(r.problem_ids),set(r.sensitivity_problem_ids)) for r in final.labels}!=expected:
        raise ValueError('frozen Validation changed during audit')
    _read_view(view,include_events=False);verify()
    summary=dict(aggregate(rows),baseline_label_parity=True,cutoff=view.cutoff.isoformat(),window_end=end.isoformat(),
        observed_through=view.observed_through.isoformat(),test_labels_loaded=False,
        warm_item_definition='at least one distinct eligible Train AC user; includes full BPR Train item universe')
    names=dict(window_activity='Có hoạt động trong Validation',verified_practice='Có Practice xác minh attribution/identity',
        individual_practice='Có Practice cá nhân, không ghost',practice_ac='Có Practice AC cá nhân',
        first_ac_practice='Có first-AC Practice cá nhân trong Validation',valid_labels='Nhãn hợp lệ theo frozen policy',
        warm_labels='Nhãn có ít nhất 1 user AC eligible trong Train (bổ trợ)')
    lines=['# Audit phễu nhãn temporal Validation','',
        'Giữ nguyên split, policy, candidates và nhãn; không train/scoring hoặc mở Test. '
        'Đã tái dựng khớp frozen labels/candidate IDs/sensitivity của mọi user.','',
        '| Bước | User | Cặp user–problem | User mất từ bước trước | Cặp mất từ bước trước |',
        '| --- | ---: | ---: | ---: | ---: |']
    for stage in STAGES:
        r=summary['stages'][stage]
        lines.append(f"| {names[stage]} | {r['users']} | {r['pairs']} | {r.get('users_lost_from_previous','—')} | {r.get('pairs_lost_from_previous','—')} |")
    lines+=['','Hoạt động đầu phễu tính mọi submission có timestamp trong cửa sổ, kể cả attribution chưa xác minh. '
        'Cặp chỉ đếm problem ID đã biết; user có submission thiếu problem ID vẫn được tính active. '
        'Các bước Practice dùng version precedence giống production, chỉ có attribution/identity/time xác minh. '
        'Các lần retry cùng bài chỉ là một cặp. Chẩn đoán row counts có thể gồm nhiều observation/version.','',
        f"User không nhãn chỉ có CONTESTANT được quan sát trong cửa sổ: {summary['unlabelled_users_only_contestant_observed']}. "
        'per_user ghi số submission ID theo activity type thô, kể cả attribution chưa xác minh; '
        'một submission đổi type giữa versions có thể xuất hiện ở nhiều type. '
        'Thống kê loại hoạt động là bổ trợ, không phải phân hoạch user không nhãn.','',
        'Bước warm cuối chỉ phân tích độ phủ embedding, không loại nhãn khỏi ground truth. '
        'Tổng cold+warm label pairs nằm ở label_support_buckets; cold user chỉ nghĩa không có eligible Train AC.','']
    for title,key in [('User không nhãn — phân hoạch không trùng','no_label_reasons'),
        ('Practice AC không phải first-AC Practice hợp lệ','first_ac_rejections'),
        ('First-AC Practice bị loại theo production labels','label_rejections'),
        ('Chi tiết candidates của first-AC Practice bị loại','candidate_rejections'),
        ('Support nhãn: số user AC eligible trong Train','label_support_buckets')]:
        lines+=['## '+title,'','| Lý do / nhóm | Số lượng |','| --- | ---: |']
        lines += [f'| {k} | {v} |' for k,v in summary[key].items()] or ['| Không có | 0 |']
        lines+=['']
    lines+=['User không nhãn không bị gán Recall=0 trong evaluator. Audit này không đo metric ranking mới '
        'hoặc tự chứng minh nguyên nhân điểm thấp; no-label reasons là bước đầu rơi khỏi phễu. '
        'Lý do loại cặp ở hai transition có mẫu số riêng, không cộng với nhau như cùng tập.','']
    output.mkdir(parents=True)
    _write(output/'summary.json',summary);_write(output/'per_user.json',rows)
    (output/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    verify()
    _write(output/'manifest.json',dict(status='complete',artifact_kind='temporal_validation_label_funnel_audit',
        run_id=data['run_id'],started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),
        context_id=features.context_id,freeze_id=features.freeze_id,test_labels_loaded=False,
        new_training_runs=0,new_scoring_runs=0,main_protocol_unchanged=True,environment=environment,
        inputs={record_path(p,root):sha for p,sha in pins.items()},
        source_checksums={record_path(p,root):sha for p,sha in sources.items()},
        outputs={p.name:_digest(p) for p in output.iterdir()}))
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    args=parser.parse_args()
    print('Complete: '+str(run_audit(args.config)),flush=True)


if __name__=='__main__':main()
