import pytest


def test_shortened_audit_excludes_events_at_the_exclusive_end(monkeypatch):
    from contextlib import contextmanager
    from datetime import datetime, timezone
    from types import SimpleNamespace

    from pers.core.contracts import CandidateSet
    from pers.evaluation import temporal_test_audit as audit

    cutoff = datetime(2025, 7, 1, tzinfo=timezone.utc)
    short = datetime(2025, 11, 1, tzinfo=timezone.utc)
    end = datetime(2026, 1, 1, tzinfo=timezone.utc)
    view = SimpleNamespace(cutoff=cutoff)
    candidate = CandidateSet('set', 'u', 'view', 'snapshot', cutoff, ('early', 'edge'), ('early', 'edge'), {},
                             {'catalog': 2, 'global_candidates': 2})
    rows = [
        dict(problem_id=problem, event_time=when, submission_id=problem, observed_time=end.isoformat(), verdict='OK',
             participant_type='PRACTICE', attribution_verified=True, is_team=False, ghost=False,
             version_id=problem)
        for problem, when in [('early', datetime(2025, 10, 31, tzinfo=timezone.utc).isoformat()),
                              ('edge', short.isoformat())]
    ]

    @contextmanager
    def reader(*args):
        assert args[2] == end
        yield view, {'u': True}, SimpleNamespace(sources=None, observed_rows=lambda uid: rows)

    monkeypatch.setattr(audit, '_label_reader', reader)
    monkeypatch.setattr(audit, 'build_candidate_sets', lambda *_: (candidate,))
    monkeypatch.setattr(audit, '_raw_missing', lambda *_: [])
    monkeypatch.setattr(audit, '_known_versions', lambda *_: set())
    freeze = {'gate_thresholds': {'coverage_min': .95, 'candidates_per_user_min': 1}}
    labels, summary = audit._build_records(None, freeze, view, None, end, ('u',), None, label_end=short)
    assert labels['u']['solved']['problem_ids'] == ('early',)
    assert labels['u']['attempted']['problem_ids'] == ['early']
    assert not summary['failures']


def test_replay_attestation_requires_label_bytes_and_resolved_count():
    from pers.evaluation.temporal_test_audit import _verify_replay

    outputs = {f'{group}/u.json.gz': group for group in ('candidates', 'solved', 'attempted')}
    old = dict(status='complete', test_labels_loaded=False, outputs=outputs,
               config={'run_id': 'old', 'window_end': '2025-07-01T00:00:00Z'},
               identity_replay={'resolved_observations': 1})
    replay = dict(old, config=dict(old['config'], run_id='replay'))
    _verify_replay(old, replay, 1)
    with pytest.raises(ValueError, match='artifacts'):
        _verify_replay(old, dict(replay, outputs={**outputs, 'attempted/u.json.gz': 'changed'}), 1)
    with pytest.raises(ValueError, match='identity'):
        _verify_replay(old, dict(replay, identity_replay={'resolved_observations': 2}), 1)
    with pytest.raises(ValueError, match='Validation'):
        _verify_replay(old, dict(replay, test_labels_loaded=True), 1)


def test_test_audit_keeps_empty_or_inconsistent_outputs_for_review():
    from pers.evaluation.temporal_test_audit import _review_failures

    assert _review_failures(0, 2, 1.0, 0.95, 4, 1) == []
    assert len(_review_failures(1, 0, 0.9, 0.95, 0, 1)) == 4


def test_unlocked_g3_fails_before_opening_test_history(tmp_path, monkeypatch):
    import yaml

    from pers.evaluation import temporal_test_audit as audit

    lock = tmp_path/'lock.yaml'
    lock.write_text('schema_version: "0.1"\nstatus: REVIEW_REQUIRED\n', encoding='utf-8')
    config = tmp_path/'audit.yaml'
    config.write_text(yaml.safe_dump(dict(g3_lock=dict(path=str(lock), sha256=audit._digest(lock)),
                                         validation_run=None, validation_replay=None, label_recipe=None)),
                      encoding='utf-8')
    monkeypatch.setattr(audit, '_label_reader', lambda *args: pytest.fail('opened Test history'))
    with pytest.raises(ValueError, match='locked pre-Test'):
        audit.run(config)


@pytest.mark.parametrize('valid', [True, False])
def test_audit_only_publishes_usable_labels_after_integrity_checks(tmp_path, monkeypatch, valid):
    from contextlib import contextmanager
    from datetime import datetime, timezone
    import gzip
    import json
    from types import SimpleNamespace

    from pers.core.contracts import CandidateSet, LabelSet
    from pers.evaluation import temporal_test_audit as audit

    cutoff = datetime(2025, 7, 1, tzinfo=timezone.utc)
    end = datetime(2025, 11, 1, tzinfo=timezone.utc)
    view = SimpleNamespace(cutoff=cutoff, snapshot_id='snapshot', view_id='cutoff')
    candidate = CandidateSet('candidate', 'u', 'cutoff', 'snapshot', cutoff, ('p',), ('p',), {},
                             {'catalog': 1, 'global_candidates': 1})
    output = tmp_path/'out'
    lock = tmp_path/'lock'
    lock.write_bytes(b'fixture')
    freeze = {'gate_thresholds': {'coverage_min': .95, 'candidates_per_user_min': 1}}
    monkeypatch.setattr(audit, '_prepare', lambda path: (
        tmp_path, {lock: audit._digest(lock)}, freeze, view, None, end, ('u',), None, lock, output))
    monkeypatch.setattr(audit, 'source_files', lambda: [])
    monkeypatch.setattr(audit, 'build_candidate_sets', lambda view, users: (candidate,))
    monkeypatch.setattr(audit, '_raw_missing', lambda *args: [])
    monkeypatch.setattr(audit, '_known_versions', lambda *args: set())

    @contextmanager
    def reader(*args):
        yield view, {'u': True}, SimpleNamespace(sources=None, observed_rows=lambda uid: [])

    monkeypatch.setattr(audit, '_label_reader', reader)
    hits = ('p',) if valid else ('outside',)
    solved = LabelSet('label', 'candidate', 'u', cutoff, end, hits, hits, {})
    monkeypatch.setattr(audit, '_replay_acmsguru_labels', lambda *args: (
        solved, {'problem_ids': hits, 'sensitivity_problem_ids': hits}, 7))
    manifest, status = audit.run(tmp_path/'audit.yaml')
    data = json.loads(manifest.read_text(encoding='utf-8'))
    assert data['status'] == status == ('complete' if valid else 'REVIEW_REQUIRED')
    assert data['test_labels_loaded'] and data['training_runs'] == 0
    labels = output/'labels.json.gz'
    assert labels.exists() == valid
    if valid:
        assert json.loads(gzip.decompress(labels.read_bytes()))['u']['solved']['problem_ids'] == ['p']
        assert data['outputs']['labels.json.gz'] == audit._digest(labels)
