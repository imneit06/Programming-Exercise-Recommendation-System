from pathlib import Path

import pytest

from pers.core.contracts import RankedItem, RankedList
from pers.evaluation.top20 import evaluate_top20


def test_rank_11_counts_only_when_displaying_twenty(tmp_path: Path, monkeypatch):
    import pers.evaluation.top20 as module
    from types import SimpleNamespace

    config = tmp_path/'band.yaml'
    config.write_text("schema_version: '0.1'\nchallenge_band: {delta_low: 0, delta_high: 400}\n")
    monkeypatch.setattr(module, 'effective_proficiency', lambda profile, tags: (1000, False))
    ranked = RankedList('u', 'c', tuple(RankedItem(str(i), 0.0, 'fixture', 1000 if i < 10 else 1500, ())
                                     for i in range(20)))
    report = evaluate_top20([ranked], [SimpleNamespace(user_id='u', candidate_set_id='c', problem_ids=('10',))],
                            {'u': object()}, config)
    assert report['macro_recall'] == 1
    assert report['macro_precision'] == .05
    assert report['macro_mrr'] == pytest.approx(1/11)
    assert report['macro_band_ratio'] == .5
    assert report['gap_mean'] == 250


def test_top50_reports_increment_from_positions_21_to_50(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import pers.evaluation.top20 as module

    config = tmp_path/'band.yaml'
    config.write_text("schema_version: '0.1'\nchallenge_band: {delta_low: 0, delta_high: 400}\n")
    monkeypatch.setattr(module, 'effective_proficiency', lambda profile, tags: (1000, False))
    ranking = RankedList('u', 'c', tuple(RankedItem(str(i), 0.0, 'fixture', 1200, ()) for i in range(50)))
    label = SimpleNamespace(user_id='u', candidate_set_id='c', problem_ids=('48',))
    result = module.evaluate_top50([ranking], [label], {'u': object()}, config)
    assert result['k'] == 50 and result['macro_precision'] == .02
    assert result['macro_mrr'] == pytest.approx(1/49)
    assert result['added_hit_pairs'] == result['additional_users_with_hit'] == 1
