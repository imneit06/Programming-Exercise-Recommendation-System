"""Evaluate fixed AC-trained Validation rankings against Solved AND Attempted.

Run after a completed ranking export. No training, rescoring, Test or selection.
"""
import argparse
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import re
import statistics
import tempfile

import duckdb
import numpy as np
import yaml

from pers.core.contracts import CandidateSet, SnapshotManifest, MAX_RECOMMENDATIONS, utc_datetime
from pers.core.paths import config_root, record_path, relocation_config, resolve_output
from pers.data.datasets import _exact_keys, _path
from pers.core.provenance import _digest
from pers.data.run_inputs import _verified_validation
from pers.data.temporal import _query_rows
from pers.evaluation.labels import _verified_label_sources, _labels_from_rows
from pers.evaluation.relevance import attempted_from_rows, evaluate_stored
from pers.evaluation.run_inputs import load_validation_labels
from pers.core.provenance import _reference, _environment


POLICY_ID='attempted-practice-evaluator-v1'
TRUTHS=('solved','attempted','solved_sensitivity','attempted_sensitivity')
PRECISION_POLICY=dict(k=10,per_user_denominator=10,macro_cohort='users_with_positive_labels_for_each_relevance',
    no_label_user='excluded_from_macro',empty_ranking_with_labels=0,role='supplementary_not_selection_criterion')
FIRST_HIT_POLICY=dict(k=10,hit_rate='mean(any_hit_in_top10)',mrr='mean(1/first_hit_rank_or_zero)',
    macro_cohort='users_with_positive_labels_for_each_relevance',no_label_user='excluded_from_macro',
    labelled_miss=0,role='supplementary_not_selection_criterion')
CHALLENGE=('challenge_band_low','challenge_band_high','macro_band_ratio','gap_mean','band_ratio_users',
    'users_with_na_ratio','gap_quantiles','total_items','valid_items','missing_items','uncertain_items','short_lists')


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


class StoredSource:
    """Only selected main-model rankings from a completed shared-reference run."""
    def __init__(self, root, spec, context_id, pinned):
        _exact_keys(spec,('name','manifest','config_ids'),'stored main-model source')
        self.name=spec['name']
        if not isinstance(self.name,str) or not re.fullmatch('[a-z0-9_-]+',self.name):
            raise ValueError('invalid stored source name')
        selected=spec['config_ids']
        if (not isinstance(selected,list) or not selected or any(not isinstance(cid,str) or not cid for cid in selected)
                or len(set(selected))!=len(selected)):
            raise ValueError('explicit unique nonempty config_ids required')
        self.selected=set(selected)
        self.path,digest=_reference(root,spec['manifest'],'main-model manifest')
        self.pinned=pinned
        pinned[self.path]=digest
        self.body=body=read(self.path)
        if (body.get('artifact_kind')!='validation_fusion_grid' or body.get('status')!='complete'
                or body.get('stage')!='validation' or body.get('context_id')!=context_id
                or body.get('test_labels_loaded') is not False or body.get('future_labels_used_by_trainers') is not False):
            raise ValueError('completed main-model Validation rankings in the same context required')
        self.table=read(self.output('scoreboard.json'))
        if not self.selected<={r['config_id'] for r in self.table}:
            raise ValueError('selected config not in source')
        self.cohort=read(self.output('cohort.json'))
        self.trials=read(self.output('trials.json'))
        with np.load(self.output('rankings.npz'),allow_pickle=False) as data:
            self.indices=data['indices']
        expected=(len(self.trials),len(self.cohort['users']),MAX_RECOMMENDATIONS)
        if self.indices.shape!=expected or self.indices.dtype.kind not in 'iu':
            raise ValueError('invalid stored rankings shape/dtype')
        if len(set(self.cohort['users']))!=len(self.cohort['users']) or len(set(self.cohort['catalog']))!=len(self.cohort['catalog']):
            raise ValueError('duplicate stored cohort/catalog IDs')

    def output(self,name):
        path=(self.path.parent/name).resolve()
        if not path.is_relative_to(self.path.parent) or name not in self.body.get('outputs',{}):
            raise ValueError('unpublished or unsafe stored output')
        expected=self.body['outputs'][name]
        if _digest(path)!=expected:raise ValueError('stored output checksum mismatch')
        self.pinned[path]=expected
        return path

    def runs(self):
        reports={}
        for group in self.table:
            for row in group['seeds']:
                key=(group['config_id'],row['seed'])
                if key in reports:raise ValueError('duplicate stored trial')
                reports[key]=row['report']
        keys=[(t['config_id'],t['seed']) for t in self.trials]
        if len(keys)!=len(set(keys)) or set(keys)!=set(reports):
            raise ValueError('stored trials/report IDs differ')
        candidates={r['user_id']:r for r in self.cohort['candidates']}
        if len(candidates)!=len(self.cohort['candidates']) or set(candidates)!=set(self.cohort['users']):
            raise ValueError('stored cohort/candidates differ')
        catalog=self.cohort['catalog']
        for ti,trial in enumerate(self.trials):
            if trial['config_id'] not in self.selected:continue
            ranked={}
            for ui,uid in enumerate(self.cohort['users']):
                indices=self.indices[ti,ui]
                valid=indices[indices>=0]
                if (np.any(indices < -1) or np.any(valid>=len(catalog))
                        or np.any(indices[:len(valid)]<0) or np.any(indices[len(valid):]!=-1)):
                    raise ValueError('invalid stored catalog index or padding')
                ranked[uid]=(candidates[uid]['candidate_set_id'],tuple(catalog[int(i)] for i in valid))
            yield trial['config_id'],trial['seed'],reports[(trial['config_id'],trial['seed'])],ranked


