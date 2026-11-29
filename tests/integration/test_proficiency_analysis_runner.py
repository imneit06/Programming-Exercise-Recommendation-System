"""Guarded P09 analysis runner on a synthetic frozen dataset only."""
import json
from pathlib import Path

import pytest
import yaml


def config_file(tmp_path, run_path, *, pending=False):
    from pers.core.provenance import _digest
    profile = tmp_path / 'reference.yaml'
    profile.write_text(yaml.safe_dump(dict(schema_version='0.1',
        estimator=dict(estimator_version='fixture', quantile=0.8, window='all', min_evidence=5,
                       quantile_method='linear', skill_smoothing_strength=5, tag_min_evidence=2.0),
        challenge_band=dict(delta_low=0, delta_high=200))), encoding='utf-8')
    path = tmp_path / 'configs' / 'analysis.yaml'
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', run_id='fixture-analysis',
        output_root='out/analysis', run_config=dict(path=str(run_path), sha256=_digest(run_path)),
        reference_profiles=dict(path=str(profile), sha256=_digest(profile)),
        ranking_manifest=None,
        decision_policy=dict(status='pending_review' if pending else 'approved',
                             review_reference='synthetic fixture only',
                             spearman_epsilon=None if pending else 0.01,
                             band_peak_fraction=None if pending else 0.5))), encoding='utf-8')
    return path


def test_pending_decisions_stop_before_data_loading(tmp_path, monkeypatch):
    import pers.experiments.analysis.proficiency_band as module
    fake = tmp_path / 'run.yaml'
    fake.write_text('fixture', encoding='utf-8')
    path = config_file(tmp_path, fake, pending=True)
    monkeypatch.setattr(module, 'load_validation_features', lambda *a: pytest.fail('dataset loaded'))
    with pytest.raises(ValueError, match='review'):
        module.run_profiles(path)


def test_profiles_stage_never_loads_labels_and_publishes_all_sixteen(multi_validation_run, tmp_path, monkeypatch):
    import pers.experiments.analysis.proficiency_band as module
    import pers.evaluation.run_inputs as labels
    path = config_file(tmp_path, multi_validation_run[0])
    monkeypatch.setattr(labels, 'load_validation_labels', lambda *a, **kw: pytest.fail('future labels loaded'))
    # Small fixture users lack five rated ACs. All unknown is an honest result,
    # never grounds for silently lowering min_evidence or inventing a winner.
    manifest_path = module.run_profiles(path)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    assert manifest['status'] == 'complete'
    assert manifest['validation_labels_loaded'] is False
    assert manifest['test_labels_loaded'] is False
    assert manifest['configs'] == 16
    summary = json.loads((manifest_path.parent / 'summary.json').read_text(encoding='utf-8'))
    assert summary['selection']['status'] == 'insufficient_evidence'
    assert len(summary['estimators']) == 16
    assert all(r['global_users'] == 0 for r in summary['estimators'])
    before = manifest_path.read_bytes()
    with pytest.raises(ValueError, match='exists'):
        module.run_profiles(path)
    assert manifest_path.read_bytes() == before


def test_band_rejects_insufficient_estimator_evidence_before_labels(multi_validation_run, tmp_path, monkeypatch):
    import pers.experiments.analysis.proficiency_band as module
    path = config_file(tmp_path, multi_validation_run[0])
    profiles = module.run_profiles(path)
    monkeypatch.setattr(module, 'execute_validation', lambda *a, **kw: pytest.fail('future labels loaded'))
    with pytest.raises(ValueError, match='shortlist'):
        module.run_band(path, profiles, 'q08-all-n5', 'synthetic manual review')
    # A changed report cannot become a way around the evidence/selection guard.
    summary_path = profiles.parent / 'summary.json'
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    summary['selection']['shortlist'] = ['q08-all-n5']
    summary_path.write_text(json.dumps(summary), encoding='utf-8')
    with pytest.raises(ValueError, match='checksum'):
        module.run_band(path, profiles, 'q08-all-n5', 'synthetic manual review')


