"""Synthetic guarded reuse and ablation tests; no actual dataset commands."""
from dataclasses import replace
import gzip
import json
from pathlib import Path

import numpy as np
import pytest
import yaml


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


@pytest.fixture
def fusion_fixture(multi_validation_run, tmp_path, monkeypatch):
    from pers.core.provenance import _digest
    from pers.data.run_inputs import load_validation_features
    from pers.core.provenance import _environment
    from pers.models.bpr import train_bpr
    from pers.models.hybrid import weight_grid
    run_path, _ = multi_validation_run
    features = load_validation_features(run_path)
    config_root = tmp_path / 'configs'
    profiles = config_root / 'profiles.yaml'
    profiles.write_text(yaml.safe_dump(dict(schema_version='0.1',
        estimator=dict(estimator_version='fixture', quantile=0.9, window='all', min_evidence=1,
            quantile_method='linear', skill_smoothing_strength=5, tag_min_evidence=2.),
        challenge_band=dict(delta_low=0, delta_high=400))), encoding='utf-8')
    bpr_path = config_root / 'bpr.yaml'
    parameters = dict(factors=4, regularization=0.01, learning_rate=0.05, iterations=20, num_threads=1)
    bpr_path.write_text(yaml.safe_dump(dict(schema_version='0.1', bpr=parameters)), encoding='utf-8')
    source = tmp_path / 'cf-source'
    source.mkdir()
    outputs, references = {}, []
    for seed in (0, 1, 2):
        bundle = train_bpr(features.as_of, bpr_path, seed)
        scorer = bundle.scorer
        factor = source / f'seed-{seed}.npz'
        np.savez_compressed(factor, user_factors=scorer.user_factors, item_factors=scorer.item_factors,
            users=np.array(list(scorer.user_index)), items=np.array(list(scorer.item_index)))
        outputs[factor.name] = _digest(factor)
        references.append(dict(seed=seed, path=str(factor), sha256=_digest(factor)))
    selected = write(source / 'selection.json', dict(config_id='fixture', parameters=parameters, factor_references=references))
    outputs['selection.json'] = _digest(selected)
    environment = _environment(Path(__file__).resolve().parents[2])
    cf = write(source / 'manifest.json', dict(status='complete', stage='validation', context_id=features.context_id,
        test_labels_loaded=False, future_labels_used_by_trainers=False, seeds=[0,1,2], outputs=outputs,
        source_sha256={'src/pers/models/bpr.py': _digest(Path('src/pers/models/bpr.py'))}, environment=environment))
    band = tmp_path / 'band'
    summary = write(band / 'summary.json', dict(estimator=yaml.safe_load(profiles.read_text())['estimator'],
        band_proposal=dict(band=[0,400])))
    band_manifest = write(band / 'manifest.json', dict(status='complete', stage='validation', analysis_stage='band',
        context_id=features.context_id, test_labels_loaded=False, outputs={'summary.json':_digest(summary)}))
    config = config_root / 'hybrid.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1', run_id='fixture-fusion', output_root='out/fusion',
        review_reference='synthetic fixture only', **{name:dict(path=str(p),sha256=_digest(p)) for name,p in (
            ('run_config',run_path), ('profiles_config',profiles), ('cf_manifest',cf), ('band_manifest',band_manifest))})), encoding='utf-8')
    return config, features, parameters


