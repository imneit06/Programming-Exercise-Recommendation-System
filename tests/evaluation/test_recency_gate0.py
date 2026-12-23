"""Fixture tests (synthetic data) for Gate 0 of the time-aware BPR study."""
from datetime import datetime, timezone
import json
import math
from types import SimpleNamespace

import duckdb
import numpy as np
from scipy.sparse import csr_matrix
import yaml

from pers.experiments.analysis import recency_gate0 as gate


def day(year, month, d=1):
    return datetime(year, month, d, tzinfo=timezone.utc)


def test_profile_arms_hold_the_same_number_of_interactions():
    history = [f'p{i:02d}' for i in range(10)]
    arms = gate.profile_arms(history, 4, seeds=[0, 1], user='u1')
    assert arms['recent'] == history[-4:]
    assert arms['oldest'] == history[:4]
    assert all(len(set(arms[name])) == 4 and set(arms[name]) <= set(history) for name in ('random_0', 'random_1'))
    assert gate.profile_arms(history, 4, seeds=[0, 1], user='u1') == arms


def test_recent_popularity_halves_weight_every_half_life():
    weights = gate.decayed_counts([('a', day(2024, 1)), ('a', day(2024, 6, 29)), ('b', day(2024, 6, 29))],
                                  ['a', 'b', 'c'], day(2024, 6, 29), half_life=180)
    assert np.allclose(weights, [1.5, 1.0, 0.0])


def test_similarity_is_cosine_without_self_neighbors():
    matrix = csr_matrix(np.array([[1, 1, 0], [1, 0, 0], [0, 0, 1]], dtype=np.float32))
    similarity = gate.neighbor_similarity(matrix, 100).toarray()
    assert math.isclose(similarity[0, 1], 1 / math.sqrt(2), rel_tol=1e-6)
    assert similarity[0, 0] == 0 and similarity[0, 2] == 0


def test_metrics_at_ten_and_tie_break_by_column():
    scores = np.zeros(12)
    top = gate.top_columns(scores, np.arange(12))
    assert top.tolist() == list(range(10))
    ndcg, recall, hit = gate.metrics(top, {1, 11})
    assert math.isclose(ndcg, (1 / math.log2(3)) / (1 + 1 / math.log2(3)))
    assert (recall, hit) == (0.5, 1.0)


def test_run_gate0_prefers_recent_profile_when_interest_drifts(tmp_path, monkeypatch):
    # Every user moves from one topic (old) to the other (recent); the target after c0 is in the recent topic.
    users = [f'u{i:02d}' for i in range(12)]
    topic_a = [f'a{i:02d}' for i in range(8)]
    topic_b = [f'b{i:02d}' for i in range(8)]
    rows = []
    for n, user in enumerate(users):
        first, second = (topic_a, topic_b) if n % 2 == 0 else (topic_b, topic_a)
        for i in range(3):
            rows.append((user, first[(n // 2 + i) % 8], f'2023-01-0{i + 1}'))
        chosen = [second[(n // 2 + i) % 8] for i in range(4)]
        for i, pid in enumerate(chosen[:3]):
            rows.append((user, pid, f'2024-03-0{i + 1}'))
        rows.append((user, chosen[3], '2024-10-05'))
    # Background users stay inside one topic, so neighbourhoods follow topics. They have no targets.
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
    monkeypatch.setattr(gate, 'config_root', lambda path: tmp_path)
    monkeypatch.setattr(gate, 'load_as_of', lambda path, include_events: view)
    monkeypatch.setattr(gate, '_read_view', lambda view, include_events: tables)
    monkeypatch.setattr(gate, 'source_files', lambda: [])
    monkeypatch.setattr(gate, '_environment', lambda root: {})

    def ref(name, text):
        (tmp_path / name).write_text(text, encoding='utf-8')
        return dict(path=name, sha256=gate._digest(tmp_path / name))

    config = dict(schema_version='0.1', run_id='gate0-fixture', output_root='output/analyses',
        label_config=ref('label.yaml', yaml.safe_dump(dict(window_end='2025-07-01T00:00:00Z',
                                                           as_of_manifest='view/manifest.json'))),
        cohort=ref('cohort.json', json.dumps(dict(user_ids=users))), earlier_cohort=None,
        profile_size=3, min_history=6, half_min_history=6, random_seeds=[0, 1, 2], neighbors=100,
        half_lives=[180, 365], bootstrap_samples=200, seed=0)
    (tmp_path / 'gate.yaml').write_text(yaml.safe_dump(config), encoding='utf-8')

    summary = gate.run_gate0(tmp_path / 'gate.yaml')

    assert summary['pseudo_cutoff'].startswith('2024-09-01')
    group = summary['variants']['fixed_size']['all']
    assert group['users'] == 12
    assert group['ndcg']['recent'] > group['ndcg']['oldest']
    assert group['recent_minus_random']['mean'] > 0
    assert summary['popularity']['all']['users'] == 12
    assert summary['validation_labels_loaded'] is False
    assert (tmp_path / 'output/analyses/gate0-fixture/report.md').is_file()
