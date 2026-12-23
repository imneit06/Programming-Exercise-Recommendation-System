"""Nested config folders must keep repository-relative paths and fixture fallbacks."""
from pathlib import Path


def test_review_packet_yaml_resolves_from_checkout_root(tmp_path):
    from pers.core.paths import config_root
    (tmp_path/'AGENTS.md').write_text('synthetic project instructions')
    (tmp_path/'pyproject.toml').write_text('[project]\nname="fixture"\nversion="0.0.0"\n')
    path=tmp_path/'artifacts/reviews/candidate/protocol.yaml'
    path.parent.mkdir(parents=True);path.write_text('fixture')
    assert config_root(path)==tmp_path

import pytest
import yaml


@pytest.mark.parametrize('relative',['configs/g2/train.yaml','configs/archive/smoke/pilot.yaml'])
def test_nested_config_root_is_repository(tmp_path,relative):
    from pers.core.paths import config_root
    path=tmp_path/relative
    path.parent.mkdir(parents=True)
    path.write_text('fixture')
    assert config_root(path)==tmp_path


def test_config_outside_configs_preserves_containing_directory(tmp_path):
    from pers.core.paths import config_root
    assert config_root(tmp_path/'fixture.yaml')==tmp_path


def test_nested_collector_keeps_repo_relative_output(tmp_path,project_root):
    from pers.data.ingestion import PilotConfig
    source=yaml.safe_load((project_root/'configs/archive/smoke/pilot.yaml').read_text())
    path=tmp_path/'configs/archive/smoke/pilot.yaml'
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(source))
    assert PilotConfig.from_path(path).output_root==tmp_path/'data/raw'


def test_cli_does_not_execute_archived_run_config(project_root,monkeypatch,capsys):
    from pers.cli import main
    from pers.data import ingestion
    def forbidden(*args,**kwargs):
        raise AssertionError('must not execute archived collector')
    monkeypatch.setattr(ingestion,'collect',forbidden)
    with pytest.raises(SystemExit) as error:
        main(['collect','--config',str(project_root/'configs/archive/smoke/pilot.yaml')])
    assert error.value.code==2
    assert 'archived' in capsys.readouterr().err


FOREIGN_ROOT=r'C:\Users\teammate\CODE\Programming-Exercise-Recommendation-System'


@pytest.mark.parametrize('relative',['configs/protocol.yaml','data/splits/view/manifest.json'])
def test_recorded_path_under_foreign_root_maps_to_current_checkout(tmp_path,relative):
    from pers.core.paths import rebase_recorded
    recorded=FOREIGN_ROOT+'\\'+relative.replace('/','\\')
    assert rebase_recorded(recorded,FOREIGN_ROOT,tmp_path)==(tmp_path/relative).resolve()


def test_recorded_root_itself_maps_to_current_root(tmp_path):
    from pers.core.paths import rebase_recorded
    assert rebase_recorded(FOREIGN_ROOT,FOREIGN_ROOT,tmp_path)==tmp_path.resolve()


@pytest.mark.parametrize('recorded',[FOREIGN_ROOT+r'-copy\configs\protocol.yaml',
                                     FOREIGN_ROOT+r'\..\outside\protocol.yaml',
                                     r'D:\elsewhere\configs\protocol.yaml'])
def test_recorded_path_outside_foreign_root_is_not_rebased(tmp_path,recorded):
    from pers.core.paths import rebase_recorded
    assert not rebase_recorded(recorded,FOREIGN_ROOT,tmp_path).is_relative_to(tmp_path.resolve())


def test_recorded_path_under_current_root_is_unchanged(tmp_path):
    from pers.core.paths import rebase_recorded
    assert rebase_recorded(str(tmp_path/'configs/protocol.yaml'),str(tmp_path),tmp_path)==(tmp_path/'configs/protocol.yaml').resolve()


def test_new_publications_record_posix_repository_relative_paths(tmp_path):
    from pers.core.paths import record_path
    assert record_path(tmp_path/'data'/'frozen'/'manifest.json',tmp_path)=='data/frozen/manifest.json'
    assert record_path(tmp_path,tmp_path)=='.'
    outside=tmp_path.parent/'elsewhere.yaml'
    assert record_path(outside,tmp_path)==str(outside.resolve())


def test_relative_recorded_path_resolves_in_current_checkout(tmp_path):
    from pers.core.paths import rebase_recorded
    assert rebase_recorded('configs/protocol.yaml','.',tmp_path)==(tmp_path/'configs/protocol.yaml').resolve()
    assert rebase_recorded('.','.',tmp_path)==tmp_path.resolve()


@pytest.mark.parametrize('source,target', [
    ('artifacts/runs/fixture-run', 'output/validation/baselines/fixture-run'),
    ('output/data-preparation/fixture-run', 'output/data-preparation/cf5000/fixture-run'),
    ('output/data-preparation/cf5000/fixture', 'output/preparation/cf5000/fixture'),
    ('output/validation/cf1000/analyses/fixture', 'output/cf1000/temporal/validation/analyses/fixture'),
    ('output/benchmarks/random/cf5000/fixture-test', 'output/cf5000/random-ac/test/fixture-test'),
    ('output/validation/bpr-fixed/fixture-run', 'output/validation/cf5000/bpr-v1'),
    ('data/processed/fixture-normalized', 'data/processed/cf1000/normalized-v1'),
    ('data/processed/fixture-asof', 'data/splits/cf5000/temporal/as-of-2025-05-01')])
