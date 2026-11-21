"""Declared Validation fusion grid, then common-transform ablation grid.

Reuse learned BPR factors; never retrain or open Test. All trial rankings precede
label loading. Frontier output is descriptive, not an automatic G3 selection.
"""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re

import numpy as np
from threadpoolctl import threadpool_limits
import yaml

from pers.bpr_selection import _reuse_bundle
from pers.core.contracts import RankedItem, RankedList, require_text
from pers.core.execution import execute_validation
from pers.core.paths import config_root, rebase_recorded, record_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.experiments import _artifacts, _environment, _jsonable, _reference, _report_summary
from pers.models.bpr import _interaction_matrix
from pers.models.hybrid import (TRANSFORMS, TAUS, cf_components, content_components, fuse,
    normalize_cf, pareto_frontier, source_name, top_indices, weight_grid)
from pers.models.popularity import train_popularity
from pers.profiles import _load_estimator, build_profiles
from pers.recommendation.candidates import _read_view, build_candidate_sets


def _write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(_jsonable(value), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def _spec(variant, weights, transform, tau):
    suffix = '-'.join(f'{key}{round(weight*10):02d}' for key, weight in zip('abg', weights))
    return dict(config_id=f'{variant}-{transform}-t{tau}-{suffix}', variant=variant,
                weights=weights, transform=transform, tau=tau)


def grid_specs(stage, transform=None):
    specs = [_spec('popularity', (0,0,0), 'none', 100), _spec('cf', (1,0,0), 'raw', 100)]
    if stage == 'hybrid':
        specs += [_spec('content', w, 'none', tau) for tau in TAUS for w in weight_grid('content')]
        specs += [_spec('hybrid', w, t, tau) for t in TRANSFORMS for tau in TAUS for w in weight_grid('hybrid')]
    elif stage == 'ablations' and transform in TRANSFORMS:
        specs += [_spec('cf_topics', w, transform, 100) for w in weight_grid('cf_topics')]
        specs += [_spec('cf_difficulty', w, transform, tau) for tau in TAUS for w in weight_grid('cf_difficulty')]
    else:
        raise ValueError('invalid grid stage/common transform')
    return specs


class _Session:
    def __init__(self, config_path):
        self.path = Path(config_path).resolve()
        self.data = yaml.safe_load(self.path.read_text(encoding='utf-8'))
        data = self.data
        names = ('run_config', 'profiles_config', 'cf_manifest', 'band_manifest')
        _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'review_reference', *names), 'fusion selection config')
        if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
            raise ValueError('invalid fusion run/version')
        require_text(data['review_reference'], 'profile/band review_reference')
        self.root = config_root(self.path)
        require_text(data['output_root'], 'output_root')
        self.base = _path(self.root, data['output_root'])
        if not self.base.resolve().is_relative_to(self.root):
            raise ValueError('fusion output must remain inside workspace')
        self.refs = {name: _reference(self.root, data[name], name) for name in names}
        self.pinned = {self.path: _digest(self.path), **{p: h for p,h in self.refs.values()}}
        source_root = Path(__file__).resolve().parents[2]
        names = ('hybrid_selection.py', 'models/hybrid.py', 'models/bpr.py', 'models/content.py',
            'models/popularity.py', 'models/base.py', 'bpr_selection.py', 'experiments.py', 'profiles.py',
            'evaluation/metrics.py', 'evaluation/run_inputs.py', 'core/contracts.py', 'core/execution.py',
            'core/paths.py', 'data/run_inputs.py', 'data/freeze.py', 'data/datasets.py',
            'data/temporal.py', 'recommendation/candidates.py', 'recommendation/service.py')
        self.sources = {f'src/pers/{n}': _digest(source_root/'src/pers'/n) for n in names}
        self.pinned.update({source_root/n: h for n,h in self.sources.items()})
        self.environment = _environment(source_root)
        self.cf_path = self.refs['cf_manifest'][0]
        self.cf = json.loads(self.cf_path.read_text(encoding='utf-8'))
        self.band_path = self.refs['band_manifest'][0]
        self.band = json.loads(self.band_path.read_text(encoding='utf-8'))
        for m in (self.cf, self.band):
            if m['status'] != 'complete' or m['stage'] != 'validation' or m['test_labels_loaded']:
                raise ValueError('completed Validation sources required')
        if self.cf.get('future_labels_used_by_trainers') or self.band['analysis_stage'] != 'band' or self.cf['context_id'] != self.band['context_id']:
            raise ValueError('source context/stage/leakage mismatch')
        seeds = self.cf['seeds']
        if (not isinstance(seeds, list) or len(seeds) < 3 or any(type(s) is not int or s < 0 for s in seeds)
                or len(set(seeds)) != len(seeds)):
            raise ValueError('at least three distinct integer seeds required')
        if self.cf['source_sha256']['src/pers/models/bpr.py'] != self.sources['src/pers/models/bpr.py']:
            raise ValueError('reused BPR code differs; review factors before reuse')
        if self.cf['environment']['dependencies'] != self.environment['dependencies']:
            raise ValueError('reused factor dependencies differ')
        self.selection = self.read_child(self.cf_path, self.cf, 'selection.json')
        band_summary = self.read_child(self.band_path, self.band, 'summary.json')
        profile = self.refs['profiles_config'][0]
        if (_load_estimator(profile) != band_summary['estimator']
                or list(_load_band(profile)) != band_summary['band_proposal']['band']):
            raise ValueError('profile/band differs from reviewed analysis')
        self.verify()

    def verify(self):
        if any(_digest(p) != h for p,h in self.pinned.items()):
            raise ValueError('fusion pinned input/source checksum changed')

    def read_child(self, parent, publication, name):
        path = (parent.parent/name).resolve()
        if not path.is_relative_to(parent.parent.resolve()) or _digest(path) != publication['outputs'][name]:
            raise ValueError('source publication child checksum/path mismatch')
        self.pinned[path] = publication['outputs'][name]
        return json.loads(path.read_text(encoding='utf-8'))

    def start(self, stage):
        self.target = _path(self.root, self.base / (self.data['run_id']+'-'+stage))
        if self.target.exists():
            raise ValueError('fusion run already exists; use a new run ID')
        self.started = datetime.now(timezone.utc)
        self.target.mkdir(parents=True)


