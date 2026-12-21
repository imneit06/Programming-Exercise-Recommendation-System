import numpy as np
import json
import pytest
import yaml

from pers.models.weighted_feedback import feedback_pairs, _fit_pairwise
from pers.core.provenance import _digest
from pers.experiments.random_ac.preparation import prepare_views


def test_feedback_pairs_prioritise_all_activity_accepted(make_as_of):
    events = [
        ('u', '10/A', 'OK', '2024-10-01', True),
        ('u', '10/B', 'WRONG_ANSWER', '2024-10-01', True),
        ('u', '10/B', 'WRONG_ANSWER', '2024-10-02', True),
        ('u', '10/C', 'WRONG_ANSWER', '2024-10-01', True),
        ('u', '10/C', 'OK', '2024-10-02', False),
        ('u', '10/D', 'SKIPPED', '2024-10-01', True),
        ('u', '10/E', None, '2024-10-01', True),
        ('u', '10/F', 'WRONG_ANSWER', '2024-10-01', False),
    ]
    view = make_as_of(events, [{'problem_id': f'10/{i}'} for i in 'ABCDEF'])
    ac, weak, observed = feedback_pairs(view)
    assert ac == [('u', '10/A')]
    assert weak == [('u', '10/B')]
    assert len(observed) == 6


def test_pairwise_control_and_weighted_same_initialisation():
    ac = [(0, 0), (1, 2)]
    weak = [(0, 1)]
    observed = [(0, 0), (0, 1), (1, 2)]
    config = dict(factors=4, iterations=4, learning_rate=.1, regularization=.01)
    control = _fit_pairwise(ac, weak, observed, (2, 3), config, 0, 0., 2)
    again = _fit_pairwise(ac, weak, observed, (2, 3), config, 0, 0., 2)
    weighted = _fit_pairwise(ac, weak, observed, (2, 3), config, 0, .2, 2)
    np.testing.assert_array_equal(control[0], again[0])
    assert not np.array_equal(control[0], weighted[0])


def test_pairwise_control_learns_clustered_feedback():
    shape = (120, 120)
    ac = [(u, i) for u in range(shape[0]) for i in range((u % 6) * 20, (u % 6 + 1) * 20)
          if (u + i) % 5 != 0]
    diagnostics = {}
    config = dict(factors=128, iterations=20, learning_rate=.05, regularization=.01)
    control = _fit_pairwise(ac, [], ac, shape, config, 0, 0., 256, diagnostics=diagnostics)
    same = _fit_pairwise(ac, [], ac, shape, config, 0, 0., 256)
    np.testing.assert_array_equal(control[0], same[0])
    initial, final = diagnostics['epochs'][0], diagnostics['epochs'][-1]
    assert final['pairwise_loss'] < initial['pairwise_loss'] / 2
    assert final['pairwise_accuracy'] > .9


@pytest.mark.parametrize('control_only', [False, True])
def test_weighted_random_top50_validation(make_as_of, tmp_path, project_root, control_only):
    from pers.experiments.random_ac.runner import run_config

    events = [(u, f'10/{i}', 'OK', '2024-08-01', True)
              for u, indices in [('a', range(8)), ('b', range(4, 12))] for i in indices]
    events.append(('a', '10/12', 'WRONG_ANSWER', '2024-08-02', True))
    view = make_as_of(events, [dict(problem_id=f'10/{i}', rating=1200, tags=['dp']) for i in range(60)])
    dataset = prepare_views(view, view, ['a', 'b'], tmp_path/'dataset', 'fixture', 42)
    config_dir = project_root/'configs/experiments/cf1000/weighted-feedback'
    prefix = 'bpr-control-' if control_only else ''
    recipe = yaml.safe_load((config_dir/f'{prefix}temporal-seed0.yaml').read_text())
    for key in ('profiles_config', 'content_config', 'bpr_config', 'additional_cf_config'):
        if key not in recipe:
            continue
        recipe[key]['path'] = str(project_root/recipe[key]['path'])
    models = tmp_path/'models.yaml'
    models.write_text(yaml.safe_dump(recipe))
    benchmark = yaml.safe_load((config_dir/f'{prefix}random-seed0.yaml').read_text())
    benchmark.update(dataset_root=str(dataset.parent), dataset_sha256=_digest(dataset),
                     output_root=str(tmp_path/'out'), experiments_config=dict(path=str(models), sha256=_digest(models)))
    config = tmp_path/'benchmark.yaml'
    config.write_text(yaml.safe_dump(benchmark))
    manifest = run_config(config)
    data = json.loads(manifest.read_text())
    assert data['seeds'] == [0]
    assert data['executed_stages'] == ['validation']
    assert not data['random_test_labels_loaded']
    summary = json.loads((manifest.parent/'validation'/'top-k-summary.json').read_text())
    assert set(summary['random_ac_holdout']) == set(recipe['models'])
    control = next(m for m in data['stages']['validation']['models'] if m['model']=='bpr_control')
    assert len(control['artifacts']['training_diagnostics']['epochs'])==21


@pytest.mark.parametrize('control_only', [False, True])
def test_weighted_temporal_top50_validation(multi_validation_run, tmp_path, project_root, control_only):
    from pers.experiments.temporal.runner import run_validation

    run_config, _ = multi_validation_run
    name = 'bpr-control-temporal-seed0.yaml' if control_only else 'temporal-seed0.yaml'
    source = project_root/'configs/experiments/cf1000/weighted-feedback'/name
    recipe = yaml.safe_load(source.read_text())
    for key in ('profiles_config', 'content_config', 'bpr_config', 'additional_cf_config'):
        if key not in recipe:
            continue
        recipe[key]['path'] = str(project_root/recipe[key]['path'])
    recipe.update(run_config=str(run_config), output_root=str(tmp_path/'out'))
    config = tmp_path/'models.yaml'
    config.write_text(yaml.safe_dump(recipe))
    manifest = run_validation(config)
    data = json.loads(manifest.read_text())
    assert data['seeds'] == [0]
    assert not data['test_labels_loaded']
    summary = json.loads((manifest.parent/'top-k-summary.json').read_text())
    assert set(summary) == {'solved', 'attempted'}
    assert set(summary['solved']) == set(recipe['models'])
    control = next(m for m in data['models'] if m['model']=='bpr_control')
    assert len(control['artifacts']['training_diagnostics']['epochs'])==21
