"""Malformed experiment configuration must fail before dataset loading."""
import pytest
import yaml

from pers.experiments.temporal.runner import _load_experiments


@pytest.mark.parametrize('seeds', [[[0], 1, 2], [{'seed': 0}, 1, 2]])
def test_unhashable_seeds_report_a_config_error(tmp_path, seeds):
    path = tmp_path / 'experiments.yaml'
    path.write_text(yaml.safe_dump(dict(
        schema_version='0.1', run_config='run.yaml', profiles_config={},
        content_config={}, bpr_config={}, seeds=seeds, run_id='fixture', output_root='out',
    )), encoding='utf-8')
    with pytest.raises(ValueError, match='seeds'):
        _load_experiments(path)
