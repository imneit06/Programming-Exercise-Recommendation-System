"""CLI for the supplementary random benchmark, isolated from temporal gates/Test."""
import argparse
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import statistics
import time

import numpy as np
import yaml

from pers.core.contracts import RecommendationRequest
from pers.core.paths import config_root, resolve_path, resolve_output
from pers.core.provenance import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.experiments.common import _artifacts, _candidate_summary, _fallback_stats, _jsonable, _report_summary, _user_rows
from pers.core.provenance import _environment, _reference
from pers.experiments.temporal.runner import _load_experiments
from pers.models.bpr import train_bpr
from pers.models._cf_common import load_config as load_additional_cf_config
from pers.models.itemknn import train_itemknn
from pers.models.als import train_als
from pers.models.weighted_feedback import train_pairwise, train_weighted_als
from pers.models.content import train_content
from pers.models.hybrid import load_hybrid_config, train_hybrid
from pers.models.popularity import train_popularity
from pers.profiles import build_profiles
from pers.experiments.random_ac.preparation import POLICY, STAGES, execution_stages, load_labels, load_stage, prepare_config, write_json
from pers.recommendation.service import recommend_many

METRICS = ('macro_precision','macro_recall','macro_ndcg','macro_hit_rate','macro_mrr','macro_band_ratio','gap_mean')


def _summary(models):
    return {family:{metric:dict(mean=statistics.mean(values) if values else None,
        std=statistics.stdev(values) if len(values)>1 else None,applicable_runs=len(values))
        for metric in METRICS for values in [[m['report'][metric] for m in models
            if m['model']==family and m['report'][metric] is not None]]}
        for family in dict.fromkeys(m['model'] for m in models)}


