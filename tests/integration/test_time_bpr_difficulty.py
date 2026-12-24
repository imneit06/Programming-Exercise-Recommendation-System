"""Time-aware BPR fused with Difficulty, on the four-user synthetic frozen dataset (fixture only, not results)."""
import json

import pytest
import yaml

from pers.core.paths import resolve_path
from pers.core.provenance import _digest


def _ref(path):
    return dict(path=str(path), sha256=_digest(path))


@pytest.fixture
def study(multi_validation_run, tmp_path, project_root):
    from pers.experiments.analysis import time_bpr_difficulty as runner
    from pers.experiments.analysis import time_bpr_validation
    from pers.experiments.temporal.runner import run_validation

    run_config, _ = multi_validation_run
    base = project_root / 'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    data = yaml.safe_load(base.read_text())
    for key in ('profiles_config', 'content_config', 'bpr_config', 'hybrid_config'):
        data[key]['path'] = str(resolve_path(project_root, data[key]['path']))
    data.update(models=['popularity', 'content', 'bpr', 'hybrid'], run_config=str(run_config),
                output_root=str(tmp_path / 'published'), run_id='published-fixture', save_factors=True)
    path = tmp_path / 'experiments.yaml'
    path.write_text(yaml.safe_dump(data))
    published = run_validation(path)

    def earlier(stage, gate):
        path = tmp_path / f'{stage}.yaml'
        path.write_text(yaml.safe_dump(dict(
            schema_version='0.1', run_id=stage, output_root=str(tmp_path / 'earlier'), published=_ref(published),
            earlier_cohort=None, stage=stage, half_lives=[] if stage == 'control' else [180],
            gate=None if gate is None else str(gate), min_ratio=0.0, bootstrap_samples=20, seed=0)))
        return time_bpr_validation.run_study(path) / 'manifest.json'

    decay = earlier('treatment', earlier('control', None))
    reference = tmp_path / 'reference.json'
    reference.write_text('{"solved": {}}')

    def recipe(**changes):
        data = dict(schema_version='0.1', run_id='fusion', output_root=str(tmp_path / 'study'),
                    published=_ref(published), decay_run=_ref(decay), cf_difficulty_reference=_ref(reference),
                    earlier_cohort=None, min_ndcg_change=-0.02, bootstrap_samples=50, seed=0)
        data.update(changes)
        path = tmp_path / 'fusion.yaml'
        path.write_text(yaml.safe_dump(data))
        return path

    return dict(runner=runner, recipe=recipe, output=tmp_path / 'study/fusion')


def test_fusion_reuses_the_decay_factors_and_reports_the_declared_criteria(study, monkeypatch):
    runner = study['runner']
    checked = []
    monkeypatch.setattr(runner, '_check_reproduced', lambda means, published: checked.append(means))
    output = runner.run_study(study['recipe']())
    summary = json.loads((output / 'summary.json').read_text())
    assert summary['test_labels_loaded'] is False
    assert set(summary['groups']['all']['ndcg']) >= {'decay_180', 'decay_180_difficulty', 'cf_difficulty', 'bpr'}
    assert 'decay_180_difficulty_minus_decay_180' in summary['groups']['all']['differences']
    assert set(summary['criteria']) == {'group', 'ndcg_relative_change', 'ndcg_within_limit', 'band_difference',
                                        'band_higher', 'passed_on_this_dataset'}
    assert set(summary['extended']['decay_180_difficulty']) == {'10', '20', '50'}
    assert list(checked[0]['solved']) == ['cf_difficulty']
    assert json.loads((output / 'manifest.json').read_text())['test_labels_loaded'] is False
    assert 'Tiêu chí' in (output / 'report.md').read_text(encoding='utf-8')


def test_a_cf_difficulty_reference_that_is_not_reproduced_stops_the_run(study, tmp_path):
    values = {metric: {'mean': 0.5} for metric in study['runner'].EXTENDED_METRICS}
    reference = tmp_path / 'wrong.json'
    reference.write_text(json.dumps({'solved': {'cf_difficulty': {f'top{k}': values for k in (10, 20, 50)}}}))
    with pytest.raises(ValueError, match='reproduce'):
        study['runner'].run_study(study['recipe'](cf_difficulty_reference=_ref(reference)))
    assert not study['output'].exists()


def test_decay_top_10_differing_from_the_earlier_run_stops_before_labels(study, monkeypatch):
    import pers.evaluation.run_inputs as label_inputs

    runner = study['runner']
    real = runner._problem_lists
    monkeypatch.setattr(runner, '_problem_lists', lambda ranked: {user: [] for user in real(ranked)})
    monkeypatch.setattr(label_inputs, 'load_validation_labels', lambda *a, **k: pytest.fail('labels opened'))
    with pytest.raises(ValueError, match='decay run'):
        runner.run_study(study['recipe']())


@pytest.mark.parametrize('change, within', [(-0.019, True), (-0.021, False)])
def test_the_ndcg_limit_is_relative_to_time_aware_bpr(change, within):
    from pers.experiments.analysis.time_bpr_difficulty import _criteria

    group = dict(ndcg={'decay_180': 0.1},
                 differences={'decay_180_difficulty_minus_decay_180': dict(mean=0.1 * change, ci95=[-1, 1])})
    result = _criteria({'all': group}, set(), dict(mean=0.2, ci95=[0.1, 0.3]), -0.02)
    assert result['ndcg_within_limit'] is within
    assert result['band_higher'] is True
    assert result['passed_on_this_dataset'] is within
