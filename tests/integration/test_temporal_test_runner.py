from datetime import datetime, timezone
import json

import yaml


def test_temporal_test_refits_before_reading_audited_labels(make_as_of, tmp_path, monkeypatch, project_root):
    from pers.experiments.temporal import test_runner as runner

    view = make_as_of([('a', '10/0', 'OK', '2024-08-01', True),
                       ('b', '10/1', 'OK', '2024-08-01', True)],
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
    for candidate in runner.build_candidate_sets(view, users):
        uid = candidate.user_id
        ids = ['10/2'] if uid != 'cold' else []
        row = dict(user_id=uid, candidate_set_id=candidate.candidate_set_id,
                   cutoff=view.cutoff.isoformat(), window_end=end.isoformat(), problem_ids=ids,
                   sensitivity_problem_ids=ids)
        payload[uid] = dict(solved=row, attempted=row)
    runner._write(labels_path, payload)
    audit_manifest = audit_dir/'manifest.json'
    runner._write(audit_manifest, dict(
        artifact_kind='temporal_test_label_audit', status='complete', stage='test',
        test_labels_loaded=True, training_runs=0, g3_lock_sha256=runner._digest(lock_path),
        snapshot_id=view.snapshot_id, view_id=view.view_id, cutoff=view.cutoff.isoformat(),
        window_end=end.isoformat(), outputs={'labels.json.gz': runner._digest(labels_path)}))
    monkeypatch.setattr(runner, '_prepare', lambda *a, **k: (
        tmp_path, {lock_path: runner._digest(lock_path)}, {'contract': {'manifest_id': 'fixture'}},
        view, None, end, users, None, lock_path, audit_dir))
    output = tmp_path/'output/run'
    cfg = tmp_path/'run.yaml'
    cfg.write_text(yaml.safe_dump(dict(
        output='output/run', audit_config=dict(path=str(audit_config), sha256=runner._digest(audit_config)),
        audit_manifest=dict(path=str(audit_manifest), sha256=runner._digest(audit_manifest)))), encoding='utf-8')

    original = runner._audit_labels

    def guarded_loader(*args):
        assert (output/'rankings-top50.json.gz').is_file()
        assert len(list(output.glob('*-factors.npz'))) == 6
        return original(*args)

    monkeypatch.setattr(runner, '_audit_labels', guarded_loader)
    result = json.loads(runner.run(cfg).read_bytes())
    assert result['status'] == 'complete'
    assert len(result['models']) == 18
    assert result['future_labels_used_by_trainers'] is False
    assert result['supplementary_ks'] == [20, 50]
    contrasts = json.loads((output/'analysis.json').read_bytes())['contrasts']
    assert len(contrasts) == 4
    assert all(c['metrics']['ndcg']['users'] == 2 for c in contrasts)
