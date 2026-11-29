import pytest


def test_component_weights_keep_relative_weight_of_remaining_components():
    from pers.experiments.random_ac.ablations import ablation_weights

    weights = ablation_weights([.8, .1, .1])
    assert weights['cf_topics'] == pytest.approx([8/9, 1/9, 0])
    assert weights['cf_difficulty'] == pytest.approx([8/9, 0, 1/9])
    with pytest.raises(ValueError):
        ablation_weights([.9, .1, 0])


def test_extended_reports_are_bound_to_model_and_seed():
    from pers.experiments.random_ac.ablations import _published_reports

    branch = {'bpr': {
        'per_seed_top50': [{'run': 'bpr/seed-0', 'seed': 0, 'k': 50, 'metric': .7},
                           {'run': 'bpr/seed-2', 'seed': 2, 'k': 50, 'metric': .5}]}}
    assert _published_reports(branch, 50) == {
        ('bpr', 0): dict(k=50, metric=.7), ('bpr', 2): dict(k=50, metric=.5)}


@pytest.mark.parametrize('stage', ['validation', 'test'])
def test_ablation_source_must_match_requested_random_stage(stage):
    from pers.experiments.random_ac.ablations import POLICY, _validate_source

    source = dict(status='complete', protocol_kind=POLICY, executed_stages=[stage],
                  random_test_labels_loaded=stage == 'test', original_temporal_test_labels_loaded=False,
                  heldout_labels_used_by_trainers=False, exploratory_ks=[10, 20, 50])
    _validate_source(source, stage)
    with pytest.raises(ValueError, match='source'):
        _validate_source(source, 'validation' if stage == 'test' else 'test')
    with pytest.raises(ValueError, match='source'):
        _validate_source(dict(source, heldout_labels_used_by_trainers=True), stage)