def test_artifact_move_resolves_legacy_config_without_changing_data_registry(tmp_path, source, target):
    import json
    from pers.core.paths import resolve_path, rebase_recorded
    registry = relocation_registry(tmp_path)
    before = registry.read_bytes()
    (tmp_path/'configs/artifact-relocations.json').write_text(json.dumps(dict(
        schema_version='0.1', aliases=[dict(source=source, target=target)])))
    manifest = tmp_path/target/'manifest.json'
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"fixture": true}')
    assert resolve_path(tmp_path, source+'/manifest.json') == manifest
    assert rebase_recorded(FOREIGN_ROOT+'\\'+source.replace('/', '\\')+'\\manifest.json',
                           FOREIGN_ROOT, tmp_path) == manifest
    assert registry.read_bytes() == before
    assert resolve_path(tmp_path, manifest) == manifest


@pytest.mark.parametrize('source,target', [
    ('configs/private', 'output/validation/baselines/fixture'),
    ('artifacts/runs/fixture', '../outside'),
    ('artifacts/runs/fixture', 'data/raw/fixture'),
    ('output/data-preparation/fixture', 'output/validation/cf5000/fixture'),
    ('output/validation/fixture', 'output/data-preparation/cf5000/fixture'),
    ('output/benchmarks/random/cf5000/fixture', 'output/cf5000/temporal/validation/runs/fixture'),
    ('output/benchmarks/random/cf5000/fixture', 'output/cf1000/random-ac/test/fixture'),
    ('data/processed/fixture', 'data/raw/cf1000/fixture'),
    ('data/splits/fixture', 'data/splits/cf1000/../escape'),
    ('artifacts/runs/fixture', 'output/validation/../escape')])
def test_artifact_relocations_reject_other_scopes(tmp_path, source, target):
    import json
    from pers.core.paths import resolve_path
    (tmp_path/'configs').mkdir()
    (tmp_path/'configs/artifact-relocations.json').write_text(json.dumps(dict(
        schema_version='0.1', aliases=[dict(source=source, target=target)])))
    with pytest.raises(ValueError):
        resolve_path(tmp_path, 'artifacts/runs/fixture/manifest.json')


@pytest.mark.parametrize('legacy,stage,destination', [
    ('output/benchmarks/random/cf5000/run-test', 'test', 'output/cf5000/random-ac/test/run-test'),
    ('output/cf5000/random-ac/run-test', 'test', 'output/cf5000/random-ac/test/run-test'),
    ('output/benchmarks/random/cf5000/run-validation', 'validation', 'output/cf5000/random-ac/validation/run-validation'),
    ('output/benchmarks/random/cf1000/run', 'combined', 'output/cf1000/random-ac/combined/run'),
    ('output/validation/cf1000/main-models/run', None, 'output/cf1000/temporal/validation/runs/run'),
    ('output/data-preparation/run', None, 'output/preparation/cf5000/run'),
    ('custom/run-test', 'test', 'custom/run-test'),
])
def test_output_routes_new_runs_and_finds_existing_destination(tmp_path, legacy, stage, destination):
    from pers.core.paths import resolve_output
    expected = tmp_path/destination
    assert resolve_output(tmp_path, legacy, random_stage=stage) == expected
    expected.mkdir(parents=True)
    assert resolve_output(tmp_path, legacy, random_stage=stage).is_dir()


def relocation_registry(tmp_path, aliases=None):
    import json
    path=tmp_path/'configs/path-relocations.json'
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(dict(schema_version='0.1',aliases=aliases or [dict(
        source='data/external/fixture',target='data/raw/fixture')])))
    return path


def test_missing_legacy_path_maps_to_raw_for_relative_and_rebased_records(tmp_path):
    from pers.data.datasets import _path
    from pers.core.paths import rebase_recorded
    relocation_registry(tmp_path)
    target=tmp_path/'data/raw/fixture/manifest.json'
    target.parent.mkdir(parents=True)
    target.write_text('immutable fixture')
    legacy='data/external/fixture/manifest.json'
    assert _path(tmp_path,legacy)==target
    assert _path(tmp_path,str(tmp_path/legacy))==target
    assert rebase_recorded(legacy,'.',tmp_path)==target
    assert rebase_recorded(FOREIGN_ROOT+'\\'+legacy.replace('/','\\'),FOREIGN_ROOT,tmp_path)==target
    assert not (tmp_path/'data/external').exists()


def test_relocation_does_not_match_neighbor_prefix_or_other_repository(tmp_path):
    from pers.data.datasets import _path
    relocation_registry(tmp_path)
    assert _path(tmp_path,'data/external/fixture-copy/file')==tmp_path/'data/external/fixture-copy/file'
    outside=tmp_path.parent/'unrelated/data/external/fixture/file'
    assert _path(tmp_path,str(outside))==outside.resolve()