def load_relevances(config_path, features, recipe, root, frozen, pinned):
    """Future-only Validation branch; regenerate primary labels as a parity guard."""
    solved=load_validation_labels(config_path,expected_context_id=features.context_id)
    primary={r.user_id:r for r in solved.labels}
    start=features.as_of.cutoff
    end=utc_datetime(frozen['cutoffs']['t_test'],'Validation end')
    normalized_path=_path(root,recipe['normalized_manifest']['path'])
    normalized=read(normalized_path)
    snapshot=SnapshotManifest.from_dict(normalized['contract'])
    if snapshot.snapshot_id!=features.as_of.snapshot_id:
        raise ValueError('relevance snapshot/context differs')
    verified=_verified_label_sources(snapshot,normalized_path,features.as_of.observed_through,root=root)
    complete,horizons=verified.complete,verified.observed_until
    if verified.inputs[normalized_path]!=recipe['normalized_manifest']['sha256']:
        raise ValueError('relevance normalized manifest checksum differs')
    pinned.update(verified.inputs)
    validation_path=_path(root,recipe['validation_manifest']['path'])
    publication=read(validation_path)
    pinned[validation_path]=recipe['validation_manifest']['sha256']
    for name,digest in publication['outputs'].items():pinned[validation_path.parent/name]=digest
    labels={name:{} for name in TRUTHS}
    candidates,audits={},{}
    with tempfile.TemporaryDirectory(prefix='pers-dual-labels-') as working,duckdb.connect(str(Path(working)/'labels.duckdb')) as db:
        db.execute("SET memory_limit='512MB'")
        db.execute('SET threads=2')
        for name in ('submission_versions','submission_observations'):
            db.read_parquet(str(normalized_path.parent/(name+'.parquet'))).create_view(name)
        broken=db.sql('''SELECT count(*) FROM submission_observations o LEFT JOIN submission_versions v USING(version_id)
            WHERE v.version_id IS NULL OR v.submission_id IS DISTINCT FROM o.submission_id''').fetchone()[0]
        if broken:raise ValueError('broken label observation link')
        db.execute('''CREATE TABLE label_rows AS SELECT o.user_id,o.attribution_verified,
            v.submission_id,v.version_id,v.problem_id,v.event_time,v.observed_time,
            v.verdict,v.participant_type,v.is_team,v.ghost
            FROM submission_observations o JOIN submission_versions v USING(version_id)
            WHERE v.observed_time<=?::TIMESTAMPTZ AND (v.event_time IS NULL OR v.event_time<?::TIMESTAMPTZ)''',
            [features.as_of.observed_through.isoformat(),end.isoformat()])
        db.execute('CREATE INDEX label_users ON label_rows(user_id)')
        for index,uid in enumerate(features.user_ids,1):
            if not complete.get(uid) or uid not in horizons or horizons[uid]<end:
                raise ValueError('incomplete user history or label collection horizon')
            if publication['artifact_kind']=='validation_dual_relevance_preparation':
                from pers.evaluation.prepared import read_user
                candidate=CandidateSet(**read_user(validation_path.parent,'candidates',uid))
            else:
                candidate=CandidateSet(**read(validation_path.parent/'candidates'/f'{uid}.json'))
            if (candidate.user_id!=uid or candidate.cutoff!=start or candidate.view_id!=features.as_of.view_id
                    or candidate.snapshot_id!=snapshot.snapshot_id or candidate.candidate_set_id!=primary[uid].candidate_set_id):
                raise ValueError('relevance candidate context differs')
            if tuple(sorted(candidate.problem_ids))!=candidate.problem_ids:
                raise ValueError('candidate order must be sorted for membership checks')
            rows=list(_query_rows(db,'SELECT to_json(t) FROM (SELECT * FROM label_rows WHERE user_id=?) t',[uid]))
            regenerated=_labels_from_rows(rows,start,end,candidate)
            if regenerated!=primary[uid]:raise ValueError('regenerated Solved labels differ from frozen labels')
            attempted=attempted_from_rows(rows,start,end,set(candidate.problem_ids),set(candidate.sensitivity_problem_ids))
            if not set(primary[uid].problem_ids)<=set(attempted['problem_ids']):
                raise ValueError('Solved is not a subset of Attempted; inspect policy parity')
            labels['solved'][uid]=primary[uid].problem_ids
            labels['solved_sensitivity'][uid]=primary[uid].sensitivity_problem_ids
            labels['attempted'][uid]=tuple(attempted['problem_ids'])
            labels['attempted_sensitivity'][uid]=tuple(attempted['sensitivity_problem_ids'])
            candidates[uid]=candidate
            audits[uid]={k:v for k,v in attempted.items() if k not in ('problem_ids','sensitivity_problem_ids')}
            if index%100==0 or index==len(features.user_ids):
                print(f'Validation relevance: {index}/{len(features.user_ids)} users; no Test labels.',flush=True)
    return labels,candidates,audits