def _stage(dataset, stage, configs, seeds, output, verify, selected=('popularity','content','bpr','hybrid'),
           *, extended_k=None, weighted_feedback=None, benchmark_policy=POLICY):
    print(f'{stage.title()}: building candidates from retained history.', flush=True)
    policy_args = {} if benchmark_policy == POLICY else {'policy': benchmark_policy}
    view, users, candidates = load_stage(dataset,stage,**policy_args)
    print(f'{stage.title()}: candidates ready for {len(users)} users.', flush=True)
    profiles = build_profiles(view,users,configs['profiles_config'])
    counts = {c.user_id:len(c.problem_ids) for c in candidates}
    models, ranked_runs = [], {}
    extended_rankings = {}

    def score(family,seed,bundle,train_seconds):
        name = family if seed is None else f'{family}/seed-{seed}'
        print(f'{stage}: scoring {name}; heldout labels not loaded.',flush=True)
        began = time.perf_counter()
        if extended_k:
            from pers.recommendation.service import rank_offline

            extended_rankings[name] = rank_offline(bundle, view, candidates, k=extended_k)
            rows = []
            for ranking in extended_rankings[name]:
                prefix = replace(ranking, items=ranking.items[:K])
                flags = {entry.score_source for entry in prefix.items} - {bundle.primary_source}
                if any(entry.score is None for entry in prefix.items):
                    flags.add('missing_score')
                rows.append((prefix, tuple(sorted(flags))))
        else:
            results = recommend_many([RecommendationRequest(u,K,{},bundle.model_id) for u in users],bundle,view,candidates)
            rows = [(r.ranked,r.fallback_flags) for r in results]
        ranked_runs[name] = rows
        models.append(dict(run=name,model=family,seed=seed,model_id=bundle.model_id,
            artifacts=_artifacts(bundle.artifacts),fallback=_fallback_stats(rows),
            train_seconds=train_seconds,score_seconds=time.perf_counter()-began))

    if 'popularity' in selected:
        began = time.perf_counter()
        popularity = train_popularity(view)
        score('popularity',None,popularity,time.perf_counter()-began)
    began = time.perf_counter()
    content = train_content(view,profiles,configs['content_config'])
    if 'content' in selected:
        score('content',None,content,time.perf_counter()-began)
    factor_files = {}
    for seed in seeds if 'bpr' in selected else ():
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
        if 'hybrid' in selected:
            began = time.perf_counter()
            hybrid = train_hybrid(view,profiles,raw,configs['hybrid_config'])
            hybrid = replace(hybrid,artifacts={**hybrid.artifacts,'shared_factors':True,
                'cf_source_run':f'bpr/seed-{seed}','cf_parameters':_artifacts(raw.artifacts)})
            score('hybrid',seed,hybrid,time.perf_counter()-began)
    if 'itemknn' in selected:
        print(f'{stage}: fitting ItemKNN cosine; heldout labels not loaded.',flush=True)
        began=time.perf_counter()
        bundle=train_itemknn(view,configs['additional_cf_config'],fallback=content.scorer)
        score('itemknn',None,bundle,time.perf_counter()-began)
    if 'als' in selected:
        for seed in seeds:
            print(f'{stage}: fitting ALS seed {seed}; heldout labels not loaded.',flush=True)
            began=time.perf_counter()
            bundle=train_als(view,configs['additional_cf_config'],seed,fallback=content.scorer)
            score('als',seed,bundle,time.perf_counter()-began)
            scorer=bundle.scorer
            factor=output/f'als-seed-{seed}-factors.npz'
            with factor.open('xb') as stream:
                np.savez_compressed(stream,user_factors=scorer.user_factors,item_factors=scorer.item_factors,
                    users=np.array(sorted(scorer.user_index,key=scorer.user_index.__getitem__)),
                    items=np.array(sorted(scorer.item_index,key=scorer.item_index.__getitem__)))
            factor_files[factor.name]=_digest(factor)
    if weighted_feedback is not None:
        for seed in seeds:
            if 'weighted_als' in selected:
                began = time.perf_counter()
                bundle = train_weighted_als(view, configs['additional_cf_config'], seed,
                    weighted_feedback['attempt_confidence'], content.scorer)
                score('weighted_als', seed, bundle, time.perf_counter()-began)
            for name, weight in [('bpr_control', 0.), ('weighted_bpr', weighted_feedback['attempt_weight'])]:
                if name in selected:
                    print(f'{stage}: fitting {name} seed {seed}.', flush=True)
                    began = time.perf_counter()
                    bundle = train_pairwise(view, configs['bpr_config'], seed, weight,
                        weighted_feedback['batch_size'], content.scorer)
                    score(name, seed, bundle, time.perf_counter()-began)
    # Materialize all model rankings before evaluator-only heldout data can enter.
    verify()
    labels = load_labels(dataset,stage,candidates,**policy_args)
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
    stage_prefix = 'random' if benchmark_policy == POLICY else 'per_user_temporal'
    result = dict(stage=stage_prefix+'_'+stage,view_id=view.view_id,users=len(users),
        history_before=view.cutoff.isoformat(),candidates=_candidate_summary(counts),
        labels=dict(users_with_labels=len(positives),users_without_labels=len(users)-len(positives),
            positive_pairs=sum(positives),macro_recall_ceiling_at_10=statistics.mean(min(K,n)/n for n in positives) if positives else None),
        models=models,summary=_summary(models),factor_files=factor_files)
    write_json(output/'summary.json',result['summary'])
    if extended_k:
        from pers.evaluation.top20 import comparison_payload, evaluate_top20, evaluate_top50

        truth = 'random_ac_holdout' if benchmark_policy == POLICY else 'per_user_temporal_ac_holdout'
        def evaluate_at(evaluator):
            return {truth: {(model['model'], model['seed']): evaluator(
                extended_rankings[model['run']], labels, profiles, configs['profiles_config']) for model in models}}
        top50 = evaluate_at(evaluate_top50) if extended_k == 50 else None
        comparison, markdown = comparison_payload(
            models, {family: {truth: row} for family, row in result['summary'].items()},
            evaluate_at(evaluate_top20), top50_by_truth=top50, stage=stage)
        report_name = 'top-k' if extended_k == 50 else 'top20'
        write_json(output/f'{report_name}-summary.json', comparison)
        (output/f'{report_name}-report.md').write_text(markdown, encoding='utf-8')
        write_json(output/f'rankings-top{extended_k}.json', {name: [dict(user_id=r.user_id,
            candidate_set_id=r.candidate_set_id, items=[_jsonable(vars(i)) for i in r.items])
            for r in rows] for name, rows in extended_rankings.items()})
        result['labels']['macro_recall_ceiling_at_20'] = (
            statistics.mean(min(20,n)/n for n in positives) if positives else None)
        if extended_k == 50:
            result['labels']['macro_recall_ceiling_at_50'] = (
                statistics.mean(min(50,n)/n for n in positives) if positives else None)
    return result


