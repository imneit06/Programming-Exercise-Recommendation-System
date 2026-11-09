"""Nested config folders must keep repository-relative paths and fixture fallbacks."""
from pathlib import Path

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
