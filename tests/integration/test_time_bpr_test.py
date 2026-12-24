"""Post-hoc Test of time-aware BPR on a synthetic fixture: published Test run first, then the study beside it."""
from datetime import datetime, timezone
import json

import pytest
import yaml


@pytest.fixture
def study(make_as_of, tmp_path, monkeypatch, project_root):
    from pers.experiments.analysis import time_bpr_test as runner
    from pers.experiments.temporal import test_runner

    view = make_as_of([('a', '10/0', 'OK', '2024-08-01', True),
                       ('b', '10/1', 'OK', '2024-08-01', True),
                       ('a', '10/3', 'OK', '2023-08-01', True)],
                      [dict(problem_id=f'10/{i}', rating=1200, tags=['dp']) for i in range(54)])
    end = datetime(2025, 11, 1, tzinfo=timezone.utc)
    users = ('a', 'b', 'cold')
    lock = yaml.safe_load((project_root/'configs/protocols/cf1000-historical-v2/g3-test-lock.yaml').read_bytes())
    for ref in lock['fit']['config_refs'].values():
        ref['path'] = str(project_root/ref['path'])
    lock['inference']['bootstrap']['resamples'] = 50
    lock_path = tmp_path/'lock.yaml'
    lock_path.write_text(yaml.safe_dump(lock), encoding='utf-8')
    audit_config = tmp_path/'audit.yaml'
    audit_config.write_text('fixture', encoding='utf-8')
    audit_dir = tmp_path/'audit'
    audit_dir.mkdir()
    labels_path = audit_dir/'labels.json.gz'
    payload = {}
    for candidate in test_runner.build_candidate_sets(view, users):
        uid = candidate.user_id
        ids = {'a': ['10/1'], 'b': ['10/0'], 'cold': []}[uid]  # warm items: nonzero NDCG
        row = dict(user_id=uid, candidate_set_id=candidate.candidate_set_id,
                   cutoff=view.cutoff.isoformat(), window_end=end.isoformat(), problem_ids=ids,
                   sensitivity_problem_ids=ids)
        payload[uid] = dict(solved=row, attempted=row)
    test_runner._write(labels_path, payload)
    audit_manifest = audit_dir/'manifest.json'
    test_runner._write(audit_manifest, dict(
        artifact_kind='temporal_test_label_audit', status='complete', stage='test',
        test_labels_loaded=True, training_runs=0, g3_lock_sha256=test_runner._digest(lock_path),
        snapshot_id=view.snapshot_id, view_id=view.view_id, cutoff=view.cutoff.isoformat(),
        window_end=end.isoformat(), outputs={'labels.json.gz': test_runner._digest(labels_path)}))
    prepared = lambda *a, **k: (tmp_path, {lock_path: test_runner._digest(lock_path)},
                                {'contract': {'manifest_id': 'fixture'}}, view, None, end, users, None, lock_path,
                                audit_dir)
    monkeypatch.setattr(test_runner, '_prepare', prepared)
    monkeypatch.setattr(runner, '_prepare', prepared)

    def ref(path):
        return dict(path=str(path), sha256=test_runner._digest(path))

    audit_refs = dict(audit_config=ref(audit_config), audit_manifest=ref(audit_manifest))
    cfg = tmp_path/'published.yaml'
    cfg.write_text(yaml.safe_dump(dict(output='output/published', **audit_refs)), encoding='utf-8')
    published = test_runner.run(cfg)

    trainer = project_root/'src/pers/models/time_bpr.py'
    validation = tmp_path/'validation.json'
    validation.write_text(json.dumps(dict(
        artifact_kind='time_bpr_validation', status='complete', test_labels_loaded=False,
        source_checksums={'src/pers/models/time_bpr.py': test_runner._digest(trainer)},
        inputs={'bpr': lock['fit']['config_refs']['bpr_config']['sha256']})), encoding='utf-8')

    def recipe(**changes):
        data = dict(schema_version='0.1', run_id='study', output_root='output', **audit_refs,
                    published_test=ref(published), validation_run=ref(validation), earlier_cohort=None)
        data.update(changes)
        path = tmp_path/'study.yaml'
        path.write_text(yaml.safe_dump(data), encoding='utf-8')
        return path

    return dict(runner=runner, recipe=recipe, validation=validation, ref=ref, output=tmp_path/'output/study')


