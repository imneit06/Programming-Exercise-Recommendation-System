"""Fixture tests (synthetic data) for the ALS fold-in version of the recent / random / oldest diagnostic."""
from datetime import datetime, timezone
import json
from types import SimpleNamespace

import duckdb
import numpy as np
import pytest
from scipy.sparse import csr_matrix
import yaml

from pers.experiments.analysis import recency_als as als
from pers.experiments.analysis import recency_gate0 as gate

ALS = dict(factors=4, regularization=0.01, alpha=20, iterations=15, num_threads=1)


def day(year, month, d=1):
    return datetime(year, month, d, tzinfo=timezone.utc)


def test_fold_in_of_a_batch_matches_one_profile_at_a_time():
    matrix = csr_matrix(np.array([[1, 1, 0, 0], [1, 1, 0, 0], [0, 0, 1, 1], [0, 0, 1, 1]], dtype=np.float32))
    model = als.fit_als(matrix, ALS, seed=0)
    warm = np.ones(4, dtype=bool)
    together = als.fold_in_scores(model, [[0], [2]], warm)
    assert together.shape == (2, 4)
    assert np.allclose(together[0], als.fold_in_scores(model, [[0]], warm)[0], atol=1e-5)
    assert together[0][1] > together[0][3] and together[1][3] > together[1][1]


def test_item_without_training_interactions_never_outranks_a_warm_item():
    matrix = csr_matrix(np.array([[1, 1, 0], [1, 0, 0]], dtype=np.float32))
    model = als.fit_als(matrix, ALS, seed=0)
    scores = als.fold_in_scores(model, [[0]], np.array([True, True, False]))[0]
    assert scores[2] == -np.inf and np.isfinite(scores[:2]).all()
    assert gate.top_columns(scores, np.arange(3)).tolist()[-1] == 2