def run_config(config_path, *, stages=None):
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    if data.get('schema_version')!='0.1':
        raise ValueError('unsupported random config version')
    selected = execution_stages(data.get('stages') if stages is None else stages)
    recipe_path,recipe_sha = _reference(root,data['experiments_config'],'experiments_config')
    if _digest(recipe_path)!=recipe_sha:
        raise ValueError('experiments recipe checksum mismatch')
    recipe = _load_experiments(recipe_path)
    top20 = recipe.get('exploratory_top20', False)
    top50 = data.get('exploratory_top50', False)
    if type(top50) is not bool or (top50 and not top20):
        raise ValueError('exploratory_top50 requires an exploratory Top 20 model recipe')
    extended_k = 50 if top50 else 20 if top20 else None
    exploratory_test = data.get('exploratory_test', False)
    if type(exploratory_test) is not bool:
        raise ValueError('exploratory_test must be boolean')
    if exploratory_test:
        if not top50 or execution_stages(data.get('stages')) != ('test',) or selected != ('test',):
            raise ValueError('exploratory Top 50 Test requires a dedicated random Test recipe')
    elif top20 and selected != ('validation',):
        raise ValueError('exploratory Top 20/50 requires random Validation only')
    selected_models=recipe.get('models')
    main_models = ['popularity','content','bpr','hybrid']
    extra_models = ['itemknn','als']
    weighted_feedback = recipe.get('weighted_feedback')
    if weighted_feedback is not None and (selected != ('validation',) or not top50 or not data.get('post_test_development')):
        raise ValueError('weighted feedback is supplementary Validation-only Top 50')
    if weighted_feedback is None and selected_models not in (main_models, extra_models) and not (top20 and selected_models == main_models+extra_models):
        raise ValueError('random benchmark requires an approved model set')
    recipe_root = config_root(recipe_path)
    refs = {name:_reference(recipe_root,recipe[name],name) for name in
        ('profiles_config','content_config','bpr_config',
         *(name for name in ('hybrid_config', 'additional_cf_config') if name in recipe))}
    configs = {name:value[0] for name,value in refs.items()}
    if _load_band(configs['profiles_config'])!=_load_band(configs['content_config']):
        raise ValueError('random reference/content band mismatch')
    if 'hybrid_config' in configs:
        band, parameters = load_hybrid_config(configs['hybrid_config'])
        if parameters['variant']!='hybrid' or _load_band(configs['profiles_config'])!=(band['delta_low'],band['delta_high']):
            raise ValueError('random hybrid variant/band mismatch')
    if 'additional_cf_config' in configs:
        load_additional_cf_config(configs['additional_cf_config'])
    dataset = resolve_path(root,data['dataset_root'])/'manifest.json'
    if 'dataset_sha256' in data and _digest(dataset)!=data['dataset_sha256']:
        raise ValueError('random dataset manifest checksum mismatch')
    if type(data.get('post_test_development',False)) is not bool:
        raise ValueError('post_test_development must be boolean')
    if (top20 or 'itemknn' in selected_models) and ('dataset_sha256' not in data or data.get('post_test_development') is not True):
        raise ValueError('supplementary runs require pinned dataset and post-Test development declaration')
    dataset_body = json.loads(dataset.read_text(encoding='utf-8'))
    if 'frozen_manifest' in data and dataset_body.get('provenance',{}).get('preparation_config',{}).get('sha256')!=_digest(config_path):
        raise ValueError('random dataset/config provenance mismatch')
    # IDs must be plain folder names; do not permit traversal or overwriting runs.
    run_id=data['run_id']
    import re
    if not isinstance(run_id,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',run_id):
        raise ValueError('invalid random run ID')
    output_id = run_id if selected==tuple(STAGES) else run_id+'-'+selected[0]
    stage_dir = 'combined' if selected == tuple(STAGES) else selected[0]
    output = resolve_output(root, Path(data['output_root']) / output_id, random_stage=stage_dir)
    if not output.resolve().is_relative_to(root.resolve()) or output.exists():
        raise ValueError('random output must be new and inside workspace')
    pinned = {config_path:_digest(config_path),recipe_path:recipe_sha,dataset:_digest(dataset),
        **{path:sha for path,sha in refs.values()}}
    sources = {p:_digest(p) for p in source_files()}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pinned,**sources}.items()):
            raise ValueError('random source/config/dataset changed during run')
    verify()
    environment = _environment(root)
    started = datetime.now(timezone.utc).isoformat()
    output.mkdir(parents=True)
    stages = {}
    for stage in selected:
        directory = output/stage
        directory.mkdir()
        stages[stage] = _stage(dataset,stage,configs,recipe['seeds'],directory,verify,selected_models,
                               extended_k=extended_k, weighted_feedback=weighted_feedback)
    # A single-stage run must not open the other stage's labels/features or
    # assignments (which contain all heldout pairs), even just to hash them.
    verified_outputs = {name:sha for name,sha in dataset_body['outputs'].items()
        if selected==tuple(STAGES) or name in {'users.json','catalog.json'}
        or any(name==stage+'-labels.json' or name.startswith(stage+'/') for stage in selected)}
    for name,sha in verified_outputs.items():
        path=dataset.parent/name
        if not path.resolve().is_relative_to(dataset.parent.resolve()) or _digest(path)!=sha:
            raise ValueError('prepared random benchmark checksum mismatch')
    verify()
    lines = ['# Random AC-pair benchmark', '',
        'Nhãn: AC cá nhân Contest + Practice bị giữ lại; không phải first-AC Practice. '
        'Không mở Test temporal. Validation dùng Train; random Test dùng refit Train + Validation khi được chạy. '
        'Các tham số cố định theo recipe; không tuning trong lượt chạy.', '',
        'Stage đã chạy: '+', '.join(selected)+'. '+('Random Test chưa được đánh giá.' if 'test' not in selected else 'Random Test đã được đánh giá.'), '',
        'Macro ranking chỉ trên user có nhãn; Precision dùng hits/10. '
        f'Mean ± sample SD cho mô hình ngẫu nhiên qua {len(recipe["seeds"])} seed; một seed có SD N/A. '
        'Band ratio và Gap dùng reference profile của stage, trên mọi user có đủ evidence.', '']
    if data.get('post_test_development'):
        lines += ['Thí nghiệm bổ sung được chuẩn bị sau khi đã xem random Test của các mô hình cũ. '
            'Không coi Test này là đánh giá xác nhận độc lập cho quá trình phát triển mới.', '']
    if top50:
        lines += [f'[So sánh Top 10, Top 20 và Top 50]({selected[0]}/top-k-report.md)', '']
    elif top20:
        lines += ['[So sánh Top 10 và Top 20](validation/top20-report.md)', '']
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
        run_id=output_id,started_at=started,finished_at=datetime.now(timezone.utc).isoformat(),
        executed_stages=list(selected),random_test_labels_loaded='test' in selected,
        original_temporal_test_labels_loaded=False,heldout_labels_used_by_trainers=False,
        parameters_fixed_before_random_test=not data.get('post_test_development',False),
        post_test_development=data.get('post_test_development',False),seeds=recipe['seeds'],split_seed=dataset_body['split_seed'],
        dataset=dict(path=str(dataset),sha256=pinned[dataset]),environment=environment,
        configs={str(p):sha for p,sha in pinned.items() if p!=dataset},
        source_checksums={str(p.relative_to(_source_root()/'src/pers')):sha for p,sha in sources.items()},
        verified_dataset_outputs=verified_outputs,
        stages=stages,outputs={p.relative_to(output).as_posix():_digest(p) for p in output.rglob('*') if p.is_file()})
    if top20:
        manifest['exploratory_ks'] = [10, 20, 50] if top50 else [10, 20]
    write_json(output/'manifest.json',manifest)
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','run'])
    parser.add_argument('--config',required=True,type=Path)
    parser.add_argument('--stage',choices=['validation','test','both'],
        help='Run only this stage; default follows recipe stages, or both for legacy recipes')
    args=parser.parse_args()
    if args.action=='prepare' and args.stage is not None:
        parser.error('--stage applies to run, not preparation')
    selected = None if args.stage is None else list(STAGES) if args.stage=='both' else [args.stage]
    path=prepare_config(args.config) if args.action=='prepare' else run_config(args.config,stages=selected)
    print('Complete: '+str(path),flush=True)


if __name__=='__main__':
    main()