def _summary_stats(records):
    out = {}
    for name,key in (('ndcg','macro_ndcg'),('recall','macro_recall'),('hit_rate','macro_hit_rate'),
                     ('mrr','macro_mrr'),('band_ratio','macro_band_ratio'),('gap','gap_mean')):
        values = [r['report'][key] for r in records if r['report'].get(key) is not None]
        out['mean_'+name] = float(np.mean(values)) if values else None
        out['std_'+name] = float(np.std(values,ddof=1)) if len(values)>1 else None
    return out


def classify_mask(mask, expected):
    return dict(fallback=bool(mask & 8) or (mask & 7) != expected,
                cold_item=bool(mask & 16), nonprimary_source=mask != expected)


def _mask_weights(mask, weights):
    active = [bool(mask & bit) for bit in (1,2,4)]
    declared = (0.,0.5,0.5) if mask & 8 else weights
    applied = [v if flag else 0. for v, flag in zip(declared,active)]
    total = sum(applied)
    return [v/total for v in applied] if total else [0.,0.,0.]


def _execute(session, stage, transform=None, transform_review=None):
    session.start(stage)
    specs = grid_specs(stage, transform)
    seeds = session.cf['seeds']
    trials = [{**s, 'seed': seed} for s in specs for seed in (seeds if s['variant'] not in ('content','popularity') else [None])]
    _write(session.target/'trials.json', trials)
    session.pinned[session.target/'trials.json'] = _digest(session.target/'trials.json')
    _write(session.target/'run-plan.json', dict(status='planned', stage=stage, config=session.data,
        trials=len(trials), specs=len(specs), started_at=session.started.isoformat(),
        common_transform=transform, transform_review_reference=transform_review, environment=session.environment,
        source_sha256=session.sources, normalizer_fit=False, new_bpr_trains=0,
        fallback_policy='renormalise_available_v0; CF vertex Content .5/.5 tau100 with reviewed profile/band',
        note='Only manifest.json proves completion. No overwrite/resume; keep partial output.'))
    state = {}

    def prepare(features):
        if features.context_id != session.cf['context_id']:
            raise ValueError('fusion feature context differs from factors/band')
        profile_path = session.refs['profiles_config'][0]
        profiles = build_profiles(features.as_of, features.user_ids, profile_path)
        candidates = list(build_candidate_sets(features.as_of, features.user_ids))
        problems = _read_view(features.as_of, include_events=False)['problems']
        catalog = {r['problem_id']: (r['rating'],tuple(dict.fromkeys(r.get('tags') or ()))) for r in problems}
        catalog_ids = sorted(catalog)
        catalog_index = {p:i for i,p in enumerate(catalog_ids)}
        matrix, user_index, item_index = _interaction_matrix(features.as_of)
        selected = session.selection
        factors = {}
        refs = selected['factor_references']
        if len(refs) != len(seeds) or {r['seed'] for r in refs} != set(seeds):
            raise ValueError('selected factor seeds differ')
        for ref in refs:
            path = _path(session.root, ref['path'])
            if _digest(path) != ref['sha256']:
                raise ValueError('selected factor checksum mismatch')
            rel = path.relative_to(session.cf_path.parent).as_posix()
            if session.cf['outputs'].get(rel) != ref['sha256']:
                raise ValueError('factor is not a published selected factor')
            session.pinned[path] = ref['sha256']
            record = dict(bpr=selected['parameters'], matrix_shape=matrix.shape, matrix_nnz=matrix.nnz)
            factors[ref['seed']] = _reuse_bundle(path,features.as_of,user_index,item_index,record,None).scorer
        popularity = train_popularity(features.as_of).scorer
        low, high = _load_band(profile_path)
        shape = (len(trials), len(features.user_ids), K)
        indices = np.full(shape,-1,dtype=np.int32)
        scores = np.full(shape,np.nan,dtype=np.float64)
        masks = np.zeros(shape,dtype=np.uint8)
        counts = np.zeros((len(trials),len(features.user_ids),32),dtype=np.uint32)
        print(f'{stage}: {len(specs)} configs / {len(trials)} trials; {len(features.user_ids)} users; reusing factors, no labels loaded.',flush=True)
        with threadpool_limits(limits=1):
            for ui, candidate in enumerate(candidates):
                ids = list(candidate.problem_ids)
                if ids != sorted(set(ids)):
                    raise ValueError('candidate panel IDs must be unique and sorted')
                uid = candidate.user_id
                topic, d100 = content_components(profiles[uid],ids,catalog,low,high,100)
                _, d200 = content_components(profiles[uid],ids,catalog,low,high,200)
                difficulty = {100:d100,200:d200}
                fallback = np.column_stack((topic,d100))
                cf = {}
                for seed, scorer in factors.items():
                    raw,warm,cold = cf_components(scorer,uid,ids)
                    cf[seed] = dict(raw=raw,cold=cold,**{t:normalize_cf(raw,warm,t) for t in TRANSFORMS})
                pop = popularity.score(uid,ids)
                for ti, trial in enumerate(trials):
                    variant,seed = trial['variant'],trial['seed']
                    if variant=='popularity':
                        values = np.array([pop[p][0] for p in ids],dtype=float)
                        actual = np.zeros(len(ids),dtype=np.uint8)
                    else:
                        c = cf[seed] if seed is not None else None
                        values,actual = fuse(np.column_stack((
                            c[trial['transform']] if c is not None else np.full(len(ids),np.nan),
                            topic,difficulty[trial['tau']])), trial['weights'],fallback,
                            c['cold'] if c is not None else None)
                    top = top_indices(values)
                    indices[ti,ui,:len(top)] = [catalog_index[ids[i]] for i in top]
                    scores[ti,ui,:len(top)] = values[top]
                    masks[ti,ui,:len(top)] = actual[top]
                    counts[ti,ui] = np.bincount(actual,minlength=32)
                if ui==0 or (ui+1)%25==0 or ui+1==len(candidates):
                    print(f'{stage}: {ui+1}/{len(candidates)} users scored for every trial; labels not loaded.',flush=True)
        _write(session.target/'cohort.json',dict(users=features.user_ids,catalog=catalog_ids,
            candidates=[dict(user_id=c.user_id,candidate_set_id=c.candidate_set_id,count=len(c.problem_ids)) for c in candidates]))
        np.savez_compressed(session.target/'rankings.npz',indices=indices,scores=scores,masks=masks,component_counts=counts)
        session.pinned[session.target/'rankings.npz'] = _digest(session.target/'rankings.npz')
        session.verify()
        _write(session.target/'prepared.json',dict(context_id=features.context_id,rankings_saved=True,
            trials=len(trials),users=len(candidates),labels_loaded=False,normalizer_fit=False))
        state.update(features=features,profiles=profiles,candidates=candidates,catalog=catalog,catalog_ids=catalog_ids,
            indices=indices,scores=scores,masks=masks,counts=counts,
            factor_provenance=dict(selected_config_id=selected['config_id'],parameters=selected['parameters'],
                matrix_shape=matrix.shape,matrix_nnz=matrix.nnz,
                **_artifacts(dict(user_index=user_index,item_index=item_index))))
        return [dict(trial_index=i,config_id=t['config_id'],seed=t['seed']) for i,t in enumerate(trials)]

    def evaluator(records, labels):
        session.verify()
        features,profiles,candidates,catalog,catalog_ids = (state[k] for k in ('features','profiles','candidates','catalog','catalog_ids'))
        if labels.context_id != features.context_id or len(records)!=len(trials):
            raise ValueError('fusion labels/trials context mismatch')
        by_config = {s['config_id']:[] for s in specs}
        with gzip.open(session.target/'per_user.json.gz','xt',encoding='utf-8') as stream:
            stream.write('{')
            for ti, trial in enumerate(trials):
                ranked,details = [],[]
                for ui,c in enumerate(candidates):
                    items = []
                    for j, index in enumerate(state['indices'][ti,ui]):
                        if index < 0:
                            continue
                        pid = catalog_ids[int(index)]
                        value = state['scores'][ti,ui,j]
                        mask = int(state['masks'][ti,ui,j])
                        items.append(RankedItem(pid,None if np.isnan(value) else float(value),
                            source_name(trial['variant'],mask,trial['weights']),*catalog[pid]))
                    ranked.append(RankedList(c.user_id,c.candidate_set_id,tuple(items)))
                    details.append(dict(user_id=c.user_id,candidates=len(c.problem_ids),
                        candidate_component_mask_counts={str(mask):int(n) for mask,n in enumerate(state['counts'][ti,ui]) if n},
                        top_masks=[int(v) for v in state['masks'][ti,ui,:len(items)]]))
                report = evaluate(ranked,labels.labels,profiles,session.refs['profiles_config'][0])
                by_user = {r.user_id:r for r in report.users}
                for row in details:
                    user = by_user[row['user_id']]
                    row.update({name:getattr(user,name) for name in user.__dataclass_fields__})
                key = f"{trial['config_id']}/seed-{trial['seed']}"
                if ti:
                    stream.write(',')
                stream.write(json.dumps(key)+':')
                json.dump(_jsonable(details),stream,ensure_ascii=False,separators=(',',':'),allow_nan=False)
                totals = state['counts'][ti].sum(axis=0)
                expected = sum(bit for bit,w in zip((1,2,4),trial['weights']) if w>0)
                top_masks = state['masks'][ti][state['indices'][ti]>=0]
                fallback_users = sum(any(classify_mask(mask,expected)['fallback'] for mask in d['top_masks']) for d in details)
                audit = dict(candidate_pairs=int(totals.sum()),
                    component_mask_counts={str(i):int(v) for i,v in enumerate(totals) if v},
                    top_mask_counts={str(i):int(np.count_nonzero(top_masks==i)) for i in np.unique(top_masks)},
                    users_top_with_fallback=fallback_users,
                    users_top_with_cold_item=sum(any(mask & 16 for mask in d['top_masks']) for d in details),
                    users_top_nonprimary_source=sum(any(mask!=expected for mask in d['top_masks']) for d in details),
                    users_candidates_with_fallback=sum(any(classify_mask(int(mask),expected)['fallback']
                        for mask,n in d['candidate_component_mask_counts'].items() if n) for d in details),
                    effective_weights_by_mask={str(i):_mask_weights(i,trial['weights']) for i,v in enumerate(totals) if v})
                by_config[trial['config_id']].append(dict(seed=trial['seed'],report=_report_summary(report),audit=audit))
                if (ti+1)%25==0 or ti+1==len(trials):
                    print(f'{stage}: evaluated {ti+1}/{len(trials)} trials; Validation only.',flush=True)
            stream.write('}\n')
        table = [{**spec,**_summary_stats(by_config[spec['config_id']]),'seeds':by_config[spec['config_id']]} for spec in specs]
        _write(session.target/'scoreboard.json',table)
        frontier = pareto_frontier([r for r in table if r['variant']=='hybrid'])
        _write(session.target/'tradeoff.json',dict(status='review_required',selected_config=None,
            full_hybrid_frontier=frontier,selection_rule='No automatic winner or composite; review ranking/challenge before G3.',
            common_transform=transform,transform_review_reference=transform_review))
        lines = ['# Validation Hybrid/ablation', '', f'Stage: {stage}. {len(specs)} cấu hình / {len(trials)} lượt.',
            'Giữ estimator/band chung; reuse factors. Chưa khóa G3 hoặc mở Test.', '',
            '| Cấu hình | NDCG trung bình | Recall trung bình | Hit Rate@10 trung bình | MRR@10 trung bình | Band Ratio trung bình | Gap trung bình |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
        for row in table:
            lines.append('| '+ ' | '.join('N/A' if row[k] is None else str(row[k]) for k in
                ('config_id','mean_ndcg','mean_recall','mean_hit_rate','mean_mrr','mean_band_ratio','mean_gap'))+' |')
        lines += ['', 'Mọi điểm đã thử đều được giữ. Frontier NDCG–Band Ratio chỉ mô tả; cần xem Gap/coverage/fallback, '
                  'không tối đa hóa riêng Band Ratio hoặc chọn bằng Test.',
                  'CF-only vertex giữ Content fallback .5/.5/tau100; các mixtures khác renormalize thành phần bật khả dụng. '
                  'Masks: CF=1, Topics=2, Difficulty=4, CF-user fallback=8, cold-item CF=16. '
                  'Popularity không dùng ba components; mask0 của Popularity chỉ là mã riêng cho baseline.',
                  'Chưa có bootstrap/Holm, warm-only final comparison hoặc G3 analysis plan. '
                  'Xem scoreboard.json, per_user.json.gz và rankings.npz để audit.']
        (session.target/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        return table

    execute_validation(session.refs['run_config'][0],prepare,evaluator)
    session.verify()
    features = state['features']
    outputs = {p.name:_digest(p) for p in sorted(session.target.iterdir()) if p.is_file()}
    _write(session.target/'manifest.json',dict(schema_version='0.1',artifact_kind='validation_fusion_grid',status='complete',
        analysis_stage=stage,stage='validation',context_id=features.context_id,freeze_id=features.freeze_id,
        protocol_version=features.protocol_version,policy_versions=features.policy_versions,
        factor_provenance=state['factor_provenance'],
        snapshot_id=features.as_of.snapshot_id,view_id=features.as_of.view_id,cutoff=features.as_of.cutoff,
        users=len(features.user_ids),configs=len(specs),trials=len(trials),seeds=seeds,new_bpr_trains=0,
        normalizer_fit=False,test_labels_loaded=False,future_labels_used_by_trainers=False,g3_locked=False,
        started_at=session.started.isoformat(),finished_at=datetime.now(timezone.utc).isoformat(),
        common_transform=transform,transform_review_reference=transform_review,environment=session.environment,
        reference_sha256={name:h for name,(p,h) in session.refs.items()},
        source_sha256=session.sources,inputs={record_path(p,session.root):h for p,h in session.pinned.items()},outputs=outputs))
    return session.target/'manifest.json'


def run_hybrid_grid(config_path):
    return _execute(_Session(config_path),'hybrid')


def run_ablation_grid(config_path, hybrid_manifest, transform, review_reference):
    require_text(review_reference,'transform review_reference')
    if transform not in TRANSFORMS:
        raise ValueError('invalid common transform')
    session = _Session(config_path)
    parent = Path(hybrid_manifest).resolve()
    m = json.loads(parent.read_text(encoding='utf-8'))
    if (m['status']!='complete' or m['analysis_stage']!='hybrid' or m['stage']!='validation'
            or m['test_labels_loaded'] or m['context_id']!=session.cf['context_id'] or m['source_sha256']!=session.sources):
        raise ValueError('reviewed full Hybrid grid context/code differs')
    if m.get('reference_sha256') != {name:h for name,(p,h) in session.refs.items()}:
        raise ValueError('full Hybrid grid input references differ from this ablation')
    for name,h in m['inputs'].items():
        path=rebase_recorded(name,'.',session.root)
        if _digest(path)!=h:
            raise ValueError('full Hybrid grid original input changed')
        session.pinned[path]=h
    session.pinned[parent] = _digest(parent)
    session.read_child(parent,m,'tradeoff.json')
    table=session.read_child(parent,m,'scoreboard.json')
    if not any(r['variant']=='hybrid' and r['transform']==transform for r in table):
        raise ValueError('selected transform was not evaluated in full Hybrid')
    return _execute(session,'ablations',transform,review_reference)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    sub = parser.add_subparsers(dest='stage',required=True)
    sub.add_parser('hybrid')
    ablation = sub.add_parser('ablations')
    ablation.add_argument('--hybrid-manifest',required=True,type=Path)
    ablation.add_argument('--transform',required=True,choices=TRANSFORMS)
    ablation.add_argument('--review-reference',required=True)
    args = parser.parse_args(argv)
    result = run_hybrid_grid(args.config) if args.stage=='hybrid' else run_ablation_grid(
        args.config,args.hybrid_manifest,args.transform,args.review_reference)
    print(f'Complete: {result}. G3 remains open.',flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
