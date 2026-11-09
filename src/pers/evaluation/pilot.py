"""P05 descriptive EDA and a review packet, not a scientific Gate approval.

Attempts/success rates stay here; this module does not build profiles or models.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import statistics
import subprocess

import yaml

from pers.core.paths import config_root, record_path
from pers.recommendation.candidates import _read_view, build_candidates, load_as_of
from pers.core.config import ProtocolConfig
from pers.core.contracts import GateDecision, PilotReport, SnapshotManifest, utc_datetime
from pers.data.datasets import _exact_keys, _json, _path, _sha, _user


def _distribution(values):
    valid=[v for v in values if v is not None]
    return dict(count=len(valid),missing=len(values)-len(valid),minimum=min(valid) if valid else None,
        median=statistics.median(valid) if valid else None,maximum=max(valid) if valid else None,
        mean=statistics.mean(valid) if valid else None,
        value_counts={str(k):v for k,v in sorted(Counter(valid).items())})


def _metrics(rows,users):
    grouped={user:[] for user in users}
    pairs=Counter()
    for row in rows:
        grouped[row['user_id']].append(row)
        pairs[(row['user_id'],row['problem_id'])]+=1
    per_user={}
    for user,events in grouped.items():
        attempted={r['problem_id'] for r in events}
        accepted={r['problem_id'] for r in events if r['verdict']=='OK'}
        accepted_submissions=sum(r['verdict']=='OK' for r in events)
        times=sorted(utc_datetime(r['event_time'],'event_time') for r in events)
        gaps=[(b-a).total_seconds() for a,b in zip(times,times[1:])]
        per_user[user]=dict(attempted_problems=len(attempted),accepted_problems=len(accepted),
            submissions=len(events),accepted_submissions=accepted_submissions,
            submissions_per_problem=len(events)/len(attempted) if attempted else None,
            problem_acceptance_rate=len(accepted)/len(attempted) if attempted else None,
            submission_acceptance_rate=accepted_submissions/len(events) if events else None,
            first_event_time=times[0].isoformat() if times else None,
            last_event_time=times[-1].isoformat() if times else None,
            history_span_seconds=(times[-1]-times[0]).total_seconds() if times else None,
            longest_gap_seconds=max(gaps) if gaps else None,
            events_by_month=dict(sorted(Counter(t.strftime('%Y-%m') for t in times).items())))
    attempted_pairs=len(pairs)
    accepted_pairs=sum(row['accepted_problems'] for row in per_user.values())
    overall=dict(users=len(users),users_with_attempts=sum(bool(v) for v in grouped.values()),
        users_without_attempts=sum(not v for v in grouped.values()),submissions=len(rows),
        attempted_pairs=attempted_pairs,accepted_pairs=accepted_pairs,
        micro_problem_acceptance_rate=accepted_pairs/attempted_pairs if attempted_pairs else None,
        macro_user_problem_acceptance_rate=statistics.mean(
            r['problem_acceptance_rate'] for r in per_user.values() if r['problem_acceptance_rate'] is not None)
            if attempted_pairs else None,
        pair_weighted_submissions_per_problem=len(rows)/attempted_pairs if attempted_pairs else None,
        macro_user_submissions_per_problem=statistics.mean(
            r['submissions_per_problem'] for r in per_user.values() if r['submissions_per_problem'] is not None)
            if attempted_pairs else None,
        attempted_problems_distribution=_distribution([r['attempted_problems'] for r in per_user.values()]),
        accepted_problems_distribution=_distribution([r['accepted_problems'] for r in per_user.values()]),
        problem_acceptance_rate_distribution=_distribution([r['problem_acceptance_rate'] for r in per_user.values()]),
        user_mean_submissions_per_problem_distribution=_distribution([r['submissions_per_problem'] for r in per_user.values()]),
        submissions_per_user_problem_distribution=_distribution(list(pairs.values())))
    return per_user,overall


def _breakdown(rows,users,metadata):
    ratings=defaultdict(list)
    tags=defaultdict(list)
    for row in rows:
        problem=metadata.get(row['problem_id'])
        if problem is None:
            rating_group='MISSING_METADATA'
            tag_groups=['MISSING_METADATA']
        else:
            rating_group=str(problem['rating']) if problem['rating'] is not None else 'MISSING_RATING'
            tag_groups=(problem['tags'] if problem['tags'] else
                        ['MISSING_TAGS' if problem['tags'] is None else 'EMPTY_TAGS'])
        ratings[rating_group].append(row)
        for tag in set(tag_groups):
            tags[tag].append(row)
    return {'by_rating':{key:_metrics(value,users)[1] for key,value in sorted(ratings.items())},
            'by_tag':{key:_metrics(value,users)[1] for key,value in sorted(tags.items())}}


def summarize_events(events,users,metadata):
    """Distinct problem and submission units; users with zero history stay present."""
    users=sorted(set(users))
    unique={}
    for row in events:
        if row['user_id'] not in users:
            raise ValueError('event user outside prepared cohort')
        key=(row['user_id'],row['submission_id'])
        if key in unique and unique[key]!=row:
            raise ValueError('conflicting duplicate event')
        unique[key]=row
    rows=list(unique.values())
    per_user,overall=_metrics(rows,users)
    participant=defaultdict(list)
    team=defaultdict(list)
    for row in rows:
        participant[row['participant_type'] or 'MISSING'].append(row)
        team['team' if row['is_team'] is True else 'individual' if row['is_team'] is False else 'unknown'].append(row)
    combined=[r for r in rows if r['train_activity_eligible']]
    evidence={}
    for user in users:
        accepted={r['problem_id'] for r in combined if r['user_id']==user and r['verdict']=='OK'}
        rated={pid for pid in accepted if pid in metadata and metadata[pid]['rating'] is not None}
        tag_counts=Counter(tag for pid in rated for tag in set(metadata[pid]['tags'] or []))
        evidence[user]=dict(distinct_individual_ac=len(accepted),distinct_rated_individual_ac=len(rated),
            ac_missing_metadata=sum(pid not in metadata for pid in accepted),
            ac_missing_rating=sum(pid in metadata and metadata[pid]['rating'] is None for pid in accepted),
            rated_ac_without_tags=sum(not metadata[pid]['tags'] for pid in rated),
            rated_ac_per_tag=dict(sorted(tag_counts.items())))
    observed_counts=[v['distinct_rated_individual_ac'] for v in evidence.values()]
    breakpoints=sorted({1}|{n for n in observed_counts if n>0})
    survival=[dict(minimum_distinct_rated_ac=n,users_at_least=sum(count>=n for count in observed_counts),
                   total_users=len(users),fraction=sum(count>=n for count in observed_counts)/len(users) if users else None)
              for n in breakpoints]
    return dict(per_user=per_user,overall=overall,
        duplicate_user_submission_rows=len(events)-len(rows),
        missing_metadata_event_rows=sum(r['problem_id'] not in metadata for r in rows),
        verdict_proxy_event_rows=sum(r.get('verdict_basis')=='current_observation_proxy' for r in rows),
        **_breakdown(rows,users,metadata),
        by_participant_type={key:{**_metrics(value,users)[1],**_breakdown(value,users,metadata)} for key,value in sorted(participant.items())},
        by_team_status={key:_metrics(value,users)[1] for key,value in sorted(team.items())},
        combined_individual={**_metrics(combined,users)[1],**_breakdown(combined,users,metadata)},
        proficiency_evidence=dict(per_user=evidence,
            users_without_individual_ac=sum(v['distinct_individual_ac']==0 for v in evidence.values()),
            users_without_rated_individual_ac=sum(n==0 for n in observed_counts),
            chosen_minimum_evidence=None,evidence_survival_curve=survival,
            threshold_status='diagnostic observed-count breakpoints only; no threshold selected',
            estimator_status='not computed or tuned; Accepted-only Quantile candidate unchanged'),
        units=dict(attempted='distinct (user,problem) per scope',accepted='distinct (user,problem) with OK in scope',
            submissions='distinct (user,submission)',tags='full membership; multi-tag groups overlap, never sum as distinct pairs',
            all_scope='all attributed activity, including team for descriptive history',
            proficiency_scope='individual eligible CONTESTANT/PRACTICE AC with historical rating',
            rates='EDA only; not model features or ground truth definitions'))


def _config(path):
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','purpose','p04_manifest','protocol_path','output_root','run_id','gate_review'),'pilot analysis config')
    if config['schema_version']!='0.1' or config['purpose'] not in ('smoke_development_review','pilot_development_review','dataset_development_review') or config['gate_review'] is not None:
        raise ValueError('P05 development analysis cannot declare Gate PASS')
    if not isinstance(config['run_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',config['run_id']):
        raise ValueError('invalid pilot analysis run ID')
    root=config_root(path)
    return config,root


def _validate_coverage(counts):
    required={'catalog','practice_confirmed','practice_unknown','practice_excluded','missing_rating','global_candidates'}
    if set(counts)!=required or any(type(n) is not int or n<0 for n in counts.values()):
        raise ValueError('invalid coverage counts')
    if sum(counts['practice_'+s] for s in ('confirmed','unknown','excluded'))!=counts['catalog']:
        raise ValueError('Practice partition mismatch')
    if counts['global_candidates']+counts['missing_rating']!=counts['practice_confirmed']:
        raise ValueError('primary reasons/global candidates do not reconcile')


def _decision(data,protocol):
    _validate_coverage(data['coverage']['counts'])
    pilot=data['scope']=='pilot_development_review'
    dataset=data['scope']=='dataset_development_review'
    reasons=['pilot_scope_is_not_main_dataset' if pilot else 'smoke_scope_is_not_main_dataset',
             'G1_review_not_recorded','G2_review_not_recorded',
             'threshold_units_scope_and_values_not_approved_for_pilot' if pilot else
             'threshold_units_scope_and_values_not_approved_for_smoke']
    if dataset:
        reasons=['dataset_scope_not_reviewed_at_G2','G2_review_not_recorded',
                 'threshold_units_scope_and_values_not_approved_for_dataset']
    elif not pilot:
        reasons.append('pilot_crawl_schedule_config_not_approved')
    if any(value is None for value in protocol.thresholds.values()):
        reasons.append('Gate_thresholds_unresolved')
    if any(value is None for value in protocol.cutoffs.values()):
        reasons.append('main_cutoffs_unresolved')
    if not protocol.gate_review_reference:
        reasons.append('Gate_review_reference_missing')
    if protocol.gate_status=='REVIEW_REQUIRED':
        return GateDecision('REVIEW_REQUIRED',tuple(reasons+['existing_protocol_review_required']))
    if data['quality']['incomplete_collected_users']:
        return GateDecision('REVIEW_REQUIRED',tuple(reasons+['incomplete_collected_history']))
    return GateDecision('PENDING',tuple(reasons))


def analyze_pilot(snapshot: SnapshotManifest, config_path: Path) -> PilotReport:
    path=config_path.resolve()
    config,root=_config(path)
    pilot=config['purpose']=='pilot_development_review'
    dataset=config['purpose']=='dataset_development_review'
    output=_path(root,config['output_root'])/config['run_id']
    if output.exists():
        raise FileExistsError('pilot analysis output already exists')
    p04_path=_path(root,config['p04_manifest'])
    p04=json.loads(p04_path.read_text(encoding='utf-8'))
    if p04.get('status')!='complete' or p04.get('artifact_kind')!='development_candidates_labels_audit':
        raise ValueError('completed P04 development audit required')
    for filename,digest in p04['outputs'].items():
        file=(p04_path.parent/filename).resolve()
        if not file.is_relative_to(p04_path.parent.resolve()) or _sha(file.read_bytes())!=digest:
            raise ValueError('P04 output integrity mismatch')
    for filename,digest in p04['inputs'].items():
        if _sha(_path(root,filename).read_bytes())!=digest:
            raise ValueError('P04 input integrity mismatch')
    data04=json.loads((p04_path.parent/'report.json').read_text(encoding='utf-8'))
    normalized_path=_path(root,p04['config']['normalized_manifest'])
    normalized=json.loads(normalized_path.read_text(encoding='utf-8'))
    if normalized['contract']!=snapshot.to_dict():
        raise ValueError('snapshot contract mismatch')
    view_path=_path(root,p04['config']['as_of_manifest'])
    view=load_as_of(view_path)
    view_publication=json.loads(view_path.read_text(encoding='utf-8'))
    if view_publication['input_manifest_sha256']!=_sha(normalized_path.read_bytes()) or view.snapshot_id!=snapshot.snapshot_id:
        raise ValueError('view/normalized provenance mismatch')
    raw_source=normalized['raw_sources'][0]
    raw_path=_path(root,raw_source['path'])
    if _sha(raw_path.read_bytes())!=raw_source['sha256']:
        raise ValueError('raw manifest integrity mismatch')
    raw=json.loads(raw_path.read_text(encoding='utf-8'))
    users=sorted(_user(handle) for handle in raw['users'])
    if set(data04['candidate_counts_per_user'])!=set(users):
        raise ValueError('P04 cohort differs from raw collection cohort')
    tables=_read_view(view)
    metadata={row['problem_id']:row for row in tables['problems']}
    eda=summarize_events(tables['events'],users,metadata)
    counts=data04['global_counts']
    _validate_coverage(counts)
    candidate=build_candidates(view,users[0])
    if any(candidate.counts[key]!=value for key,value in counts.items()):
        raise ValueError('P04 coverage differs from verified cutoff catalog')
    audit=json.loads((view_path.parent/'temporal-audit.json').read_text(encoding='utf-8'))
    protocol_path=_path(root,config['protocol_path'])
    protocol=ProtocolConfig.from_path(protocol_path)
    collection=dict(users=len(users),requests=len(raw['requests']),
        sum_request_elapsed_seconds=sum(r.get('elapsed_seconds',0) for r in raw['requests']),
        raw_compressed_bytes=sum((raw_path.parent/r['raw_path']).stat().st_size for r in raw['requests']),
        observed_wall_span_seconds=(utc_datetime(raw.get('created_at',raw.get('started_at')),'created_at')-
            utc_datetime(raw.get('started_at',raw.get('created_at')),'started_at')).total_seconds()
            if raw.get('created_at') and raw.get('started_at') else None,
        request_cost_status='observed collection costs; not a throughput guarantee for different users/cohorts')
    result=dict(report_id=config['run_id'],snapshot_id=snapshot.snapshot_id,scope=config['purpose'],
        cutoff=view.cutoff.isoformat(),window_end=data04['window_end'],observed_through=view.observed_through.isoformat(),
        eda=eda,coverage=dict(counts=counts,numerator=counts['global_candidates'],denominator=counts['catalog'],
            ratio=counts['global_candidates']/counts['catalog'] if counts['catalog'] else None,
            denominator_scope=data04['coverage_denominator'],
            primary_global_exclusions=dict(practice_unknown=counts['practice_unknown'],
                practice_excluded=counts['practice_excluded'],missing_rating=counts['missing_rating']),
            membership_not_claimed='problems added after historical snapshot; count at cutoff not fully observed'),
        development_labels=dict(users_with_labels=data04['users_with_labels'],positive_pairs=data04['positive_pairs'],
            candidate_pairs=data04['candidate_pairs'],candidate_counts_per_user=data04['candidate_counts_per_user'],
            label_exclusion_counts=data04['label_exclusion_counts'],
            sensitivity_candidate_pairs=data04['sensitivity_candidate_pairs'],sensitivity_positive_pairs=data04['sensitivity_positive_pairs'],
            use='development audit only; not profile features or model quality'),
        quality=dict(incomplete_collected_users=sum(info['status']!='complete' for info in raw['users'].values()),
            collected_status=raw['status'],history_completeness_scope='observed API scope only; deletions/rejudge not ruled out',
            temporal_event_exclusions=audit['event_exclusions'],metadata_snapshot_gap_seconds=audit['metadata']['snapshot_gap_seconds'],
            metadata_missing_rating=audit['metadata']['missing_rating'],metadata_empty_tags=audit['metadata']['empty_tags'],
            collapsed_observations=audit['events']['collapsed_repeat_observations']),
        collection=collection,
        official_source_followup=dict(status='not_started_no_network_in_this_run',
            existing_evidence='P02 official schema/contest/Practice audit and approved temporal-evidence-v1 reused',
            confirmed_additional_problems=0,
            action='review a named source and bounded collection budget before any new source crawl; no availability relaxation'),
        open_decisions=dict(gate_threshold_values=None,gate_threshold_scope=None,main_cutoffs=None,
            minimum_proficiency_evidence=None,challenge_band=None,
            main_collection_budget_and_schedule=None,
            basis='Review distributions and pilot/main scope before choosing thresholds; no values inferred automatically'),
        limitations=['Development dataset is not the G2-approved main dataset.' if dataset else
            'Pilot development cohort is not the reviewed main dataset.' if pilot else
            'Smoke10 users is not the50–100-user pilot or main dataset.',
            'Current-verdict proxy and catalog snapshot gap remain; offline EDA does not validate solvability or learning gains.',
            'Tag groups overlap; ratios and distinct pairs use explicit denominators.',
            'No estimator tuning, challenge band selection, model training, Test access or automatic protocol change.'])
    decision=_decision(result,protocol)
    result['gate_decision']=dict(status=decision.status,reasons=decision.reasons,main_experiment_allowed=False)
    output.mkdir(parents=True,exist_ok=False)
    report_path=output/'report.json'
    report_path.write_text(_json(result)+'\n',encoding='utf-8')
    scope_name='dataset phát triển' if dataset else 'pilot' if pilot else 'smoke'
    review=(f"# P05 — Gói review dữ liệu {scope_name}\n\nPhạm vi: {len(users)} users, cutoff {view.cutoff.isoformat()}; chưa phải dataset chính.\n\n"
        f"- Bài đã thử/AC theo user và submissions/bài: xem `report.json`, mục `eda`.\n"
        f"- Không có lịch sử trước cutoff: {eda['overall']['users_without_attempts']} users.\n"
        f"- Không có AC cá nhân kèm rating dùng cho Proficiency: {eda['proficiency_evidence']['users_without_rated_individual_ac']} users; ngưỡng tối thiểu chưa chọn.\n"
        f"- Coverage: {counts['global_candidates']}/{counts['catalog']} trong catalog snapshot, không đại diện đầy đủ catalog thực tế tại cutoff.\n"
        f"- Nhãn phát triển: {data04['positive_pairs']} cặp, {data04['users_with_labels']} users; không là kết quả mô hình.\n"
        f"- Gate: **{decision.status}**; thực nghiệm chính chưa được phép.\n\n"
        "## Các quyết định cần review\n\n"
        "1. Xác nhận giờ/tuần, deadline/rubric và ảnh hưởng lịch trước khi cam kết các Phase sau.\n"+
        ("2. Review kết quả dữ liệu phát triển và nhu cầu thu thêm; không tự mở rộng crawl.\n" if dataset else
        "2. Review kết quả pilot và phạm vi/ngân sách bước thu tiếp nếu cần; không tự mở rộng crawl.\n" if pilot else
        "2. Duyệt phạm vi/cohort, run ID mới và ngân sách requests/thời gian cho pilot50–100 users; không sửa run smoke đã complete.\n")+
        "3. Xác nhận còn kiểm chứng gì về metadata/Practice/verdict và nguồn bổ sung nào thực sự cần.\n"+
        ("4. Chuẩn bị G2: chốt ngưỡng có đơn vị/phạm vi và protocol bằng dữ liệu phát triển; chưa được tự tuyên bố Gate PASS.\n" if dataset else
        "4. Sau pilot, review G1; dữ liệu chính/G2 cần ngưỡng có đơn vị, phạm vi và bằng chứng riêng.\n")+
        "5. Giữ Test ngoài cửa sổ phát triển hoặc loại users đã audit theo G2; chưa chọn cutoffs/ngưỡng từ Test.\n\n"
        "Các ngưỡng Gate/Proficiency, challenge band và protocol vẫn chưa được chốt. Báo cáo này không phê duyệt crawl hoặc Gate PASS.\n")
    (output/'review.md').write_text(review,encoding='utf-8')
    revision=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,check=False)
    manifest=dict(status='complete',artifact_kind='dataset_development_review' if dataset else 'pilot_development_review' if pilot else 'smoke_pilot_review',report_id=config['run_id'],
        snapshot_id=snapshot.snapshot_id,scope=config['purpose'],research_gate=decision.status,
        config=config,config_sha256=_sha(path.read_bytes()),
        inputs={record_path(p,root):_sha(p.read_bytes()) for p in (p04_path,view_path,normalized_path,raw_path,protocol_path)},
        outputs={name:_sha((output/name).read_bytes()) for name in ('report.json','review.md')},
        code_revision=revision.stdout.strip() if revision.returncode==0 else 'unversioned-fixture',
        source_checksums={str(p.relative_to(root)):_sha(p.read_bytes()) for folder,pattern in
            [('src','*.py'),('tests','*.py'),('configs','*.yaml')] for p in sorted((root/folder).rglob(pattern))},
        runtime=dict(python=platform.python_version()),
        created_at=datetime.now(timezone.utc).isoformat())
    with (output/'manifest.json').open('x',encoding='utf-8') as stream:
        stream.write(_json(manifest)+'\n')
    return PilotReport(config['run_id'],snapshot.snapshot_id,config['purpose'],report_path)


def check_gate(report: PilotReport, config_path: Path) -> GateDecision:
    path=config_path.resolve()
    config,root=_config(path)
    expected=_path(root,config['output_root'])/config['run_id']/'report.json'
    if report.scope!=config['purpose'] or report.report_path.resolve()!=expected.resolve():
        raise ValueError('report scope/path differs from analysis config')
    manifest=json.loads(expected.with_name('manifest.json').read_text(encoding='utf-8'))
    expected_kind='dataset_development_review' if config['purpose']=='dataset_development_review' else 'pilot_development_review' if config['purpose']=='pilot_development_review' else 'smoke_pilot_review'
    if manifest.get('status')!='complete' or manifest.get('artifact_kind')!=expected_kind or manifest.get('scope')!=config['purpose']:
        raise ValueError('completed pilot report required')
    if manifest['config_sha256']!=_sha(path.read_bytes()):
        raise ValueError('analysis config differs from published report')
    for name,digest in manifest['outputs'].items():
        if _sha((expected.parent/name).read_bytes())!=digest:
            raise ValueError('pilot report integrity mismatch')
    for name,digest in manifest['inputs'].items():
        if _sha(_path(root,name).read_bytes())!=digest:
            raise ValueError('pilot input changed after publication')
    data=json.loads(expected.read_text(encoding='utf-8'))
    return _decision(data,ProtocolConfig.from_path(_path(root,config['protocol_path'])))