def checked_top(ranked,candidates):
    if set(ranked)!=set(candidates):raise ValueError('stored ranking cohort differs')
    result={}
    for uid,(cid,top) in ranked.items():
        c=candidates[uid]
        if cid!=c.candidate_set_id or len(top)>MAX_RECOMMENDATIONS or len(set(top))!=len(top):
            raise ValueError('stored ranking candidate ID/length/duplicates differ')
        for pid in top:
            i=bisect_left(c.problem_ids,pid)
            if i==len(c.problem_ids) or c.problem_ids[i]!=pid:
                raise ValueError('stored ranking contains a non-candidate')
        result[uid]=top
    return result


def compact(report):
    return {k:v for k,v in report.items() if k!='per_user'}


def stats(reports):
    out={}
    for key in ('macro_ndcg','macro_recall','macro_precision','macro_hit_rate','macro_mrr','hit_pairs','users_with_hit'):
        values=[r[key] for r in reports if r[key] is not None]
        name={'macro_ndcg':'ndcg','macro_recall':'recall','macro_precision':'precision',
              'macro_hit_rate':'hit_rate','macro_mrr':'mrr'}.get(key,key)
        out['mean_'+name]=statistics.mean(values) if values else None
        out['std_'+name]=statistics.stdev(values) if len(values)>1 else None
    for key in ('users_evaluated','ranking_users','users_without_labels','total_positives'):
        values={r[key] for r in reports}
        if len(values)!=1:raise ValueError('seed relevance denominators differ')
        out[key]=values.pop()
    return out


