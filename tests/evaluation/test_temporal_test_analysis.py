import pytest


def test_paired_bootstrap_uses_common_users_and_is_reproducible():
    from pers.evaluation.temporal_test_analysis import paired_bootstrap

    plan = {'resamples': 100, 'confidence_level': 0.95, 'seed': 2026}
    first = {'a': (0.5, 1), 'b': (0.75, 1), 'missing_other_model': (1.0, 1)}
    second = {'a': (0.25, 1), 'b': (0.5, 1)}
    result = paired_bootstrap(first, second, plan)
    assert result == paired_bootstrap(first, second, plan)
    assert result['users'] == 2
    assert result['difference'] == 0.25
    assert result['interval'] == [0.25, 0.25]
    assert result['p_value'] == pytest.approx(1 / 101)
    assert paired_bootstrap(first, {}, plan)['interval'] is None


def test_holm_monotone_and_respects_the_declared_family():
    from pers.evaluation.temporal_test_analysis import holm

    assert holm([0.04, 0.01, 0.02, None]) == pytest.approx([0.08, 0.04, 0.06, None])
