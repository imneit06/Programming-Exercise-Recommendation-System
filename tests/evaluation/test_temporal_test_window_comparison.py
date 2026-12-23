import pytest

from pers.experiments.temporal import window_comparison


def test_rerating_window_uses_same_rankings_and_paired_labelled_users():
    rankings = {'bpr/seed-0': {'a': ('first', 'second'), 'b': ('late',)}}
    models = {'bpr/seed-0': 'bpr'}
    four = {'a': ('first',), 'b': ()}
    six = {'a': ('first', 'second', 'missing'), 'b': ('late',)}

    common = window_comparison.labelled_overlap(four, six)
    assert common == {'a'}
    assert window_comparison.score(rankings, models, four)['bpr'][20]['ranking_users'] == 1
    paired = window_comparison.score(rankings, models, six, common)['bpr']
    assert set(paired) == {10, 20, 50}
    assert paired[50]['ranking_users'] == 1
    assert paired[50]['macro_recall'] == pytest.approx(2 / 3)


def test_saved_ranking_rejects_wrong_candidate_identity():
    rows = [{'user_id': 'a', 'candidate_set_id': 'old', 'items': [{'problem_id': 'x'}]}]
    labels = {'a': {'solved': {'candidate_set_id': 'other', 'problem_ids': ['x']}}}
    with pytest.raises(ValueError, match='candidate'):
        window_comparison.ranking_ids(rows, labels)


def test_window_comparison_writes_a_separate_report(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    import json
    from types import SimpleNamespace

    cutoff = datetime(2025, 7, 1, tzinfo=timezone.utc)
    short_end = datetime(2025, 11, 1, tzinfo=timezone.utc)
    full_end = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def record(end, ids):
        return {'u': {truth: dict(candidate_set_id='set', window_end=end.isoformat(),
                                  problem_ids=ids, sensitivity_problem_ids=ids)
                      for truth in window_comparison.TRUTHS}}

    view = SimpleNamespace(cutoff=cutoff)
    four = record(short_end, ['p'])
    six = record(full_end, ['p', 'later'])
    ranked = {'bpr/seed-0': {'u': ('p', 'later')}}
    models = {'bpr/seed-0': 'bpr'}
    monkeypatch.setattr(window_comparison, 'source_files', lambda: [])
    monkeypatch.setattr(window_comparison, '_environment', lambda _: {})
    monkeypatch.setattr(window_comparison, '_load_original', lambda root, dataset, pins: (
        (root, {}, {}, view, None, short_end if dataset == 'cf1000' else full_end, ('u',), None, None, None),
        four if dataset == 'cf1000' else six, ranked, models))
    monkeypatch.setattr(window_comparison, '_build_records', lambda *args, label_end: (four, {'failures': []}))
    monkeypatch.setattr(window_comparison, 'build_candidate_sets',
                        lambda view, users: (SimpleNamespace(problem_ids=('p', 'later')),))

    destination = tmp_path / 'output' / 'comparison'
    manifest = window_comparison.run(tmp_path, destination)
    assert json.loads(manifest.read_text(encoding='utf-8'))['training_runs'] == 0
    summary = json.loads((destination / 'top-k-summary.json').read_text(encoding='utf-8'))
    solved = summary['reports']['solved']
    assert solved['window_all']['four']['bpr']['50']['total_positives'] == 1
    assert solved['window_all']['six']['bpr']['50']['total_positives'] == 2
    assert solved['dataset_common_labelled']['cf1000']['bpr']['20']['ranking_users'] == 1
    assert summary['shared_equal_candidates'] == 1
    assert 'Delta NDCG' in (destination / 'top-k-report.md').read_text(encoding='utf-8')
    with pytest.raises(ValueError, match='must be new'):
        window_comparison.run(tmp_path, destination)
