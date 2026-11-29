"""Synthetic scoring/normalization checks, not research results."""
import numpy as np
import pytest


@pytest.mark.parametrize('transform', ['percentile', 'minmax'])
def test_cf_normalization_keeps_cold_below_every_warm_and_preserves_ties(transform):
    from pers.models.hybrid import normalize_cf
    x = normalize_cf(np.array([-3., -2., -2., -4., np.nan]), [True, True, True, False, False], transform)
    assert 0 < x[0] < x[1] == x[2] <= 1
    assert x[3] == 0 and np.isnan(x[4])
    tied = normalize_cf(np.array([5., 5.]), [True, True], transform)
    assert tied[0] == tied[1] and tied[0] > 0


def test_fusion_weights_and_disabled_components():
    from pers.models.hybrid import fuse
    components = np.array([[0.2, 0.8, 1.0], [0.2, np.nan, 1.0], [np.nan, np.nan, np.nan]])
    scores, masks = fuse(components, (0.5, 0.3, 0.2))
    assert scores[:2] == pytest.approx([0.54, (0.1+0.2)/0.7])
    assert np.isnan(scores[2]) and list(masks) == [7, 5, 0]
    scores, masks = fuse(components, (0.5, 0.5, 0))
    assert scores[:2] == pytest.approx([0.5, 0.2])
    assert list(masks) == [3, 1, 0]


@pytest.mark.parametrize('weights', [(-0.1, 0.5, 0.6), (0.1, 0.1, 0.1), (True, 0, 0), (float('nan'), 0, 0)])
def test_invalid_fusion_weights_fail(weights):
    from pers.models.hybrid import fuse
    with pytest.raises(ValueError):
        fuse(np.ones((2, 3)), weights)


def test_difficulty_score_peaks_inside_band():
    from pers.models.hybrid import difficulty_scores
    result = difficulty_scores([-100., 0, 200, 400, 500, np.nan], 0, 400, 100)
    assert result[:5] == pytest.approx([np.exp(-1), 1, 1, 1, np.exp(-1)])
    assert np.isnan(result[5])


def test_top_k_matches_score_descending_missing_last_id_order_at_tied_boundary():
    from pers.models.hybrid import top_indices
    x = np.array([-3., 2., 2., 2., 0., np.nan])
    assert list(top_indices(x, 2)) == [1, 2]
    assert list(top_indices(x, 6)) == [1, 2, 3, 4, 0, 5]
    assert list(top_indices(np.full(20, np.nan), 10)) == list(range(10))


def test_grids_keep_declared_budget_and_no_duplicate_weight_points():
    from pers.models.hybrid import weight_grid
    grid = weight_grid('hybrid')
    assert len(grid) == len(set(grid)) == 66
    assert all(sum(w) == pytest.approx(1) and min(w) >= 0 for w in grid)
    assert len(weight_grid('cf_topics')) == len(weight_grid('cf_difficulty')) == len(weight_grid('content')) == 11


def test_frontier_does_not_invent_composite_score_or_drop_equal_points():
    from pers.models.hybrid import pareto_frontier
    rows = [dict(config_id=k, mean_ndcg=n, mean_band_ratio=b) for k,n,b in
            [('a',.1,.5), ('b',.2,.4), ('c',.1,.4), ('d',.1,.5)]]
    assert pareto_frontier(rows) == ['a', 'b', 'd']


def test_cf_vertex_keeps_fixed_content_fallback_without_claiming_cf_factor():
    from pers.models.hybrid import fuse
    components = np.array([[np.nan,.8,.6],[np.nan,np.nan,.2],[np.nan,np.nan,np.nan]])
    scores, masks = fuse(components,(1.,0.,0.),np.array([[.8,.4],[np.nan,.3],[np.nan,np.nan]]))
    assert scores[:2] == pytest.approx([.6,.3])
    assert np.isnan(scores[2]) and list(masks)==[14,12,8]
    # The non-vertex ablation cannot turn a disabled Difficulty scorer on.
    scores,masks=fuse(components,(.5,.5,0.),np.ones((3,2)))
    assert scores[0]==.8 and np.isnan(scores[1:]).all()
    assert list(masks)==[2,0,0]


def test_default_trial_budgets_are_exact_and_ablation_transform_is_shared():
    from pers.experiments.selection.hybrid import grid_specs
    full=grid_specs('hybrid')
    assert len(full)==288
    assert sum(1 if r['variant'] in ('content','popularity') else 3 for r in full)==818
    ablation=grid_specs('ablations','minmax')
    assert len(ablation)==35
    assert sum(1 if r['variant']=='popularity' else 3 for r in ablation)==103
    assert {r['transform'] for r in ablation if r['variant'].startswith('cf_')}=={'minmax'}


@pytest.mark.parametrize('mask,expected,fallback,cold',[(17,1,False,True),(23,7,False,True),(14,1,True,False),(5,7,True,False)])
def test_audit_distinguishes_cold_item_floor_from_missing_component_fallback(mask,expected,fallback,cold):
    from pers.experiments.selection.hybrid import classify_mask
    result=classify_mask(mask,expected)
    assert result['fallback'] is fallback
    assert result['cold_item'] is cold