def report_markdown(groups):
    def fmt(v):return 'N/A' if v is None else f'{v:.8f}' if isinstance(v,float) else str(v)
    lines=['# Validation — Solved và Attempted','',
        'Cùng top-10 đã lưu của mô hình train bằng AC; không train hoặc score lại. '
        'Solved giữ first-AC Practice; Attempted nhận Practice submission hợp lệ, kể cả thất bại và retry.','',
        'Macro ranking chỉ tính user có nhãn của từng ground truth; user không nhãn là N/A, không phải điểm 0. '
        'NDCG/Recall/Precision/Hit Rate/MRR là mean ± SD mẫu giữa seed; dấu — là một lượt, không có SD. Từng seed ở summary.json. '
        'Precision@10 = hits/10 kể cả danh sách ngắn/rỗng; chỉ macro trên user có nhãn như Recall/NDCG. '
        'Hit Rate@10 tính user có ít nhất một hit; MRR@10 chỉ dùng hit đầu tiên, không hit nhận 0. '
        'Các metric bổ sung không thay tiêu chí chọn cấu hình NDCG@10. '
        'Bảng user chung giúp phân biệt thay đổi relevance với thay đổi mẫu số.','']
    for truth,title in (('solved','Solved'),('attempted','Attempted')):
        lines += [f'## {title}','',
            '| Nguồn / cấu hình | Seeds/lượt | Users có nhãn | Không nhãn | Nhãn | NDCG@10 ± SD | Recall@10 ± SD | Precision@10 ± SD | Hit Rate@10 ± SD | MRR@10 ± SD | Hit pairs TB | Users hit TB | Band Ratio | Mean Gap |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for group in groups:
            s=group['ground_truths'][truth]
            values=[group['source']+'/'+group['config_id'],len(group['seeds']),s['ranking_users'],
                s['users_without_labels'],s['total_positives'],
                fmt(s['mean_ndcg'])+' ± '+('—' if s['std_ndcg'] is None else fmt(s['std_ndcg'])),
                fmt(s['mean_recall'])+' ± '+('—' if s['std_recall'] is None else fmt(s['std_recall'])),
                fmt(s['mean_precision'])+' ± '+('—' if s['std_precision'] is None else fmt(s['std_precision'])),
                fmt(s['mean_hit_rate'])+' ± '+('—' if s['std_hit_rate'] is None else fmt(s['std_hit_rate'])),
                fmt(s['mean_mrr'])+' ± '+('—' if s['std_mrr'] is None else fmt(s['std_mrr'])),
                s['mean_hit_pairs'],s['mean_users_with_hit'],
                group['challenge']['macro_band_ratio'],group['challenge']['gap_mean']]
            lines.append('| '+' | '.join(fmt(v) for v in values)+' |')
        lines.append('')
    lines += ['## Đối chiếu trên user có nhãn ở cả hai ground truth','',
        '| Nguồn / cấu hình | User chung | Solved NDCG | Attempted NDCG | Solved Recall | Attempted Recall | Solved Precision | Attempted Precision | Solved Hit Rate | Attempted Hit Rate | Solved MRR | Attempted MRR |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for g in groups:
        c=g['common_users']
        values=[g['source']+'/'+g['config_id'],c['users'],c['solved']['mean_ndcg'],c['attempted']['mean_ndcg'],
            c['solved']['mean_recall'],c['attempted']['mean_recall'],
            c['solved']['mean_precision'],c['attempted']['mean_precision'],
            c['solved']['mean_hit_rate'],c['attempted']['mean_hit_rate'],
            c['solved']['mean_mrr'],c['attempted']['mean_mrr']]
        lines.append('| '+' | '.join(fmt(v) for v in values)+' |')
    lines += ['','## Difficulty và giới hạn','',
        'Band Ratio/Gap không phụ thuộc relevance khi giữ nguyên rankings, profile và band. '
        'summary.json giữ nguyên challenge metrics từng seed từ report nguồn, không tính lại bằng ground truth khác. '
        'Không so trực tiếp challenge giữa những nguồn dùng estimator/band khác nhau (P08 và P09).',
        'SKIPPED tính là Attempted; nhánh sensitivity loại cặp có SKIPPED và dùng sensitivity candidates trên cùng rankings. '
        'Cả Solved/Attempted sensitivity có số liệu trong summary.json và per_user.json.gz; audit SKIPPED/retry ở labels.json.',
        'Điểm khác giữa hai ground truth không phải cải thiện model. Không chọn thêm tham số hoặc tự đổi tiêu chí Solved. '
        'Không bootstrap/significance, không mở Test hoặc khóa G3. Chỉ các cấu hình được chỉ định trong recipe được đánh giá; không tự quét grid.','']
    return '\n'.join(lines)


def run_evaluation(config_path):
    config_path=Path(config_path).resolve()
    config= yaml.safe_load(config_path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','run_id','output_root','run_config','sources'),'dual evaluation config')
    if config['schema_version']!='0.1' or not isinstance(config['run_id'],str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*',config['run_id']):
        raise ValueError('invalid dual evaluation schema/run ID')
    root=config_root(config_path)
    target=resolve_output(root, Path(config['output_root']) / config['run_id'])
    if not target.is_relative_to(root.resolve()):raise ValueError('output must stay inside workspace')
    if target.exists():raise ValueError('dual output already exists; use a new run ID')
    run_path,run_hash=_reference(root,config['run_config'],'Validation run config')
    features,recipe,recipe_root,frozen=_verified_validation(run_path)
    pinned={config_path:_digest(config_path),run_path:run_hash}
    registry=relocation_config(root)
    if registry is not None:pinned[registry]=_digest(registry)
    if not isinstance(config['sources'],list) or not config['sources']:raise ValueError('ranking sources required')
    sources=[StoredSource(root,s,features.context_id,pinned) for s in config['sources']]
    if len({s.name for s in sources})!=len(sources):raise ValueError('duplicate source names')
    # New evaluator modules only; do not alter source hashes of completed scorers.
    source_root=_source_root()
    code_paths=[Path(__file__),source_root/'src/pers/evaluation/relevance.py',
        source_root/'src/pers/evaluation/labels.py',source_root/'src/pers/data/temporal.py',
        source_root/'src/pers/evaluation/run_inputs.py',source_root/'src/pers/data/run_inputs.py',
        source_root/'src/pers/core/contracts.py',source_root/'src/pers/core/provenance.py']
    code_hashes={p.relative_to(source_root).as_posix():_digest(p) for p in code_paths}
    target.mkdir(parents=True)
    started=datetime.now(timezone.utc).isoformat()
    write(target/'prepared.json',dict(context_id=features.context_id,source_checksums_verified=True,
        new_training_runs=0,new_scoring_runs=0,labels_loaded=False))
    labels,candidates,audits=load_relevances(run_path,features,recipe,recipe_root,frozen,pinned)
    common={u for u in features.user_ids if labels['solved'][u] and labels['attempted'][u]}
    write(target/'labels.json',dict(policy_id=POLICY_ID,cutoff=features.as_of.cutoff.isoformat(),
        window_end=frozen['cutoffs']['t_test'],ground_truths=labels,attempted_audit=audits))
    grouped=defaultdict(list)
    with gzip.open(target/'per_user.json.gz','xt',encoding='utf-8') as stream:
        stream.write('{')
        trial_count=0
        for source in sources:
            seen=set()
            for cid,seed,original,ranked in source.runs():
                if (cid,seed) in seen:raise ValueError('duplicate source configuration/seed')
                seen.add((cid,seed))
                top=checked_top(ranked,candidates)
                evaluated={name:evaluate_stored(top,lab) for name,lab in labels.items()}
                # Relevance replay must preserve the original primary ranking metrics.
                replay_keys=('macro_ndcg','macro_recall','ranking_users','users_without_labels','total_positives','users_evaluated')
                # Old immutable reports predate Precision; compute it from saved
                # top-10, but replay-check it whenever the source declares it.
                if 'macro_precision' in original:replay_keys+=('macro_precision',)
                replay_keys+=tuple(k for k in ('macro_hit_rate','macro_mrr') if k in original)
                for key in replay_keys:
                    if key not in original:
                        raise ValueError('original Solved report is missing required metric: '+key)
                    a,b=evaluated['solved'][key],original[key]
                    if key not in ('macro_ndcg','macro_recall','macro_precision','macro_hit_rate','macro_mrr'):
                        if type(b) is not int or b<0:
                            raise ValueError('original Solved count must be a nonnegative integer: '+key)
                    elif b is not None and (isinstance(b,bool) or not isinstance(b,(int,float)) or not math.isfinite(b) or not 0<=b<=1):
                        raise ValueError('original Solved metric must be finite or N/A: '+key)
                    if (a!=b if a is None or b is None else abs(a-b)>1e-12):
                        raise ValueError('Solved replay differs from original report: '+key)
                comparable={name:evaluate_stored(top,labels[name],common) for name in ('solved','attempted')}
                if trial_count:stream.write(',')
                stream.write(json.dumps(f'{source.name}/{cid}/seed-{seed}')+':')
                json.dump({name:r['per_user'] for name,r in evaluated.items()},stream,separators=(',',':'),allow_nan=False)
                record=dict(seed=seed,ground_truths={name:compact(r) for name,r in evaluated.items()},
                    common_users={name:compact(r) for name,r in comparable.items()},
                    challenge={k:original[k] for k in CHALLENGE if k in original})
                grouped[(source.name,cid)].append(record)
                trial_count+=1
                if trial_count%25==0:print(f'Dual evaluation: {trial_count} stored trials; no training/scoring.',flush=True)
            if not seen:raise ValueError('empty ranking source')
        stream.write('}\n')
    groups=[]
    for (source,cid),records in sorted(grouped.items()):
        groups.append(dict(source=source,config_id=cid,seeds=records,
            ground_truths={name:stats([r['ground_truths'][name] for r in records]) for name in TRUTHS},
            common_users=dict(users=len(common),**{name:stats([r['common_users'][name] for r in records]) for name in ('solved','attempted')}),
            challenge={k:statistics.mean(r['challenge'][k] for r in records) if all(r['challenge'].get(k) is not None for r in records) else None
                for k in ('macro_band_ratio','gap_mean')}))
    summary=dict(context_id=features.context_id,selection_criterion='unchanged: Solved',
        relevance_policy=POLICY_ID,precision_policy=PRECISION_POLICY,first_hit_policy=FIRST_HIT_POLICY,
        groups=groups,trials=trial_count,common_ranking_users=len(common))
    write(target/'summary.json',summary)
    (target/'report.md').write_text(report_markdown(groups),encoding='utf-8')
    # Check source/input stability before the manifest-last publication marker.
    for path,digest in pinned.items():
        if _digest(path)!=digest:raise ValueError('dual input changed before publication')
    for path in code_paths:
        if _digest(path)!=code_hashes[path.relative_to(source_root).as_posix()]:raise ValueError('dual evaluator source changed')
    _verified_validation(run_path)
    write(target/'manifest.json',dict(schema_version='0.1',artifact_kind='dual_ground_truth_validation',status='complete',
        stage='validation',context_id=features.context_id,freeze_id=features.freeze_id,
        snapshot_id=features.as_of.snapshot_id,view_id=features.as_of.view_id,
        protocol_version=features.protocol_version,policy_versions=dict(features.policy_versions),
        cutoff=features.as_of.cutoff.isoformat(),window_end=frozen['cutoffs']['t_test'],
        users=len(features.user_ids),trials=trial_count,new_training_runs=0,new_scoring_runs=0,
        test_labels_loaded=False,future_labels_used_by_trainers=False,g3_locked=False,
        started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),environment=_environment(root),
        policy_id=POLICY_ID,precision_policy=PRECISION_POLICY,first_hit_policy=FIRST_HIT_POLICY,
        selection_criterion='unchanged: Solved',source_sha256=code_hashes,
        selected_configs={s.name:sorted(s.selected) for s in sources},
        inputs={record_path(p,root):h for p,h in pinned.items()},
        outputs={p.name:_digest(p) for p in target.iterdir() if p.is_file()}))
    return target/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True)
    args=parser.parse_args()
    print(run_evaluation(args.config))


if __name__=='__main__':
    main()
