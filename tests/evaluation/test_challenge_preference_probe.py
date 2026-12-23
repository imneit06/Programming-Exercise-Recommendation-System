"""Fixture tests (synthetic data) for the per-user challenge preference probe."""
from datetime import datetime, timezone
import gzip
import hashlib
import json
from types import SimpleNamespace

import duckdb
import yaml

from pers.experiments.analysis import challenge_preference_probe as probe


def day(month, year=2024, d=1):
    return datetime(year, month, d, tzinfo=timezone.utc)


ESTIMATOR = dict(quantile=0.5, quantile_method='linear', min_evidence=3, window='all')


def ok(pid, when, ptype='PRACTICE', is_team=False, ghost=False, verified=True):
    return dict(problem_id=pid, time=when, participant_type=ptype, is_team=is_team,
                ghost=ghost, attribution_verified=verified)


def test_pseudo_cutoff_is_one_window_before_cutoff():
    assert probe.pseudo_cutoff(day(2, 2025), day(7, 2025)) == day(9)
    assert probe.pseudo_cutoff(day(12), day(7, 2025)) == day(5)


def test_proficiency_ignores_accepts_at_or_after_boundary_and_missing_ratings():
    first = {'a': day(1), 'b': day(2), 'c': day(3), 'late': day(9), 'unrated': day(1)}
    ratings = {'a': 800, 'b': 1000, 'c': 1200, 'late': 3000, 'unrated': None}
    assert probe.proficiency(first, ratings, day(9), ESTIMATOR) == 1000.0
    assert probe.proficiency({'a': day(1), 'b': day(2)}, ratings, day(9), ESTIMATOR) is None


def test_history_keeps_only_personal_practice_first_accepts_of_old_contests():
    rows = [
        ok('keep', day(10)),
        ok('contest_first', day(10), ptype='CONTESTANT'), ok('contest_first', day(11)),
        ok('team_first', day(10), is_team=True), ok('team_first', day(11)),
        ok('before_window', day(8)), ok('before_window', day(10)),
        ok('new_problem', day(10)),
        ok('unknown_contest', day(10)),
        ok('unrated', day(10)),
    ]
    ratings = dict.fromkeys(['keep', 'contest_first', 'team_first', 'before_window', 'new_problem',
                             'unknown_contest'], 1000)
    ratings['unrated'] = None
    starts = dict.fromkeys(ratings, day(1))
    starts['new_problem'] = day(9)
    del starts['unknown_contest']
    assert probe.history_problems(rows, day(9), day(2, 2025), ratings, starts) == ['keep']


def _records(personal_offsets):
    return {f'u{i}': dict(history_gap=offset, n=20, ability_then=1000 + 10 * i, ability_now=1000 + 10 * i)
            for i, offset in enumerate(personal_offsets)}


def test_personal_preference_that_persists_is_a_go():
    offsets = [-300, 300] * 30
    predictions = probe.predict(_records(offsets), shrinkage=10)
    truth = {f'u{i}': offset for i, offset in enumerate(offsets)}
    result = probe.evaluate(predictions, truth, threshold=0.10, samples=200, seed=0)
    assert result['mae']['M2_personal'] < result['mae']['M1_ability']
    assert result['go'] is True


def test_no_personal_signal_in_the_future_is_a_no_go():
    offsets = [-300, 300] * 30
    predictions = probe.predict(_records(offsets), shrinkage=10)
    truth = {f'u{i}': 0 for i in range(len(offsets))}
    result = probe.evaluate(predictions, truth, threshold=0.10, samples=200, seed=0)
    assert result['go'] is False


def test_target_gap_needs_minimum_rated_labels():
    ratings = {'a': 1100, 'b': 1300, 'c': 1500}
    assert probe.target_gap(['a', 'b', 'c'], ratings, 1000.0, 3) == 300.0
    assert probe.target_gap(['a', 'b', 'missing'], ratings, 1000.0, 3) is None


