"""ALS fusion and time-aware ALS on the four-user synthetic frozen dataset (fixture only, not results)."""
import json

import numpy as np
import pytest
import yaml

from pers.core.paths import resolve_path
from pers.core.provenance import _digest


def _ref(path):
    return dict(path=str(path), sha256=_digest(path))


@pytest.fixture
def study(multi_validation_run, tmp_path, project_root):
    from pers.experiments.analysis import als_fusion as runner
    from pers.experiments.temporal.runner import run_validation

    run_config, _ = multi_validation_run
    base = project_root / 'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    data = yaml.safe_load(base.read_text())
    for key in ('profiles_config', 'content_config', 'bpr_config', 'hybrid_config'):
        data[key]['path'] = str(resolve_path(project_root, data[key]['path']))
    models = project_root / 'configs/experiments/cf1000/temporal/cf1000-itemknn-als-v1/models.yaml'
    data.update(models=['popularity', 'content', 'bpr', 'hybrid', 'als'], additional_cf_config=_ref(models),
                run_config=str(run_config), output_root=str(tmp_path / 'published'), run_id='published-fixture',
                save_factors=True)
    path = tmp_path / 'experiments.yaml'
    path.write_text(yaml.safe_dump(data))
    published = run_validation(path)
    reference = tmp_path / 'reference.json'
    reference.write_text('{"solved": {}}')

    def recipe(**changes):
        data = dict(schema_version='0.1', run_id='als', output_root=str(tmp_path / 'study'),
                    published=_ref(published), cf_difficulty_reference=_ref(reference), earlier_cohort=None,
                    min_ndcg_change=-0.02, min_ndcg_gain=0.05, bootstrap_samples=50, seed=0)
        data.update(changes)
        path = tmp_path / 'als.yaml'
        path.write_text(yaml.safe_dump(data))
        return path

    return dict(runner=runner, recipe=recipe, output=tmp_path / 'study/als', models=models)


def test_all_arms_are_ranked_before_labels_and_report_the_declared_criteria(study, monkeypatch):
    import pers.evaluation.run_inputs as label_inputs

    runner = study['runner']
    ranked, real_rank, real_labels = [], runner.rank_offline, label_inputs.load_validation_labels
    monkeypatch.setattr(runner, 'rank_offline', lambda *a, **k: ranked.append(1) or real_rank(*a, **k))

    def labels(*args, **kwargs):
        assert len(ranked) == 15  # five arms, three seeds
        return real_labels(*args, **kwargs)

    monkeypatch.setattr(label_inputs, 'load_validation_labels', labels)
    monkeypatch.setattr(runner, '_check_reproduced', lambda means, published: None)
    output = runner.run_study(study['recipe']())
    summary = json.loads((output / 'summary.json').read_text())
    assert summary['test_labels_loaded'] is False
    assert set(summary['extended']) == {'als', 'als_difficulty', 'als_hybrid', 'time_als', 'cf_difficulty'}
    assert set(summary['criteria']) == {'als_difficulty', 'als_hybrid', 'time_als'}
    assert (output / 'report.md').is_file()


def test_als_top_10_differing_from_the_published_run_stops_before_labels(study, monkeypatch):
    import pers.evaluation.run_inputs as label_inputs

    runner = study['runner']
    real = runner._problem_lists
    monkeypatch.setattr(runner, '_problem_lists', lambda ranked: {user: [] for user in real(ranked)})
    monkeypatch.setattr(label_inputs, 'load_validation_labels', lambda *a, **k: pytest.fail('labels opened'))
    with pytest.raises(ValueError, match='published run'):
        runner.run_study(study['recipe']())
    assert not study['output'].exists()


def test_time_als_without_decay_is_als_and_decay_keeps_confidence_at_least_one(study, monkeypatch):
    from pers.models import time_als

    runner = study['runner']
    seen = {}

    def check(as_of, config_path, seed, half_life):
        plain = runner.train_als(as_of, study['models'], seed)
        same = time_als.train_time_als(as_of, study['models'], seed, None)
        assert np.array_equal(plain.scorer.item_factors, same.scorer.item_factors)
        matrix, _, _ = time_als.confidence_matrix(as_of, 20, 180)
        assert matrix.data.min() >= 1
        for row in range(matrix.shape[0]):
            assert matrix[row].data.max() == pytest.approx(20)  # the user's newest pair keeps alpha
        assert matrix.data.max() <= 20 + 1e-5
        seen['checked'] = True
        return time_als.train_time_als(as_of, config_path, seed, half_life)

    monkeypatch.setattr(runner, 'train_time_als', check)
    monkeypatch.setattr(runner, '_check_reproduced', lambda means, published: None)
    runner.run_study(study['recipe']())
    assert seen['checked']


def test_the_fusion_accepts_a_user_without_als_factors():
    from pers.experiments.analysis.als_fusion import _AsFusionCf

    class Cold:
        def score(self, user_id, candidate_ids):
            return {'a': (None, 'no_embedding'), 'b': (1.0, 'als'), 'c': (0.0, 'cold_item')}

    result = _AsFusionCf(Cold()).score('u', ['a', 'b', 'c'])
    assert [result[p][1] for p in 'abc'] == ['user_no_embedding', 'bpr', 'cold_item']