def test_grid_uses_factors_and_writes_all_rankings_before_labels(fusion_fixture, tmp_path, monkeypatch):
    import pers.experiments.selection.hybrid as module
    import pers.evaluation.run_inputs as labels_module
    from pers.models.hybrid import weight_grid
    config, features, _ = fusion_fixture
    # Fixture search budget only. Unit checks enforce the declared real grid.
    monkeypatch.setattr(module, 'weight_grid', lambda v: [(0.5,0.2,0.3),(1.,0.,0.)] if v=='hybrid' else [(0.,0.5,0.5)])
    load = labels_module.load_validation_labels

    def check_before_labels(*args, **kwargs):
        directory = tmp_path / 'out/fusion/fixture-fusion-hybrid'
        assert (directory/'rankings.npz').exists()
        assert (directory/'prepared.json').exists()
        return load(*args, **kwargs)

    monkeypatch.setattr(labels_module, 'load_validation_labels', check_before_labels)
    result = module.run_hybrid_grid(config)
    m = json.loads(result.read_text(encoding='utf-8'))
    assert m['status']=='complete' and m['new_bpr_trains']==0 and m['test_labels_loaded'] is False
    assert m['protocol_version']==features.protocol_version
    assert m['policy_versions']==dict(features.policy_versions)
    assert m['factor_provenance']['matrix_shape'][0]==3  # Dave has attempts but no Train AC.
    assert m['factor_provenance']['user_index']['count']==3
    table = json.loads((result.parent/'scoreboard.json').read_text(encoding='utf-8'))
    cf = next(r for r in table if r['variant']=='cf')
    assert len(cf['seeds'])==3
    # CF-only vertex normalization is monotonic and shares the exact cold-user fallback.
    for r in table:
        if r['variant']=='hybrid' and r['weights']==[1.,0.,0.]:
            assert r['mean_ndcg']==pytest.approx(cf['mean_ndcg'])
            assert r['mean_recall']==pytest.approx(cf['mean_recall'])
    before=result.read_bytes()
    with pytest.raises(ValueError, match='exists'):
        module.run_hybrid_grid(config)
    assert result.read_bytes()==before
    monkeypatch.setattr(module, 'weight_grid', lambda v: [(0.5,0.5,0.)] if v=='cf_topics' else [(0.5,0.,0.5)])
    second = module.run_ablation_grid(config, result, 'percentile', 'synthetic transform review')
    second_table = json.loads((second.parent/'scoreboard.json').read_text(encoding='utf-8'))
    assert {r['transform'] for r in second_table if r['variant'].startswith('cf_')}=={'percentile'}
    assert {r['variant'] for r in second_table}=={'popularity','cf','cf_topics','cf_difficulty'}
    # Same temporal context does not mean the same estimator/band. A transform
    # reviewed with one set cannot silently be paired with another set.
    from pers.core.provenance import _digest
    data=yaml.safe_load(config.read_text(encoding='utf-8'))
    profile_data=yaml.safe_load(Path(data['profiles_config']['path']).read_text(encoding='utf-8'))
    profile_data['challenge_band']['delta_high']=300
    alternate_profile=tmp_path/'alternate-profile.yaml'
    alternate_profile.write_text(yaml.safe_dump(profile_data),encoding='utf-8')
    alt=tmp_path/'alternate-band'
    alt_summary=write(alt/'summary.json',dict(estimator=profile_data['estimator'],band_proposal=dict(band=[0,300])))
    alt_manifest=write(alt/'manifest.json',dict(status='complete',stage='validation',analysis_stage='band',
        context_id=features.context_id,test_labels_loaded=False,outputs={'summary.json':_digest(alt_summary)}))
    data.update(run_id='alternate-fixture',profiles_config=dict(path=str(alternate_profile),sha256=_digest(alternate_profile)),
        band_manifest=dict(path=str(alt_manifest),sha256=_digest(alt_manifest)))
    alternate_config=config.parent/'alternate-hybrid.yaml'
    alternate_config.write_text(yaml.safe_dump(data),encoding='utf-8')
    monkeypatch.setattr(module,'execute_validation',lambda *a,**kw:pytest.fail('mismatched parent reached dataset'))
    with pytest.raises(ValueError,match='reference|input'):
        module.run_ablation_grid(alternate_config,result,'percentile','synthetic invalid pairing')


@pytest.mark.parametrize('scores', [np.zeros(20), np.full(20,np.nan), np.array([0.,-2.,np.nan,3.,3.]*4)])
def test_optimized_ranking_matches_shared_recommendation_service(make_as_of,scores):
    from types import SimpleNamespace
    from pers.core.contracts import RecommendationRequest
    from pers.models.base import ModelBundle
    from pers.models.hybrid import top_indices
    from pers.recommendation.service import recommend
    problems=[dict(problem_id=f'1/P{i:02d}',rating=1000,tags=['dp']) for i in range(20)]
    view=make_as_of([],problems)
    ids=sorted(p['problem_id'] for p in problems)
    table={p:(None if np.isnan(v) else float(v),'stub') for p,v in zip(ids,scores)}
    scorer=SimpleNamespace(score=lambda u,pp:{p:table[p] for p in pp})
    bundle=ModelBundle('stub','stub',view.cutoff,view.snapshot_id,view.view_id,'stub',scorer,{})
    result=recommend(RecommendationRequest('a',10,{},'stub'),bundle,view)
    assert [ids[i] for i in top_indices(scores)]==[item.problem_id for item in result.ranked.items]


def test_normalizer_never_fits_test_scores_or_accepts_mismatched_cutoff_inputs(make_as_of, tmp_path):
    from pers.core.contracts import UserProfile
    from pers.models.bpr import train_bpr
    from pers.models.hybrid import train_hybrid
    view=make_as_of([('a','1/A','OK','2024-12-01',True)], [dict(problem_id='1/A',rating=800,tags=['dp'])])
    bpr_path=tmp_path/'bpr.yaml'
    bpr_path.write_text(yaml.safe_dump(dict(schema_version='0.1', bpr=dict(factors=2,regularization=.01,learning_rate=.05,iterations=2,num_threads=1))))
    cf=train_bpr(view,bpr_path,0)
    config=tmp_path/'hybrid.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1',challenge_band=dict(delta_low=0,delta_high=400),
        hybrid=dict(variant='hybrid',transform='minmax',tau=100,weights=[.5,.2,.3]))))
    with pytest.raises(ValueError, match='cutoff'):
        train_hybrid(view,{},replace(cf,view_id='future-view'),config)
    profile=UserProfile('a',view.cutoff,1000.,{},{},{},frozenset(),'fixture',{},
        dict(view_id='future-view',snapshot_id=view.snapshot_id))
    with pytest.raises(ValueError,match='profile'):
        train_hybrid(view,{'a':profile},cf,config)
    profile=replace(profile,source=dict(view_id=view.view_id,snapshot_id=view.snapshot_id))
    assert train_hybrid(view,{'a':profile},cf,config).artifacts['normalizer_fit'] is False