def _write(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return dict(path=path, sha256=hashlib.sha256(body).hexdigest())


def test_run_probe_end_to_end_on_synthetic_files(tmp_path, monkeypatch):
    users = ['u1', 'u2']
    ratings = {f'old{i}': 1000 for i in range(5)} | {f'hist{i}': 1200 for i in range(5)} \
        | {f'val{i}': 1300 for i in range(5)}
    events = tmp_path / 'view' / 'events.parquet'
    events.parent.mkdir()
    with duckdb.connect() as db:
        db.execute('CREATE TABLE e(user_id VARCHAR, problem_id VARCHAR, event_time TIMESTAMPTZ, '
                   'participant_type VARCHAR, is_team BOOLEAN, ghost BOOLEAN, attribution_verified BOOLEAN, '
                   'train_activity_eligible BOOLEAN, verdict VARCHAR)')
        for user in users:
            for prefix, when in (('old', '2024-01-10'), ('hist', '2024-10-10')):
                for i in range(5):
                    db.execute("INSERT INTO e VALUES (?, ?, ?, 'PRACTICE', false, false, true, true, 'OK')",
                               [user, f'{prefix}{i}', when + ' 00:00:00+00'])
        db.execute(f"COPY e TO '{events.as_posix()}' (FORMAT PARQUET)")

    view_manifest = _write(tmp_path / 'view' / 'manifest.json', b'{}')
    view = SimpleNamespace(cutoff=day(2, 2025), views={'events': events})
    tables = dict(problems=[dict(problem_id=pid, rating=value, contest_id=1) for pid, value in ratings.items()],
                  contests=[dict(contest_id=1, start_time='2023-01-01T00:00:00+00:00')])
    monkeypatch.setattr(probe, 'config_root', lambda path: tmp_path)
    monkeypatch.setattr(probe, 'load_as_of', lambda path, include_events: view)
    monkeypatch.setattr(probe, '_read_view', lambda view, include_events: tables)
    monkeypatch.setattr(probe, 'build_profiles',
                        lambda view, ids, path: {u: SimpleNamespace(global_proficiency=1100.0) for u in ids})
    monkeypatch.setattr(probe, 'source_files', lambda: [])
    monkeypatch.setattr(probe, '_environment', lambda root: {})

    outputs, solved = {}, [f'val{i}' for i in range(5)]
    for user in users:
        body = gzip.compress(json.dumps(dict(user_id=user, cutoff='2025-02-01T00:00:00+00:00',
            window_end='2025-07-01T00:00:00+00:00', problem_ids=solved)).encode())
        outputs[f'solved/{user}.json.gz'] = _write(tmp_path / 'prepared' / 'solved' / f'{user}.json.gz',
                                                   body)['sha256']
    outputs['summary.json'] = _write(tmp_path / 'prepared' / 'summary.json',
                                     json.dumps(dict(solved=dict(positive_pairs=10))).encode())['sha256']

    def ref(name, body):
        written = _write(tmp_path / name, body)
        return dict(path=name, sha256=written['sha256'])

    config = dict(schema_version='0.1', run_id='probe-fixture', output_root='output/analyses',
        label_config=ref('label.yaml', yaml.safe_dump(dict(window_end='2025-07-01T00:00:00Z',
            as_of_manifest=view_manifest['path'].relative_to(tmp_path).as_posix())).encode()),
        cohort=ref('cohort.json', json.dumps(dict(user_ids=users)).encode()),
        published_preparation=ref('prepared/manifest.json', json.dumps(dict(outputs=outputs)).encode()),
        profiles_config=ref('profiles.yaml', yaml.safe_dump(dict(schema_version='0.1',
            estimator=dict(estimator_version='fixture', quantile=0.5, window='all', min_evidence=3,
                           quantile_method='linear', skill_smoothing_strength=5, tag_min_evidence=2.0),
            challenge_band=dict(delta_low=0, delta_high=400))).encode()),
        earlier_cohort=None, min_problems=5, shrinkage=10, go_relative_improvement=0.1,
        bootstrap_samples=50, seed=0)
    (tmp_path / 'probe.yaml').write_text(yaml.safe_dump(config), encoding='utf-8')

    summary = probe.run_probe(tmp_path / 'probe.yaml')

    assert summary['eligible_users'] == 2
    assert summary['pseudo_cutoff'].startswith('2024-09-01')
    # Ability before the pseudo-cutoff is 1000, so the history gap is 200; ability at cutoff is 1100.
    assert summary['groups']['all']['history_gap_quantiles']['0.5'] == 200.0
    assert summary['groups']['all']['future_gap_quantiles']['0.5'] == 200.0
    assert (tmp_path / 'output/analyses/probe-fixture/report.md').is_file()


def test_beating_only_the_weaker_baseline_is_a_no_go():
    truth = {f'u{i}': 0.0 for i in range(20)}
    predictions = {u: dict(history_gap=1.0, M0_constant=10.0, M1_ability=500.0, M2_personal=100.0) for u in truth}
    result = probe.evaluate(predictions, truth, threshold=0.10, samples=200, seed=0)
    assert result['baseline'] == 'M0_constant'
    assert result['baseline_minus_m2'] == -90.0
    assert result['go'] is False
