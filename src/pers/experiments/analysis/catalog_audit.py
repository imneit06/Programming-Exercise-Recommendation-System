"""Supplementary Validation metadata audit, no trainer/scorer or temporal Test.

Collection-time metadata is deliberately retrospective. This audit never
publishes an as-of feature view or relaxes the approved availability evidence.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import re

import duckdb
import yaml

from pers.core.contracts import CandidateSet, SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path, resolve_output
from pers.data.datasets import _exact_keys, _json, _path, _sha
from pers.core.provenance import _digest
from pers.data.freeze import _reference as _data_reference
from pers.data.run_inputs import _verified_validation
from pers.data.temporal import _rows
from pers.evaluation.labels import _label_reader
from pers.evaluation.run_inputs import load_validation_labels
from pers.core.provenance import _environment, _reference
from pers.recommendation.candidates import _read_view, _build_candidates

POLICY = 'metadata-at-collection-audit-v1'


def _tags(row):
    return tuple(sorted(set(row.get('tags') or ())))


def _features(row):
    return row.get('contest_id'), row.get('rating'), _tags(row)


def latest_current(rows, boundary):
    """Last collected API metadata per ID, bounded by the frozen observation time."""
    boundary = utc_datetime(boundary, 'observation boundary')
    groups = defaultdict(list)
    stats = dict(current_api_rows=0, missing_problem_id=0, after_observation_boundary=0)
    for row in rows:
        if row['source_kind'] != 'current_api':
            continue
        stats['current_api_rows'] += 1
        if not row['problem_id']:
            stats['missing_problem_id'] += 1
            continue
        observed = utc_datetime(row['observed_time'], 'metadata observed time')
        if observed > boundary:
            stats['after_observation_boundary'] += 1
            continue
        groups[row['problem_id']].append(row)
    selected = {}
    for pid, versions in sorted(groups.items()):
        last = max(utc_datetime(r['observed_time'], 'metadata observation') for r in versions)
        latest = [r for r in versions if utc_datetime(r['observed_time'], 'metadata observation') == last]
        if len({_features(r) for r in latest}) != 1:
            raise ValueError('conflicting current metadata at the same observed time: '+pid)
        selected[pid] = min(latest, key=_json)
    times = [utc_datetime(r['observed_time'], 'metadata observation').isoformat() for r in selected.values()]
    stats.update(problems=len(selected), earliest_selected_observation=min(times, default=None),
        latest_selected_observation=max(times, default=None))
    return selected, stats


def _availability(problem, contests, cutoff):
    contest = contests.get(problem['contest_id'])
    if (contest is None or contest['start_time'] is None or contest['duration_seconds'] is None
            or contest['duration_seconds'] <= 0):
        return 'unknown'
    end = utc_datetime(contest['start_time'], 'contest start')+timedelta(seconds=contest['duration_seconds'])
    return 'confirmed' if end < cutoff else 'excluded'


def compare_catalogs(historical, current, contests, cutoff):
    """Replace metadata only where historical Practice Availability is proven.

    An ended contest alone does not establish historical catalog membership.
    Extra API items are counted, never silently admitted to the audit labels.
    """
    cutoff = utc_datetime(cutoff, 'cutoff')
    old = {r['problem_id']:r for r in historical}
    if len(old) != len(historical):
        raise ValueError('duplicate historical problem ID')
    calendar = {r['contest_id']:r for r in contests}
    statuses = {pid:_availability(r, calendar, cutoff) for pid,r in old.items()}
    common = set(old)&set(current)
    extras = set(current)-set(old)
    summary = dict(historical_problems=len(old), collection_problems=len(current), common=len(common),
        historical_only=len(set(old)-set(current)), current_only=len(extras),
        current_only_with_rating=sum(current[p].get('rating') is not None for p in extras),
        rating_changed=sum(old[p].get('rating') != current[p].get('rating') for p in common),
        tags_changed=sum(_tags(old[p]) != _tags(current[p]) for p in common),
        rating_gained=sum(old[p].get('rating') is None and current[p].get('rating') is not None for p in common),
        rating_lost=sum(old[p].get('rating') is not None and current[p].get('rating') is None for p in common),
        outside_historical_with_contest_ended_before_cutoff=sum(
            _availability(current[p], calendar, cutoff)=='confirmed' for p in extras),
        historical_global_candidates=sum(statuses[p]=='confirmed' and old[p].get('rating') is not None for p in old))
    pool, blocked = set(), {}
    for pid, row in current.items():
        if pid not in old:
            blocked[pid] = 'availability_unproven_historical_membership'
        elif row['contest_id'] != old[pid]['contest_id']:
            raise ValueError('conflicting contest identity for common problem: '+pid)
        elif statuses[pid] != 'confirmed':
            blocked[pid] = 'practice_'+statuses[pid]
        elif row.get('rating') is None:
            blocked[pid] = 'missing_rating'
        else:
            pool.add(pid)
    summary['collection_metadata_global_candidates_with_approved_availability'] = len(pool)
    changes = []
    for pid in sorted(set(old)|set(current)):
        a,b = old.get(pid),current.get(pid)
        if a is None or b is None or _features(a) != _features(b):
            changes.append(dict(problem_id=pid, historical_present=a is not None, collection_present=b is not None,
                historical_rating=a.get('rating') if a else None, collection_rating=b.get('rating') if b else None,
                historical_tags=list(_tags(a)) if a else None, collection_tags=list(_tags(b)) if b else None,
                alternative_eligible=pid in pool, alternative_exclusion=blocked.get(pid)))
    return summary, pool, blocked, changes


def replacement_candidates(view, user_id, pool, blocked, history, metadata_id):
    """Candidates from metadata/retained Train history only; no future label input."""
    solved = {r['problem_id'] for r in history if r['user_id']==user_id and r['verdict']=='OK'}
    skipped = {r['problem_id'] for r in history if r['user_id']==user_id and r['verdict']=='SKIPPED'}
    ids = tuple(sorted(set(pool)-solved))
    sensitivity = tuple(p for p in ids if p not in skipped)
    exclusions = {**blocked, **{p:'already_accepted_before_cutoff' for p in set(pool)&solved}}
    identity = _sha(_json([POLICY,metadata_id,view.view_id,user_id,ids,sensitivity]).encode())
    return CandidateSet(identity,user_id,view.view_id,view.snapshot_id,view.cutoff,ids,sensitivity,exclusions,
        dict(global_candidates=len(pool),already_accepted=len(set(pool)&solved),user_candidates=len(ids)))


def _aggregate(rows):
    def branch(prefix):
        return dict(positive_pairs=sum(r[prefix+'_labels'] for r in rows),
            users_with_labels=sum(r[prefix+'_labels']>0 for r in rows),
            users_without_labels=sum(r[prefix+'_labels']==0 for r in rows),
            candidate_pairs=sum(r[prefix+'_candidates'] for r in rows))
    return dict(historical=branch('historical'), metadata_at_collection=branch('collection'),
        added_positive_pairs=sum(r['labels_added'] for r in rows),
        removed_positive_pairs=sum(r['labels_removed'] for r in rows),
        added_candidate_pairs=sum(r['candidates_added'] for r in rows),
        removed_candidate_pairs=sum(r['candidates_removed'] for r in rows),
        users_gaining_labels=sum(r['collection_labels']>r['historical_labels'] for r in rows),
        users_losing_labels=sum(r['collection_labels']<r['historical_labels'] for r in rows),
        newly_labelled_users=sum(r['historical_labels']==0<r['collection_labels'] for r in rows),
        users_losing_all_labels=sum(r['collection_labels']==0<r['historical_labels'] for r in rows))


def _write(path, body):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(body,stream,indent=2,ensure_ascii=False,allow_nan=False)
        stream.write('\n')


def run_audit(config_path):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact_keys(data,('schema_version','run_id','output_root','run_config','label_policy',
        'expected_freeze_id','expected_users'),'catalog audit config')
    if (data['schema_version']!='0.1' or not isinstance(data['run_id'],str)
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',data['run_id'])
            or type(data['expected_users']) is not int or data['expected_users']<1):
        raise ValueError('invalid catalog audit config')
    output = resolve_output(root, Path(data['output_root']) / data['run_id'])
    if not output.resolve().is_relative_to(root.resolve()):
        raise ValueError('catalog audit output escapes workspace')
    if output.exists():
        raise ValueError('catalog audit output already exists')
    refs = {k:_reference(root,data[k],k) for k in ('run_config','label_policy')}
    pins = {config_path:_digest(config_path), **{p:sha for p,sha in refs.values()}}
    sources = {p:_digest(p) for p in source_files()}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pins,**sources}.items()):
            raise ValueError('catalog audit input/source checksum mismatch')
    verify()
    started = datetime.now(timezone.utc).isoformat()
    environment = _environment(root)
    features,recipe,recipe_root,frozen = _verified_validation(refs['run_config'][0])
    if features.freeze_id!=data['expected_freeze_id'] or len(features.user_ids)!=data['expected_users']:
        raise ValueError('catalog audit frozen cohort mismatch')
    # Seal the window before any normalized data or label rows can be opened.
    end = utc_datetime(frozen['cutoffs']['t_test'],'Validation end')
    policy = yaml.safe_load(refs['label_policy'][0].read_text(encoding='utf-8'))
    if utc_datetime(policy['window_end'],'label policy end')!=end:
        raise ValueError('audit must use Validation only, never temporal Test')
    view = features.as_of
    tables = _read_view(view,include_events=False)
    view_manifest = view.views['events'].parent/'manifest.json'
    view_meta = json.loads(view_manifest.read_text(encoding='utf-8'))
    pins[view_manifest] = _digest(view_manifest)
    pins.update({view_manifest.parent/name:sha for name,sha in view_meta['outputs'].items()})
    normalized_path, normalized = _data_reference(recipe_root,recipe['normalized_manifest'],{})
    pins[normalized_path] = recipe['normalized_manifest']['sha256']
    snapshot = SnapshotManifest.from_dict(normalized['contract'])
    validation_path, publication = _data_reference(recipe_root,recipe['validation_manifest'],{})
    pins[validation_path] = recipe['validation_manifest']['sha256']
    pins.update({validation_path.parent/name:sha for name,sha in publication['outputs'].items()})
    expected = {r.user_id:(r.candidate_set_id,frozenset(r.problem_ids),frozenset(r.sensitivity_problem_ids))
        for r in load_validation_labels(refs['run_config'][0],expected_context_id=features.context_id).labels}
    by_user = defaultdict(list)
    with duckdb.connect() as db:
        for u,p,v in db.execute("SELECT DISTINCT user_id,problem_id,verdict FROM read_parquet(?) WHERE verdict IN ('OK','SKIPPED')",
                [str(view.views['events'])]).fetchall():
            by_user[u].append(dict(user_id=u,problem_id=p,verdict=v))
    print('Sources verified; auditing collection metadata and Validation labels only.',flush=True)
    rows = []
    with _label_reader(snapshot,view.cutoff,end,refs['label_policy'][0]) as (_,_,build):
        with duckdb.connect() as db:
            current, selection = latest_current(_rows(db,normalized_path.parent/'problem_versions.parquet'),view.observed_through)
        if not current:
            raise ValueError('no bounded current API metadata available')
        metadata, pool, blocked, changes = compare_catalogs(tables['problems'],current,tables['contests'],view.cutoff)
        metadata_id = _sha(_json(current).encode())
        for i,user in enumerate(features.user_ids,1):
            # Reuse the production candidate rules but retain only one user's
            # candidate arrays/label exclusions at a time, not 10M ID references.
            candidate = _build_candidates(view,user,None,{**tables,'events':by_user[user]})
            old = build(candidate)
            frozen_id,frozen_positives,frozen_sensitivity = expected[user]
            if (candidate.candidate_set_id!=frozen_id
                    or set(old.problem_ids)!=frozen_positives
                    or set(old.sensitivity_problem_ids)!=frozen_sensitivity):
                raise ValueError('baseline Validation labels differ from frozen source')
            alternative = replacement_candidates(view,user,pool,blocked,by_user[user],metadata_id)
            new = build(alternative)
            rows.append(dict(user_id=user,historical_candidates=len(candidate.problem_ids),
                collection_candidates=len(alternative.problem_ids),
                candidates_added=len(set(alternative.problem_ids)-set(candidate.problem_ids)),
                candidates_removed=len(set(candidate.problem_ids)-set(alternative.problem_ids)),
                historical_labels=len(old.problem_ids),collection_labels=len(new.problem_ids),
                labels_added=len(set(new.problem_ids)-set(old.problem_ids)),
                labels_removed=len(set(old.problem_ids)-set(new.problem_ids))))
            if i%100==0 or i==len(features.user_ids):
                print(f'Validation audit {i}/{len(features.user_ids)} users; baseline parity matched.',flush=True)
        pins.update(build.sources.inputs)
    verify()
    summary = dict(run_id=data['run_id'],users=len(rows),baseline_label_parity=True,
        cutoff=view.cutoff.isoformat(),window_end=end.isoformat(),observed_through=view.observed_through.isoformat(),
        metadata_selection=selection,metadata=metadata,validation=_aggregate(rows),
        availability_policy='historical catalog membership AND original contest-ended-before-cutoff evidence',
        current_only_items_admitted=False,test_labels_loaded=False,new_training_runs=0,new_scoring_runs=0)
    lines = ['# Audit metadata lúc crawl — Validation', '',
        'Chỉ thay metadata trong nhánh audit; giữ bằng chứng khả dụng lịch sử, history và first-AC Practice. '
        'Không train/scoring, không mở Test temporal, không thay artifacts/protocol chính.', '',
        'Metadata API đã có sẵn trong dataset, chọn observation mới nhất từng bài không vượt boundary đã freeze. '
        f"Các observation được chọn trải từ {selection['earliest_selected_observation']} đến "
        f"{selection['latest_selected_observation']}; đây không phải dữ liệu live hiện tại.", '',
        '## Metadata', '', '| Thống kê | Số bài |', '| --- | ---: |']
    lines += [f'| {name} | {value} |' for name,value in metadata.items()]
    lines += ['', 'Bài ngoài catalog lịch sử được đếm riêng. Contest đã kết thúc không thay thế '
        'bằng chứng membership lịch sử; nhóm này chưa được đưa vào candidates/nhãn.', '',
        '## Validation', '', '| Nhánh | Candidates (cặp) | Nhãn dương | User có nhãn | User không nhãn |',
        '| --- | ---: | ---: | ---: | ---: |']
    for name in ('historical','metadata_at_collection'):
        v=summary['validation'][name]
        lines.append(f"| {name} | {v['candidate_pairs']} | {v['positive_pairs']} | {v['users_with_labels']} | {v['users_without_labels']} |")
    lines += ['', 'Baseline đã tái dựng khớp toàn bộ frozen Validation labels, gồm sensitivity. '
        'Các thay đổi cộng/trừ theo user nằm trong summary/per_user; rating_changed gồm cả chuyển thiếu/có rating.', '',
        'Đây là metadata hồi cứu tại lúc crawl, không được coi là historically available. '
        'Audit đo độ phủ, không đo Recall/NDCG hoặc ảnh hưởng số học tới profile/scoring. '
        'Thêm nhãn/candidates không bảo đảm metric ranking tăng. Bài ngoài availability evidence cần review riêng '
        'trước bất kỳ thử nghiệm nới policy. Các nhãn audit chỉ thuộc nhánh evaluator/audit.', '']
    output.mkdir(parents=True)
    _write(output/'summary.json',summary)
    _write(output/'per_user.json',rows)
    _write(output/'problem_changes.json',changes)
    (output/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    verify()
    manifest = dict(status='complete',artifact_kind='validation_catalog_metadata_audit',policy=POLICY,
        run_id=data['run_id'],started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),
        context_id=features.context_id,freeze_id=features.freeze_id,test_labels_loaded=False,
        new_training_runs=0,new_scoring_runs=0,main_protocol_unchanged=True,
        collection_metadata_never_published_as_asof=True,environment=environment,
        inputs={record_path(p,root):sha for p,sha in pins.items()},
        source_checksums={record_path(p,root):sha for p,sha in sources.items()},
        outputs={p.name:_digest(p) for p in output.iterdir()})
    _write(output/'manifest.json',manifest)
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    args=parser.parse_args()
    print('Complete: '+str(run_audit(args.config)),flush=True)


if __name__=='__main__':
    main()
