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