def test_rankings_are_written_before_labels_and_published_numbers_are_reproduced(study, monkeypatch):
    runner, output = study['runner'], study['output']
    original = runner._audit_labels

    def guarded_loader(*args):
        assert (output/'rankings-top50.json.gz').is_file()
        return original(*args)

    monkeypatch.setattr(runner, '_audit_labels', guarded_loader)
    assert runner.run_study(study['recipe']()) == output
    summary = json.loads((output/'summary.json').read_bytes())
    assert summary['post_hoc'] is True
    assert set(summary['groups']['all']['ndcg']) >= {'decay_180', 'control', 'recent_180', 'bpr', 'cf_difficulty'}
    assert 'decay_180_minus_bpr' in summary['groups']['all']['differences']
    assert set(summary['extended']) == {'solved', 'attempted'}
    assert set(summary['extended']['solved']['decay_180']) == {'10', '20', '50'}
    manifest = json.loads((output/'manifest.json').read_bytes())
    assert manifest['stage'] == 'test' and manifest['test_labels_loaded'] is True
    with pytest.raises(ValueError, match='already exists'):
        runner.run_study(study['recipe']())


def test_a_changed_trainer_is_refused_before_anything_is_written(study):
    data = json.loads(study['validation'].read_bytes())
    data['source_checksums']['src/pers/models/time_bpr.py'] = '0' * 64
    study['validation'].write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='trainer'):
        study['runner'].run_study(study['recipe'](validation_run=study['ref'](study['validation'])))
    assert not study['output'].exists()


def test_published_numbers_that_cannot_be_reproduced_stop_the_run(study, monkeypatch):
    runner = study['runner']
    original = runner.evaluate_top50
    monkeypatch.setattr(runner, 'evaluate_top50', lambda *a: dict(original(*a), macro_ndcg=0.5))
    with pytest.raises(ValueError, match='reproduce'):
        runner.run_study(study['recipe']())
    assert not (study['output']/'manifest.json').exists()


@pytest.fixture
def fusion(study, tmp_path, project_root, monkeypatch):
    from pers.experiments.analysis import time_bpr_difficulty_test as runner

    monkeypatch.setattr(runner, '_prepare', study['runner']._prepare)

    earlier = study['recipe'](run_id='time-only')
    study['runner'].run_study(earlier)
    data = yaml.safe_load(earlier.read_text(encoding='utf-8'))
    validation = tmp_path/'fusion-validation.json'
    validation.write_text(json.dumps(dict(
        artifact_kind='time_bpr_difficulty_validation', status='complete', test_labels_loaded=False,
        source_checksums={name: study['ref'](project_root/name)['sha256'] for name in runner.METHOD_SOURCES})),
        encoding='utf-8')

    def recipe(**changes):
        config = dict(data, run_id='fusion', validation_run=study['ref'](validation),
                      time_bpr_test=study['ref'](tmp_path/'output/time-only/manifest.json'))
        config.update(changes)
        path = tmp_path/'fusion.yaml'
        path.write_text(yaml.safe_dump(config), encoding='utf-8')
        return path

    return dict(runner=runner, recipe=recipe, validation=validation, ref=study['ref'], output=tmp_path/'output/fusion')


def test_fused_rankings_are_written_before_labels(fusion, monkeypatch):
    runner, output = fusion['runner'], fusion['output']
    original = runner._audit_labels

    def guarded_loader(*args):
        assert (output/'rankings-top50.json.gz').is_file()
        return original(*args)

    monkeypatch.setattr(runner, '_audit_labels', guarded_loader)
    assert runner.run_study(fusion['recipe']()) == output
    summary = json.loads((output/'summary.json').read_bytes())
    assert summary['post_hoc'] is True
    assert set(summary['groups']['all']['ndcg']) == {'decay_180_difficulty', 'decay_180', 'bpr', 'hybrid',
                                                    'cf_difficulty'}
    assert set(summary['extended']['solved']['decay_180_difficulty']) == {'10', '20', '50'}
    assert 'passed_on_this_dataset' in summary['criteria']
    assert 'hậu kiểm lần hai' in (output/'report.md').read_text(encoding='utf-8')


def test_a_retrained_ranking_differing_from_the_time_aware_test_run_stops(fusion, monkeypatch):
    runner = fusion['runner']
    calls = iter(range(10))
    monkeypatch.setattr(runner, '_order', lambda ranked: next(calls))  # every call gives a different order
    with pytest.raises(ValueError, match='time-aware Test run'):
        runner.run_study(fusion['recipe']())
    assert not fusion['output'].exists()


def test_fusion_code_differing_from_its_validation_run_is_refused(fusion):
    data = json.loads(fusion['validation'].read_bytes())
    data['source_checksums']['src/pers/models/hybrid.py'] = '0' * 64
    fusion['validation'].write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='Validation run'):
        fusion['runner'].run_study(fusion['recipe'](validation_run=fusion['ref'](fusion['validation'])))
    assert not fusion['output'].exists()
