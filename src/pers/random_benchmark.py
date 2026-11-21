"""CLI for the supplementary random benchmark, isolated from temporal gates/Test."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
import statistics
import time

import numpy as np
import yaml

from pers.core.contracts import RecommendationRequest
from pers.core.paths import config_root, resolve_path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.experiments import (_artifacts, _candidate_summary, _environment, _fallback_stats,
    _jsonable, _load_experiments, _reference, _report_summary, _user_rows)
from pers.models.bpr import train_bpr
from pers.models.content import train_content
from pers.models.hybrid import load_hybrid_config, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.random_data import POLICY, STAGES, load_labels, load_stage, prepare_config, write_json
from pers.recommendation.service import recommend_many

METRICS = ('macro_precision','macro_recall','macro_ndcg','macro_hit_rate','macro_mrr','macro_band_ratio','gap_mean')


def _summary(models):
    return {family:{metric:dict(mean=statistics.mean(values) if values else None,
        std=statistics.stdev(values) if len(values)>1 else None,applicable_runs=len(values))
        for metric in METRICS for values in [[m['report'][metric] for m in models
            if m['model']==family and m['report'][metric] is not None]]}
        for family in ('popularity','content','bpr','hybrid')}


def _stage(dataset, stage, configs, seeds, output, verify):
    view, users, candidates = load_stage(dataset,stage)
    profiles = build_profiles(view,users,configs['profiles_config'])
    counts = {c.user_id:len(c.problem_ids) for c in candidates}
    models, ranked_runs = [], {}

    def score(family,seed,bundle,train_seconds):
        name = family if seed is None else f'{family}/seed-{seed}'
        print(f'{stage}: scoring {name}; heldout labels not loaded.',flush=True)
        began = time.perf_counter()
        results = recommend_many([RecommendationRequest(u,K,{},bundle.model_id) for u in users],bundle,view,candidates)
        rows = [(r.ranked,r.fallback_flags) for r in results]
        ranked_runs[name] = rows
        models.append(dict(run=name,model=family,seed=seed,model_id=bundle.model_id,
            artifacts=_artifacts(bundle.artifacts),fallback=_fallback_stats(rows),
            train_seconds=train_seconds,score_seconds=time.perf_counter()-began))

    began = time.perf_counter()
    popularity = train_popularity(view)
    score('popularity',None,popularity,time.perf_counter()-began)
    began = time.perf_counter()
    content = train_content(view,profiles,configs['content_config'])
    score('content',None,content,time.perf_counter()-began)
    factor_files = {}
    for seed in seeds:
        print(f'{stage}: fitting BPR seed {seed}.',flush=True)
        began = time.perf_counter()
        raw = train_bpr(view,configs['bpr_config'],seed,fallback=None)
        elapsed = time.perf_counter()-began
        fallback = replace(raw,scorer=replace(raw.scorer,fallback=content.scorer),
            artifacts={**raw.artifacts,'has_user_fallback':True})
        score('bpr',seed,fallback,elapsed)
        scorer = raw.scorer
        if not np.isfinite(scorer.user_factors).all() or not np.isfinite(scorer.item_factors).all():
            raise ValueError('nonfinite random BPR factors')
        factor = output/f'seed-{seed}-factors.npz'
        with factor.open('xb') as stream:
            np.savez_compressed(stream,user_factors=scorer.user_factors,item_factors=scorer.item_factors,
                users=np.array(sorted(scorer.user_index,key=scorer.user_index.__getitem__)),
                items=np.array(sorted(scorer.item_index,key=scorer.item_index.__getitem__)))
        factor_files[factor.name] = _digest(factor)
        began = time.perf_counter()
        hybrid = train_hybrid(view,profiles,raw,configs['hybrid_config'])
        hybrid = replace(hybrid,artifacts={**hybrid.artifacts,'shared_factors':True,
            'cf_source_run':f'bpr/seed-{seed}','cf_parameters':_artifacts(raw.artifacts)})
        score('hybrid',seed,hybrid,time.perf_counter()-began)
    # Materialize all model rankings before evaluator-only heldout data can enter.
    verify()
    labels = load_labels(dataset,stage,candidates)
    per_user = {}
    for model in models:
        rows = ranked_runs[model['run']]
        report = evaluate([r for r,_ in rows],labels,profiles,configs['profiles_config'])
        model['report'] = _report_summary(report)
        per_user[model['run']] = _user_rows(report,counts,rows)
    verify()
    write_json(output/'per_user.json',per_user)
    write_json(output/'rankings.json',{name:[dict(user_id=r.user_id,candidate_set_id=r.candidate_set_id,
        items=[_jsonable(vars(i)) for i in r.items]) for r,_ in rows] for name,rows in ranked_runs.items()})
    positives=[len(label.problem_ids) for label in labels if label.problem_ids]
    result = dict(stage='random_'+stage,view_id=view.view_id,users=len(users),
        history_before=view.cutoff.isoformat(),candidates=_candidate_summary(counts),
        labels=dict(users_with_labels=len(positives),users_without_labels=len(users)-len(positives),
            positive_pairs=sum(positives),macro_recall_ceiling_at_10=statistics.mean(min(K,n)/n for n in positives) if positives else None),
        models=models,summary=_summary(models),factor_files=factor_files)
    write_json(output/'summary.json',result['summary'])
    return result


def run_config(config_path):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    if data.get('schema_version')!='0.1':
        raise ValueError('unsupported random config version')
    recipe_path,recipe_sha = _reference(root,data['experiments_config'],'experiments_config')
    if _digest(recipe_path)!=recipe_sha:
        raise ValueError('experiments recipe checksum mismatch')
    recipe = _load_experiments(recipe_path)
    if recipe.get('models')!=['popularity','content','bpr','hybrid']:
        raise ValueError('random benchmark requires fixed four-method recipe')
    recipe_root = config_root(recipe_path)
    refs = {name:_reference(recipe_root,recipe[name],name) for name in
        ('profiles_config','content_config','bpr_config','hybrid_config')}
    configs = {name:value[0] for name,value in refs.items()}
    if _load_band(configs['profiles_config'])!=_load_band(configs['content_config']):
        raise ValueError('random reference/content band mismatch')
    band, parameters = load_hybrid_config(configs['hybrid_config'])
    if parameters['variant']!='hybrid' or _load_band(configs['profiles_config'])!=(band['delta_low'],band['delta_high']):
        raise ValueError('random hybrid variant/band mismatch')
    dataset = resolve_path(root,data['dataset_root'])/'manifest.json'
    dataset_body = json.loads(dataset.read_text(encoding='utf-8'))
    if 'frozen_manifest' in data and dataset_body.get('provenance',{}).get('preparation_config',{}).get('sha256')!=_digest(config_path):
        raise ValueError('random dataset/config provenance mismatch')
    # IDs must be plain folder names; do not permit traversal or overwriting runs.
    run_id=data['run_id']
    import re
    if not isinstance(run_id,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',run_id):
        raise ValueError('invalid random run ID')
    output = resolve_path(root,data['output_root'])/run_id
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('random output must be new and inside workspace')
    pinned = {config_path:_digest(config_path),recipe_path:recipe_sha,dataset:_digest(dataset),
        **{path:sha for path,sha in refs.values()}}
    sources = {p:_digest(p) for p in Path(__file__).parent.rglob('*.py')}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pinned,**sources}.items()):
            raise ValueError('random source/config/dataset changed during run')
    verify()
    environment = _environment(root)
    started = datetime.now(timezone.utc).isoformat()
    output.mkdir(parents=True)
    stages = {}
    for stage in STAGES:
        directory = output/stage
        directory.mkdir()
        stages[stage] = _stage(dataset,stage,configs,recipe['seeds'],directory,verify)
    # Finish only if every prepared byte remains pinned, including masked views and labels.
    for name,sha in dataset_body['outputs'].items():
        path=dataset.parent/name
        if not path.resolve().is_relative_to(dataset.parent.resolve()) or _digest(path)!=sha:
            raise ValueError('prepared random benchmark checksum mismatch')
    verify()
    lines = ['# Random AC-pair benchmark', '',
        'Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. '
        'Không mở Test temporal. Validation dùng Train; random Test refit Train + Validation. '
        'Các tham số cố định trước cả hai stage; không tuning.', '',
        'Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. '
        'Mean ± sample SD cho ba seed BPR/Hybrid, baseline xác định có SD N/A. '
        'Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.', '']
    for stage,result in stages.items():
        label_stats=result['labels']
        ceiling=label_stats['macro_recall_ceiling_at_10']
        lines += ['## Random '+stage, '',
            f"User không nhãn: {label_stats['users_without_labels']}/{result['users']}; "
            'trần macro Recall@10: '+('N/A' if ceiling is None else f'{ceiling:.8f}')+'.', '',
            '| Model | Labelled users | Positives | P@10 | R@10 | NDCG@10 | HR@10 | MRR@10 | Band ratio | Gap |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
        for family,summary in result['summary'].items():
            report=next(m['report'] for m in result['models'] if m['model']==family)
            cells=[family,str(report['ranking_users']),str(report['total_positives'])]
            for metric in METRICS:
                row=summary[metric]
                cells.append('N/A' if row['mean'] is None else f"{row['mean']:.8f}"+
                    (f" ± {row['std']:.8f}" if row['std'] is not None else ''))
            lines.append('| '+' | '.join(cells)+' |')
        lines += ['', 'Ranking–Challenge Trade-off: đối chiếu cặp (NDCG@10, Band ratio) của từng mô hình ở bảng trên; '
            'đây là cấu hình cố định, không phải kết quả quét Pareto hoặc kiểm định ý nghĩa.', '']
    lines += ['Khác temporal cả cách chia, nhãn, lịch sử và cohort đánh giá. Không diễn giải mức tăng là '
        'cải thiện dự đoán tương lai hoặc learning improvement. Recall bị giới hạn bởi 10/số nhãn mỗi user.','']
    (output/'report.md').write_text('\n'.join(lines),encoding='utf-8')
    write_json(output/'summary.json',{s:r['summary'] for s,r in stages.items()})
    manifest = dict(status='complete',artifact_kind='random_benchmark_run',protocol_kind=POLICY,
        run_id=run_id,started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),
        original_temporal_test_labels_loaded=False,heldout_labels_used_by_trainers=False,
        parameters_fixed_before_random_test=True,seeds=recipe['seeds'],split_seed=dataset_body['split_seed'],
        dataset=dict(path=str(dataset),sha256=pinned[dataset]),environment=environment,
        configs={str(p):sha for p,sha in pinned.items() if p!=dataset},
        source_checksums={str(p.relative_to(Path(__file__).parent)):sha for p,sha in sources.items()},
        stages=stages,outputs={p.relative_to(output).as_posix():_digest(p) for p in output.rglob('*') if p.is_file()})
    write_json(output/'manifest.json',manifest)
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','run'])
    parser.add_argument('--config',required=True,type=Path)
    args=parser.parse_args()
    path=prepare_config(args.config) if args.action=='prepare' else run_config(args.config)
    print('Complete: '+str(path),flush=True)


if __name__=='__main__':
    main()
