"""Synthetic pipeline configs work from their new nested directories."""
from pathlib import Path

import yaml

from pers.data.datasets import prepare
from pers.data.temporal import prepare_as_of
from pers.evaluation.labels import run_development


def test_nested_normalization_resolves_relative_sources(inputs,tmp_path):
    config,_,_=inputs
    config['raw_manifest']=str(Path(config['raw_manifest']).relative_to(tmp_path))
    for source in config['metadata_snapshots']:
        source['path']=str(Path(source['path']).relative_to(tmp_path))
    config['output_root']='nested-processed'
    path=tmp_path/'configs/datasets/fixture.yaml'
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(config))
    prepare(path)
    assert (tmp_path/'nested-processed/fixture/manifest.json').is_file()


def test_nested_temporal_and_validation_keep_repository_root(case,tmp_path):
    _,add,make,*_=case
    add(2,problem='10/B')
    _,_,old=make()
    temporal=yaml.safe_load((tmp_path/'temporal.yaml').read_text())
    temporal['normalized_manifest']=str(Path(temporal['normalized_manifest']).relative_to(tmp_path))
    temporal.update(output_root='nested-asof',view_id='nested-train')
    path=tmp_path/'configs/g2/train.yaml'
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(temporal))
    view,_=prepare_as_of(path)
    config=yaml.safe_load(old.read_text())
    config.update(as_of_manifest='nested-asof/nested-train/manifest.json',
                  normalized_manifest=temporal['normalized_manifest'],output_root='nested-audit',run_id='nested')
    labels_path=path.with_name('validation.yaml')
    labels_path.write_text(yaml.safe_dump(config))
    report=run_development(labels_path)
    assert report['positive_pairs']==1
    assert view.views['events'].parent==tmp_path/'nested-asof/nested-train'
    assert (tmp_path/'nested-audit/nested/manifest.json').is_file()