@pytest.mark.parametrize('source,target',[
    ('../outside','data/raw/fixture'),('data/external/fixture','../outside'),
    ('data/external/fixture','C:/outside'),('/absolute','data/raw/fixture'),
    ('data/external/fixture','data/external/fixture')])
def test_unsafe_relocations_fail_closed(tmp_path,source,target):
    from pers.data.datasets import _path
    relocation_registry(tmp_path,[dict(source=source,target=target)])
    with pytest.raises(ValueError):_path(tmp_path,'data/external/fixture/file')


def test_alias_targets_cannot_contain_another_legacy_source(tmp_path):
    from pers.data.datasets import _path
    relocation_registry(tmp_path,[dict(source='data/legacy',target='data/raw'),
        dict(source='data/raw/nested',target='data/new')])
    with pytest.raises(ValueError,match='chained'):_path(tmp_path,'data/legacy/nested/file')


def test_relocated_missing_child_resolution_is_idempotent(tmp_path):
    from pers.core.paths import resolve_path, record_path
    relocation_registry(tmp_path)
    result=resolve_path(tmp_path,'data/external/fixture/missing.json')
    assert resolve_path(tmp_path,result)==result
    assert record_path(result,tmp_path)=='data/raw/fixture/missing.json'


def test_relocation_validation_reuses_unchanged_registry_and_detects_edits(tmp_path, monkeypatch):
    from pers.core import paths

    registry = relocation_registry(tmp_path)
    original = paths._artifact_aliases
    validations = []

    def count_validation(*args):
        validations.append(True)
        return original(*args)

    monkeypatch.setattr(paths, '_artifact_aliases', count_validation)
    for name in ('one.json', 'two.json'):
        assert paths.resolve_path(tmp_path, f'data/external/fixture/{name}') == tmp_path/'data/raw/fixture'/name
    assert len(validations) == 1
    registry.write_text(registry.read_text().replace('data/raw/fixture', 'data/new/fixture'))
    assert paths.resolve_path(tmp_path, 'data/external/fixture/one.json') == tmp_path/'data/new/fixture/one.json'
    assert len(validations) == 2


@pytest.mark.parametrize('module,class_name,stage,run_id', [
    ('pers.experiments.analysis.proficiency_band', '_Run', 'profiles', 'fixture'),
    ('pers.experiments.selection.hybrid', '_Session', 'hybrid', 'fixture')])
def test_relocated_stage_still_refuses_published_output(tmp_path,module,class_name,stage,run_id):
    import importlib
    import json
    relocation_registry(tmp_path)
    old=f'output/validation/group/{run_id}-{stage}'
    new=f'output/validation/cf1000/group/{run_id}-{stage}'
    (tmp_path/new).mkdir(parents=True)
    (tmp_path/'configs/artifact-relocations.json').write_text(json.dumps(dict(
        schema_version='0.1',aliases=[dict(source=old,target=new)])))
    cls=getattr(importlib.import_module(module),class_name)
    instance=cls.__new__(cls)
    instance.root=tmp_path
    instance.base=tmp_path/'output/validation/group'
    instance.data=dict(run_id=run_id)
    with pytest.raises(ValueError,match='already exists'):
        instance.start(stage)
    assert not (tmp_path/old).exists()


def test_relocated_selection_stops_before_loading_or_training_inputs(tmp_path):
    import json
    from pers.experiments.selection.bpr import GRID_ID, run_selection
    relocation_registry(tmp_path)
    old='output/validation/bpr-selection/fixture'
    new='output/validation/cf1000/bpr-selection/fixture'
    (tmp_path/new).mkdir(parents=True)
    (tmp_path/'configs/artifact-relocations.json').write_text(json.dumps(dict(
        schema_version='0.1',aliases=[dict(source=old,target=new)])))
    path=tmp_path/'configs/selection.yaml'
    path.write_text(yaml.safe_dump(dict(schema_version='0.1', grid_id=GRID_ID,
        run_id='fixture',output_root='output/validation/bpr-selection',
        experiments_config={},reuse_manifest={})))
    with pytest.raises(ValueError,match='output already exists'):
        run_selection(path)
    assert not (tmp_path/old).exists()


def test_relocated_preparation_refuses_existing_candidate_and_label_bundle(tmp_path,monkeypatch):
    import json
    from pers.evaluation import validation_preparation
    relocation_registry(tmp_path)
    old='output/data-preparation/fixture'
    new='output/data-preparation/cf5000/fixture'
    (tmp_path/new).mkdir(parents=True)
    (tmp_path/'configs/artifact-relocations.json').write_text(json.dumps(dict(
        schema_version='0.1',aliases=[dict(source=old,target=new)])))
    path=tmp_path/'configs/preparation.yaml'
    path.write_text('synthetic fixture')
    monkeypatch.setattr(validation_preparation,'_config',lambda path: (
        dict(output_root='output/data-preparation',run_id='fixture'),tmp_path))
    with pytest.raises(FileExistsError,match='already exists'):
        validation_preparation.prepare_validation(path)
    assert not (tmp_path/old).exists()