def test_band_known_profiles_macro_curve_and_fixed_cf_metrics(make_as_of, tmp_path, monkeypatch):
    from types import SimpleNamespace
    import gzip
    import pers.experiments.analysis.proficiency_band as module
    from pers.core.contracts import LabelSet
    from pers.core.provenance import _digest
    from pers.recommendation.candidates import build_candidate_sets
    users = ['a', 'b', 'c']
    problems = [dict(problem_id=f'1/P{i:02d}', rating=800 + 100*i, tags=['dp']) for i in range(14)]
    events = [(u, f'1/P{i:02d}', 'OK', '2024-12-01', True) for start, u in enumerate(users) for i in range(start, start+10)]
    view = make_as_of(events, problems)
    features = SimpleNamespace(as_of=view, user_ids=users, context_id='f'*64, freeze_id='fixture', policy_versions=view.policy_versions)
    fake = tmp_path / 'run.yaml'
    fake.write_text('synthetic run reference', encoding='utf-8')
    config = config_file(tmp_path, fake)
    monkeypatch.setattr(module, 'load_validation_features', lambda *a: features)
    monkeypatch.setattr(module, 'load_rating_reference', lambda *a: ({'a': 1200, 'b': 1400, 'c': 1600}, {}, {}))
    candidates = {c.user_id: c for c in build_candidate_sets(view, users)}
    source = tmp_path / 'cf-source'
    source.mkdir()
    (source / 'rankings').mkdir()
    selected = source / 'selection.json'
    selected.write_text(json.dumps(dict(config_id='fixture-cf')), encoding='utf-8')
    outputs = {'selection.json': _digest(selected)}
    catalog = {p['problem_id']: p for p in problems}
    for seed in (0, 1, 2):
        rel = f'rankings/fixture-cf-seed-{seed}.json.gz'
        rows = [dict(ranked=dict(user_id=u, candidate_set_id=candidates[u].candidate_set_id,
            items=[dict(problem_id=p, score=0.0, score_source='bpr', rating=catalog[p]['rating'], tags=['dp'])
                   for p in candidates[u].problem_ids]), fallback_flags=[]) for u in users]
        with gzip.open(source / rel, 'wt', encoding='utf-8') as stream:
            json.dump(rows, stream)
        outputs[rel] = _digest(source / rel)
    cf_manifest = source / 'manifest.json'
    cf_manifest.write_text(json.dumps(dict(status='complete', stage='validation', test_labels_loaded=False,
        future_labels_used_by_trainers=False, context_id=features.context_id, view_id=view.view_id,
        seeds=[0, 1, 2], outputs=outputs)), encoding='utf-8')
    data = yaml.safe_load(config.read_text(encoding='utf-8'))
    data['ranking_manifest'] = dict(path=str(cf_manifest), sha256=_digest(cf_manifest))
    config.write_text(yaml.safe_dump(data), encoding='utf-8')
    parent = module.run_profiles(config)

    def guarded(path, prepare, evaluator):
        records = list(prepare(features))
        assert (tmp_path / 'out/analysis/fixture-analysis-band/prepared.json').exists()
        labels = [LabelSet('label-'+u, candidates[u].candidate_set_id, u, view.cutoff,
            '2025-02-01T00:00:00Z', (f'1/P{10+i:02d}',), (), {}) for i, u in enumerate(users)]
        return evaluator(records, SimpleNamespace(context_id=features.context_id, labels=labels))

    monkeypatch.setattr(module, 'execute_validation', guarded)
    result = module.run_band(config, parent, 'q08-all-n5', 'synthetic estimator review')
    summary = json.loads((result.parent / 'summary.json').read_text(encoding='utf-8'))
    # Gap uses smoothed tag skill, not global quantile: a's global=1520,
    # dp=(12500+5*1520)/15=1340, so label rating 1800 has gap 460.
    assert summary['band_proposal']['band'] == [400, 500]
    peak = next(r for r in summary['curve'] if r['gap_low'] == 400)
    assert peak['users'] == 3 and peak['user_macro_rate'] == 1
    assert len(summary['ranking_analysis']) == 9
    assert summary['label_coverage']['positive_pairs'] == 3
    assert summary['label_coverage']['positive_pairs_with_gap'] == 3
    assert len({r['report']['macro_ndcg'] for r in summary['ranking_analysis']}) == 1
    manifest = json.loads(result.read_text(encoding='utf-8'))
    assert manifest['validation_labels_loaded'] and not manifest['test_labels_loaded']
    assert manifest['g3_locked'] is False
    with gzip.open(result.parent / 'per_user.json.gz', 'rt', encoding='utf-8') as stream:
        details = json.load(stream)
    assert len(details['ranking']) == 9
    assert all(len(rows) == 3 for rows in details['ranking'].values())