@pytest.fixture
def drift(tmp_path, monkeypatch):
    """Every user moves from one topic (old) to the other (recent); the later target is in the recent topic."""
    users = [f'u{i:02d}' for i in range(12)]
    topic_a = [f'a{i:02d}' for i in range(8)]
    topic_b = [f'b{i:02d}' for i in range(8)]
    rows = []
    for n, user in enumerate(users):
        first, second = (topic_a, topic_b) if n % 2 == 0 else (topic_b, topic_a)
        rows += [(user, first[(n // 2 + i) % 8], f'2023-01-0{i + 1}') for i in range(3)]
        chosen = [second[(n // 2 + i) % 8] for i in range(4)]
        rows += [(user, pid, f'2024-03-0{i + 1}') for i, pid in enumerate(chosen[:3])]
        rows.append((user, chosen[3], '2024-10-05'))
    background = [f'bg{i:02d}' for i in range(16)]
    for n, user in enumerate(background):
        topic = topic_a if n % 2 == 0 else topic_b
        rows += [(user, topic[(n // 2 + i) % 8], f'2023-02-0{i + 1}') for i in range(5)]
    users += background
    events = tmp_path / 'view' / 'events.parquet'
    events.parent.mkdir()
    with duckdb.connect() as db:
        db.execute('CREATE TABLE e(user_id VARCHAR, problem_id VARCHAR, event_time TIMESTAMPTZ, '
                   'participant_type VARCHAR, is_team BOOLEAN, ghost BOOLEAN, attribution_verified BOOLEAN, '
                   'train_activity_eligible BOOLEAN, verdict VARCHAR)')
        db.executemany("INSERT INTO e VALUES (?, ?, ?, 'PRACTICE', false, false, true, true, 'OK')",
                       [[u, p, t + ' 00:00:00+00'] for u, p, t in rows])
        db.execute(f"COPY e TO '{events.as_posix()}' (FORMAT PARQUET)")
    (events.parent / 'manifest.json').write_bytes(b'{}')
    view = SimpleNamespace(cutoff=day(2025, 2), views={'events': events})
    tables = dict(
        problems=[dict(problem_id=p, contest_id=1, rating=800, source_kind='wayback',
                       available_time='2022-01-01T00:00:00+00:00') for p in topic_a + topic_b],
        contests=[dict(contest_id=1, start_time='2022-01-01T00:00:00+00:00', duration_seconds=7200)])
    for module in (gate, als):
        monkeypatch.setattr(module, 'config_root', lambda path: tmp_path)
        monkeypatch.setattr(module, 'load_as_of', lambda path, include_events: view)
        monkeypatch.setattr(module, '_read_view', lambda view, include_events: tables)
        monkeypatch.setattr(module, 'source_files', lambda: [])
        monkeypatch.setattr(module, '_environment', lambda root: {})

    def ref(name, text=None):
        if text is not None:
            (tmp_path / name).write_text(text, encoding='utf-8')
        return dict(path=name, sha256=gate._digest(tmp_path / name))

    shared = dict(schema_version='0.1', output_root='output/analyses',
        label_config=ref('label.yaml', yaml.safe_dump(dict(window_end='2025-07-01T00:00:00Z',
                                                           as_of_manifest='view/manifest.json'))),
        cohort=ref('cohort.json', json.dumps(dict(user_ids=users))), earlier_cohort=None,
        profile_size=3, min_history=6, half_min_history=6, random_seeds=[0, 1, 2], bootstrap_samples=200, seed=0)
    (tmp_path / 'gate.yaml').write_text(yaml.safe_dump(dict(shared, run_id='gate0-fixture', neighbors=100,
                                                            half_lives=[180])), encoding='utf-8')
    gate.run_gate0(tmp_path / 'gate.yaml')
    config = dict(shared, run_id='als-fixture', model_seeds=[0, 1, 2],
        models=ref('models.yaml', yaml.safe_dump(dict(schema_version='0.1', itemknn=dict(k=10), als=ALS))),
        gate0_summary=ref('output/analyses/gate0-fixture/summary.json'),
        gate0_per_user=ref('output/analyses/gate0-fixture/per_user.json'))

    def write():
        (tmp_path / 'als.yaml').write_text(yaml.safe_dump(config), encoding='utf-8')
        return tmp_path / 'als.yaml'

    return SimpleNamespace(root=tmp_path, config=config, write=write, ref=ref)


def test_run_prefers_recent_profile_and_never_trains_on_later_events(drift, monkeypatch):
    fitted = []
    original = als.fit_als
    monkeypatch.setattr(als, 'fit_als', lambda matrix, config, seed: (
        fitted.append((int(matrix.nnz), seed)) or original(matrix, config, seed)))

    summary = als.run_recency_als(drift.write())

    # 12 users x 6 + 16 background x 5 before the pseudo-cutoff; the 12 later events are targets only.
    assert fitted == [(152, 0), (152, 1), (152, 2)]
    group = summary['variants']['fixed_size']['all']
    assert group['users'] == 12
    assert group['ndcg']['recent'] > group['ndcg']['oldest']
    assert group['recent_minus_random']['mean'] > 0
    assert summary['primary_supported'] is (group['recent_minus_random']['ci95'][0] > 0)
    assert summary['validation_labels_loaded'] is False and summary['test_labels_loaded'] is False
    report = (drift.root / 'output/analyses/als-fixture/report.md').read_text(encoding='utf-8')
    assert 'ItemKNN' in report and 'ALS' in report


def test_run_refuses_a_different_user_set_than_gate0(drift):
    path = drift.root / 'output/analyses/gate0-fixture/per_user.json'
    rows = json.loads(path.read_text(encoding='utf-8'))
    path.write_text(json.dumps(rows[1:]), encoding='utf-8')
    drift.config['gate0_per_user'] = drift.ref('output/analyses/gate0-fixture/per_user.json')
    with pytest.raises(ValueError, match='Gate 0'):
        als.run_recency_als(drift.write())
    assert not (drift.root / 'output/analyses/als-fixture').exists()
