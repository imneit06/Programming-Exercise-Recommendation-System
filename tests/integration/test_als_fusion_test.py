"""Post-hoc Test of the ALS arms on a synthetic fixture: published Test run first, then the study beside it."""
from datetime import datetime, timezone
import json

import pytest
import yaml


@pytest.fixture
def study(make_as_of, tmp_path, monkeypatch, project_root):
    from pers.experiments.analysis import als_fusion_test as runner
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
        ids = {'a': ['10/1'], 'b': ['10/0'], 'cold': []}[uid]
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

    validation = tmp_path/'validation.json'
    validation.write_text(json.dumps(dict(
        artifact_kind='als_fusion_validation', status='complete', test_labels_loaded=False,
        source_checksums={name: test_runner._digest(project_root/name) for name in runner.METHOD_SOURCES},
        inputs={name: item['sha256'] for name, item in lock['fit']['config_refs'].items()})), encoding='utf-8')

    def recipe(**changes):
        data = dict(schema_version='0.1', run_id='study', output_root='output', **audit_refs,
                    published_test=ref(published), validation_run=ref(validation), earlier_cohort=None,
                    min_ndcg_change=-0.02, min_ndcg_gain=0.05)
        data.update(changes)
        path = tmp_path/'study.yaml'
        path.write_text(yaml.safe_dump(data), encoding='utf-8')
        return path

    return dict(runner=runner, recipe=recipe, validation=validation, ref=ref, output=tmp_path/'output/study')


def test_rankings_are_written_before_labels_beside_the_published_families(study, monkeypatch):
    runner, output = study['runner'], study['output']
    original = runner._audit_labels

    def guarded_loader(*args):
        assert (output/'rankings-top50.json.gz').is_file()
        return original(*args)

    monkeypatch.setattr(runner, '_audit_labels', guarded_loader)
    assert runner.run_study(study['recipe']()) == output
    summary = json.loads((output/'summary.json').read_bytes())
    assert summary['post_hoc'] is True
    assert set(summary['extended']) == {'als', 'als_difficulty', 'als_hybrid', 'time_als', 'popularity', 'itemknn',
                                        'bpr', 'hybrid', 'cf_difficulty'}
    assert set(summary['extended']['time_als']) == {'10', '20', '50'}
    assert set(summary['criteria']) == {'als_difficulty', 'als_hybrid', 'time_als'}
    assert 'time_als_minus_bpr' in summary['groups']['all']['differences']
    assert 'hậu kiểm' in (output/'report.md').read_text(encoding='utf-8')
    manifest = json.loads((output/'manifest.json').read_bytes())
    assert manifest['stage'] == 'test' and manifest['test_labels_loaded'] is True
    with pytest.raises(ValueError, match='already exists'):
        runner.run_study(study['recipe']())


def test_a_failed_evaluation_is_resumed_without_training_again(study, monkeypatch):
    runner, output = study['runner'], study['output']
    real_levels, real_als, real_time = runner._levels, runner.train_als, runner.train_time_als

    def broken(*args):
        raise RuntimeError('evaluation broke')

    def forbidden(*args, **kwargs):
        pytest.fail('trained again')

    monkeypatch.setattr(runner, '_levels', broken)
    with pytest.raises(RuntimeError, match='evaluation broke'):
        runner.run_study(study['recipe']())
    assert (output/'scoring.json').is_file() and not (output/'manifest.json').exists()

    monkeypatch.setattr(runner, '_levels', real_levels)
    monkeypatch.setattr(runner, 'train_als', forbidden)
    monkeypatch.setattr(runner, 'train_time_als', forbidden)
    assert runner.run_study(study['recipe']()) == output
    assert (output/'manifest.json').is_file()


def test_als_differing_from_the_published_test_run_stops_before_anything_is_written(study, monkeypatch):
    runner = study['runner']
    real = runner._problem_lists
    monkeypatch.setattr(runner, '_problem_lists', lambda ranked: {user: [] for user in real(ranked)})
    with pytest.raises(ValueError, match='published Test run'):
        runner.run_study(study['recipe']())
    assert not study['output'].exists()


def test_method_code_differing_from_the_validation_run_is_refused(study):
    data = json.loads(study['validation'].read_bytes())
    data['source_checksums']['src/pers/models/time_als.py'] = '0' * 64
    study['validation'].write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='Validation run'):
        study['runner'].run_study(study['recipe'](validation_run=study['ref'](study['validation'])))
    assert not study['output'].exists()


def test_runs_are_read_one_at_a_time_across_chunk_boundaries(tmp_path):
    from pers.experiments.analysis.als_fusion_test import _runs
    from pers.experiments.temporal.test_runner import _write

    value = {'a/seed-0': [dict(user_id='u', items=[dict(problem_id='1/A', tags=['dp', '}{,:'])])],
             'b': [], 'c': [dict(user_id='v', items=[])]}
    path = tmp_path/'rankings.json.gz'
    _write(path, value)
    for chunk in (1, 7, 1 << 20):
        assert list(_runs(path, chunk)) == list(value.items())
