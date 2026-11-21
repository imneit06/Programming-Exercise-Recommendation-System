"""Stream development candidates and Solved/Attempted labels for G2 review.

No model training, ranking metrics, Gate approval or Test run is performed.
"""
import argparse
from collections import Counter
from dataclasses import fields
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import record_path
from pers.data.datasets import _json, _path
from pers.data.freeze import _digest
from pers.evaluation.labels import _config, _label_reader
from pers.experiments import _environment
from pers.recommendation.candidates import build_candidate_sets, load_as_of


def _payload(obj):
    result={field.name:getattr(obj,field.name) for field in fields(obj)}
    for key,value in result.items():
        if isinstance(value,datetime):result[key]=value.isoformat()
        elif key in {'counts','exclusion_reasons'}:result[key]=dict(value)
    return result


def prepare_validation(config_path):
    path=Path(config_path).resolve()
    config_digest=_digest(path)
    config,root=_config(path)
    output=_path(root,_path(root,config['output_root'])/config['run_id'])
    if output.exists():raise FileExistsError('validation preparation already exists; use a new run ID')
    view_path=_path(root,config['as_of_manifest'])
    view_digest=_digest(view_path)
    normalized_path=_path(root,config['normalized_manifest'])
    view=load_as_of(view_path,include_events=False)
    normalized=json.loads(normalized_path.read_text(encoding='utf-8'))
    snapshot=SnapshotManifest.from_dict(normalized['contract'])
    end=utc_datetime(config['window_end'],'window_end')
    pins={path:config_digest,view_path:view_digest}
    code_pins={p:_digest(p) for p in sorted((root/'src').rglob('*.py'))}
    vm=json.loads(view_path.read_text(encoding='utf-8'))
    for file,digest in pins.items():
        if _digest(file)!=digest:raise ValueError('preparation input changed during initial load')
    pins.update({view_path.parent/name:digest for name,digest in vm['outputs'].items()})
    if any(output==p.parent or output.is_relative_to(p.parent) or p.is_relative_to(output) for p in [view_path,normalized_path]):
        raise ValueError('preparation output overlaps published input')
    counters={kind:Counter() for kind in ('solved','attempted')}
    exclusions=Counter()
    outputs={}
    per_user=[]
    global_counts=None

    def write(relative,body):
        dest=output/relative
        dest.write_bytes(gzip.compress((_json(body)+'\n').encode('utf-8'),mtime=0))
        outputs[relative]=_digest(dest)

    with _label_reader(snapshot,view.cutoff,end,path) as (bounded,complete,build):
        pins.update(build.sources.inputs)
        if not output.is_relative_to(root):raise ValueError('preparation output must stay inside workspace')
        protected=[p.parent for p in (*build.sources.source_manifests,*build.sources.raw_manifests)]
        if any(output==p or output.is_relative_to(p) for p in protected):
            raise ValueError('preparation output overlaps a provenance directory')
        for file in pins:
            if file.is_relative_to(output):
                raise ValueError('preparation output overlaps a provenance input')
        output.mkdir(parents=True)
        for name in ('candidates','solved','attempted'):(output/name).mkdir()
        parents=[record_path(p,root) for p in build.sources.source_manifests]
        raw=[record_path(p,root) for p in build.sources.raw_manifests]
        for candidate in build_candidate_sets(bounded,sorted(complete)):
            # Candidate generation uses ONLY cutoff views; future rows enter below.
            solved=build(candidate)
            attempted=build(candidate,relevance='attempted')
            counts={k:candidate.counts[k] for k in ('catalog','practice_confirmed','practice_unknown',
                'practice_excluded','missing_rating','global_candidates')}
            if global_counts is None:global_counts=counts
            elif counts!=global_counts:raise ValueError('global candidate counts differ')
            uid=candidate.user_id
            write('candidates/'+uid+'.json.gz',_payload(candidate))
            write('solved/'+uid+'.json.gz',_payload(solved))
            write('attempted/'+uid+'.json.gz',dict(user_id=uid,candidate_set_id=candidate.candidate_set_id,
                cutoff=view.cutoff.isoformat(),window_end=end.isoformat(),**attempted))
            row=dict(user_id=uid,candidates=len(candidate.problem_ids),
                sensitivity_candidates=len(candidate.sensitivity_problem_ids))
            for kind,label in [('solved',_payload(solved)),('attempted',attempted)]:
                n=len(label['problem_ids'])
                counters[kind].update(positive_pairs=n,users_with_labels=int(n>0),
                    sensitivity_positive_pairs=len(label['sensitivity_problem_ids']))
                row[kind]=n
            exclusions.update(solved.exclusion_reasons.values())
            per_user.append(row)
            if len(per_user)%100==0:print(f'Prepared Validation users: {len(per_user)}/{len(complete)}',flush=True)
    if not per_user:raise ValueError('empty collected cohort')
    result=dict(run_id=config['run_id'],research_gate='PENDING',purpose='validation_data_preparation_not_experiment',
        snapshot_id=snapshot.snapshot_id,view_id=view.view_id,cutoff=view.cutoff.isoformat(),window_end=end.isoformat(),
        observed_through=view.observed_through.isoformat(),users=len(per_user),global_counts=global_counts,
        candidate_pairs=sum(r['candidates'] for r in per_user),
        sensitivity_candidate_pairs=sum(r['sensitivity_candidates'] for r in per_user),
        solved=dict(counters['solved']),attempted=dict(counters['attempted']),
        solved_exclusion_counts=dict(exclusions),test_labels_loaded=False,
        candidate_coverage=global_counts['global_candidates']/global_counts['catalog'] if global_counts['catalog'] else None,
        coverage_denominator='entire pinned historical catalog; not entire Codeforces problem universe',
        policies=dict(solved='first-ac-practice-temporal-evidence-v1',attempted='attempted-practice-evaluator-v1'),
        limitations=['Collector completeness is observed scope, not guaranteed platform history.',
            'Current-verdict/participant proxy and historical catalog gaps remain.',
            'No training, ranking metrics, G2 approval or Test labels.'])
    import duckdb
    with duckdb.connect() as db:
        train=db.execute('''SELECT count(*),count(DISTINCT user_id),count(DISTINCT problem_id)
            FROM (SELECT DISTINCT e.user_id,e.problem_id
                  FROM read_parquet(?) e JOIN read_parquet(?) p USING(problem_id)
                  WHERE e.verdict='OK' AND e.train_activity_eligible AND p.rating IS NOT NULL)''',
            [str(view.views['events']),str(view.views['problems'])]).fetchone()
    result['train']=dict(rated_individual_ac_pairs=train[0],users_with_rated_individual_ac=train[1],
        problems_with_rated_individual_ac=train[2])
    for kind in counters:result[kind]['users_without_labels']=len(per_user)-result[kind]['users_with_labels']
    for filename,body in [('summary.json',result),('per_user.json',per_user)]:
        (output/filename).write_bytes((_json(body)+'\n').encode('utf-8'))
        outputs[filename]=_digest(output/filename)
    lines=['# Chuẩn bị dữ liệu Validation','',
        f"Users: {len(per_user)}. Gate: PENDING. Không train hoặc mở Test.",'',
        '| Ground truth | User có nhãn | User không có nhãn | Positive pairs | Sensitivity pairs |',
        '| --- | ---: | ---: | ---: | ---: |']
    for kind in ('solved','attempted'):
        c=result[kind]
        lines.append(f"| {kind.title()} | {c['users_with_labels']} | {c['users_without_labels']} | {c['positive_pairs']} | {c['sensitivity_positive_pairs']} |")
    lines+=['',f"Candidate pairs: {result['candidate_pairs']}. Catalog: {global_counts['catalog']}.",
        'Solved: first AC trên mọi hoạt động phải là Practice trong cửa sổ và bài thuộc candidates tại cutoff.',
        'Attempted: submission Practice cá nhân hợp lệ trong cửa sổ; giữ retry và SKIPPED theo policy đã duyệt.',
        'Sensitivity loại cặp liên quan SKIPPED và dùng sensitivity candidates; không đổi candidates bằng Accepted tương lai.',
        'Đây là audit dữ liệu để review G2, không phải kết quả mô hình.','']
    (output/'report.md').write_bytes(('\n'.join(lines)).encode('utf-8'))
    outputs['report.md']=_digest(output/'report.md')
    for file,digest in {**pins,**code_pins}.items():
        if _digest(file)!=digest:raise ValueError('preparation input changed before publication')
    manifest=dict(status='complete',artifact_kind='validation_dual_relevance_preparation',run_id=config['run_id'],
        research_gate='PENDING',test_labels_loaded=False,config=config,
        inputs={record_path(p,root):h for p,h in pins.items()},source_manifests=parents,raw_manifests=raw,
        environment=_environment(root),outputs=outputs,created_at=datetime.now(timezone.utc).isoformat(),
        source_checksums={record_path(p,root):h for p,h in code_pins.items()})
    (output/'manifest.json').write_bytes((_json(manifest)+'\n').encode('utf-8'))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    args=parser.parse_args()
    result=prepare_validation(args.config)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
