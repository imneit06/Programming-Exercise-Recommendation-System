"""Synthetic freeze/review evidence only; never approval of the real dataset."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pytest

from pers.core.contracts import GateDecision


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()




def freeze(fixture, gate=None):
    from pers.data.freeze import freeze_protocol
    snapshot,path,inputs,*_=fixture
    return freeze_protocol(snapshot,path,gate or GateDecision('PASS',(),True),inputs_path=inputs)


def test_freeze_publishes_bound_metadata_without_test_labels(freeze_case):
    snapshot,path,inputs,_,recipe,_=freeze_case
    before={p:sha(p) for p in (path,inputs,Path(recipe['normalized_manifest']['path']))}
    result=freeze(freeze_case)
    output=Path(recipe['output_root'])/recipe['freeze_id']
    publication=json.loads((output/'manifest.json').read_text())
    assert result.snapshot_id==snapshot.snapshot_id
    assert result.cutoff==datetime(2025,1,1,tzinfo=timezone.utc)
    assert publication['status']=='complete'
    assert publication['artifact_kind']=='frozen_dataset_protocol'
    assert publication['split_ids']=={'train':'view-1','test_cutoff':'fixture-test-cutoff'}
    assert publication['sealed_test_scope']['labels_loaded'] is False
    assert publication['sealed_test_scope']['window_end']=='2025-09-01T00:00:00Z'
    assert set(publication['feature_inputs'])=={'train_as_of_manifest','test_as_of_manifest'}
    assert set(publication['evaluation_inputs'])=={'validation_manifest'}
    assert publication['policy_versions']['study']=='synthetic-study-v1'
    for name,digest in publication['outputs'].items():
        assert sha(output/name)==digest
    assert all(sha(p)==digest for p,digest in before.items())


@pytest.mark.parametrize('status',['PENDING','REVIEW_REQUIRED'])
def test_freeze_rejects_unapproved_gate_without_output(freeze_case,status):
    with pytest.raises(ValueError,match='Gate PASS'):
        freeze(freeze_case,GateDecision(status,()))
    assert not Path(freeze_case[4]['output_root']).exists()


def test_freeze_rejects_pending_protocol_even_with_pass_object(freeze_case):
    freeze_case[3]['gate']['status']='PENDING'
    freeze_case[5]()
    with pytest.raises(ValueError,match='not ready'):
        freeze(freeze_case)


@pytest.mark.parametrize('failure',['missing','unapproved','unbound'])
def test_pass_declaration_requires_bound_final_review(freeze_case,failure):
    path=Path(freeze_case[3]['g2_review_reference'])
    if failure=='missing':
        path.unlink()
    else:
        record=json.loads(path.read_text())
        record['decision' if failure=='unapproved' else 'freeze_inputs_sha256']='PENDING' if failure=='unapproved' else '0'*64
        path.write_text(json.dumps(record))
    with pytest.raises((ValueError,FileNotFoundError)):
        freeze(freeze_case)
    assert not Path(freeze_case[4]['output_root']).exists()


def test_freeze_rejects_changed_data_payload(freeze_case):
    manifest=Path(freeze_case[4]['train_as_of_manifest']['path'])
    with (manifest.parent/'events.parquet').open('ab') as stream:
        stream.write(b'tampered')
    with pytest.raises(ValueError,match='checksum'):
        freeze(freeze_case)


def test_freeze_rejects_cutoff_mismatch_after_review(freeze_case):
    freeze_case[3]['cutoffs']['t_test']='2025-06-01T00:00:00Z'
    freeze_case[5]()
    with pytest.raises(ValueError,match='cutoff'):
        freeze(freeze_case)


def test_freeze_rejects_test_label_input_field(freeze_case):
    freeze_case[4]['test_labels']={'path':'must-not-open.json','sha256':'a'*64}
    freeze_case[5]()
    with pytest.raises(ValueError,match='fields'):
        freeze(freeze_case)


@pytest.mark.parametrize('failure',['window','parent_config','path_escape'])
def test_freeze_rejects_inconsistent_validation_publication(freeze_case,failure):
    recipe=freeze_case[4]
    path=Path(recipe['validation_manifest']['path'])
    publication=json.loads(path.read_text())
    if failure=='window':
        report_path=path.parent/'report.json'
        report=json.loads(report_path.read_text())
        report['window_end']='2025-09-01T00:00:00Z'
        report_path.write_text(json.dumps(report))
        publication['outputs']['report.json']=sha(report_path)
    elif failure=='parent_config':
        publication['config']['as_of_manifest']=recipe['test_as_of_manifest']['path']
    else:
        publication['outputs']['../outside']=sha(path.parent/'report.json')
    path.write_text(json.dumps(publication))
    recipe['validation_manifest']['sha256']=sha(path)
    freeze_case[5]()
    with pytest.raises(ValueError):
        freeze(freeze_case)


def test_freeze_does_not_overwrite_existing_or_partial_output(freeze_case):
    output=Path(freeze_case[4]['output_root'])/freeze_case[4]['freeze_id']
    output.mkdir(parents=True)
    sentinel=output/'sentinel'
    sentinel.write_text('keep')
    with pytest.raises(FileExistsError):
        freeze(freeze_case)
    assert sentinel.read_text()=='keep'


def test_freeze_manifest_is_last_and_failed_publication_is_not_complete(freeze_case,monkeypatch):
    output=Path(freeze_case[4]['output_root'])/freeze_case[4]['freeze_id']
    original=Path.open
    def interrupted(path,*args,**kwargs):
        if path==output/'manifest.json':
            raise OSError('synthetic interrupted publication')
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'open',interrupted)
    with pytest.raises(OSError,match='interrupted'):
        freeze(freeze_case)
    assert not (output/'manifest.json').exists()
    assert (output/'protocol.yaml').exists()


def test_freeze_cli_and_pending_real_config(freeze_case,project_root,capsys):
    from pers.cli import main
    with pytest.raises(SystemExit) as error:
        main(['freeze-data','--config',str(project_root/'configs/protocol.yaml')])
    assert error.value.code==2
    assert 'not ready' in capsys.readouterr().err
    assert main(['freeze-data','--config',str(freeze_case[1]),'--inputs',str(freeze_case[2])])==0
