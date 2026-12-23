"""Published manifests must stay valid when the checkout moves to another path."""
import json
from pathlib import Path

import pytest
import yaml


COPIED_CONFIG_FIELDS = {'config', 'policy', 'feature_inputs', 'evaluation_inputs', 'provenance_inputs'}


def _absolute_root_mentions(root):
    """Return code-generated manifest fields that record the absolute checkout root.

    Fields in COPIED_CONFIG_FIELDS are verbatim copies of user-authored configs or
    recipes; fixtures write those with absolute paths, repository configs do not.
    """
    markers = {str(root), str(root.resolve())}
    found = []
    def walk(value, where):
        if isinstance(value, dict):
            for key, item in value.items():
                if where.endswith('.json') and key in COPIED_CONFIG_FIELDS:
                    continue
                walk(key, where + '<key>')
                walk(item, where + '.' + str(key))
        elif isinstance(value, list):
            for item in value:
                walk(item, where + '[]')
        elif isinstance(value, str) and any(marker in value for marker in markers):
            found.append(where)
    for path in sorted(root.rglob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        # Synthetic input/review files written by fixtures are not pipeline publications.
        if isinstance(data, dict) and data.get('status') == 'complete' and 'artifact_kind' in data:
            walk(data, str(path.relative_to(root)))
    return found


def test_pipeline_publications_record_repository_relative_paths(validation_run, tmp_path):
    path, *_ = validation_run
    found = _absolute_root_mentions(tmp_path)
    assert found == [], '\n'.join(found)
    frozen = json.loads((validation_run[3] / 'manifest.json').read_text(encoding='utf-8'))
    assert frozen['source_context'] == {'protocol_path': 'protocol.yaml',
                                        'inputs_path': 'freeze-inputs.yaml', 'reference_root': '.'}


def test_relative_publications_still_pass_validation_guards(validation_run):
    from pers.experiments.execution import execute_validation
    path, *_ = validation_run
    def evaluate(rankings, labels):
        assert labels.labels[0].problem_ids == ('10/B',)
        return 'evaluated'
    assert execute_validation(path, lambda features: ['synthetic-ranking'], evaluate) == 'evaluated'


@pytest.mark.parametrize('stage', ['normalize', 'as-of'])
def test_data_publication_refuses_to_recreate_relocated_directory(inputs, tmp_path, stage):
    from pers.data.datasets import prepare
    from pers.data.temporal import prepare_as_of

    config, _, save = inputs
    output_root = tmp_path / 'data' / 'processed'
    config['output_root'] = str(output_root)
    policy = save()
    build = prepare
    publication = output_root / config['snapshot_id']
    if stage == 'as-of':
        prepare(policy)
        policy = tmp_path / 'temporal.yaml'
        policy.write_text(yaml.safe_dump(dict(schema_version='0.1', policy_id='temporal-evidence-v1',
            normalized_manifest=str(publication / 'manifest.json'), output_root=str(output_root),
            view_id='fixture-view', cutoff='2025-01-01T00:00:00Z', observed_through='2026-01-03T00:00:00Z')))
        build = prepare_as_of
        publication = output_root / 'fixture-view'

    build(policy)
    relocated = tmp_path / 'data' / 'processed' / 'cf1000' / publication.name
    relocated.parent.mkdir(parents=True)
    publication.rename(relocated)
    registry = tmp_path / 'configs' / 'artifact-relocations.json'
    registry.parent.mkdir()
    registry.write_text(json.dumps(dict(schema_version='0.1', aliases=[dict(
        source=publication.relative_to(tmp_path).as_posix(), target=relocated.relative_to(tmp_path).as_posix())])))

    with pytest.raises(FileExistsError, match='already exists'):
        build(policy)
    assert not publication.exists()


def test_relocated_raw_keeps_normalized_label_reader_working_without_junction(inputs,tmp_path):
    import shutil
    from pers.data.datasets import prepare, _user
    from pers.data.temporal import prepare_as_of
    from pers.recommendation.candidates import build_candidate_sets
    from pers.evaluation.labels import build_labels
    from pers.core.contracts import utc_datetime
    config,_,save=inputs
    normalization=save()
    old=tmp_path/'data/external/fixture'
    old.parent.mkdir(parents=True)
    shutil.move(str(tmp_path/'raw'),str(old))
    config['raw_manifest']='data/external/fixture/manifest.json'
    normalization.write_text(yaml.safe_dump(config))
    registry=tmp_path/'configs/path-relocations.json'
    registry.parent.mkdir()
    registry.write_text(json.dumps(dict(schema_version='0.1',aliases=[dict(
        source='data/external/fixture',target='data/raw/fixture')])))
    snapshot=prepare(normalization)
    manifest=Path(config['output_root'])/config['snapshot_id']/'manifest.json'
    from pers.core.provenance import _digest
    assert json.loads(manifest.read_text())['source_checksums']['configs/path-relocations.json']==_digest(registry)
    asof=tmp_path/'temporal.yaml'
    asof.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        normalized_manifest=str(manifest),output_root=str(tmp_path/'views'),view_id='relocation-view',
        cutoff='2025-01-01T00:00:00Z',observed_through='2026-01-03T00:00:00Z')))
    view,_=prepare_as_of(asof)
    candidate=next(iter(build_candidate_sets(view,[_user('Alice')])))
    policy=tmp_path/'labels.yaml'
    policy.write_text(yaml.safe_dump(dict(schema_version='0.1',policy_id='temporal-evidence-v1',
        as_of_manifest=str(tmp_path/'views/relocation-view/manifest.json'),normalized_manifest=str(manifest),
        window_end='2025-03-01T00:00:00Z',output_root=str(tmp_path/'audits'),run_id='label-relocation')))
    end=utc_datetime('2025-03-01T00:00:00Z','end')
    expected=build_labels(snapshot,view.cutoff,end,candidate,policy)
    new=tmp_path/'data/raw/fixture'
    new.parent.mkdir(parents=True)
    old.rename(new)
    assert not old.exists()
    assert build_labels(snapshot,view.cutoff,end,candidate,policy)==expected


def test_pilot_review_records_repository_relative_paths(tmp_path, case):
    from pers.evaluation.labels import run_development
    from pers.evaluation.pilot import analyze_pilot, check_gate
    _, add, make, *_ = case
    add(when='2024-12-01T00:00:00Z')
    snapshot, _, p04 = make()
    report = run_development(p04)
    p04config = yaml.safe_load(p04.read_text())
    protocol = dict(schema_version='0.1', protocol_version=None, state='draft',
        evaluation_mode='historical_temporal', cutoffs=dict(t_train=None, t_test=None, t_end=None),
        gate=dict(status='PENDING', review_reference=None, thresholds=dict(coverage_min=None,
            candidates_per_user_min=None, users_min=None, practice_labels_min=None)),
        g2_review_reference=None)
    protocol_path = tmp_path / 'protocol.yaml'
    protocol_path.write_text(yaml.safe_dump(protocol))
    config = dict(schema_version='0.1', purpose='smoke_development_review',
        p04_manifest=str(Path(p04config['output_root']) / report['run_id'] / 'manifest.json'),
        protocol_path=str(protocol_path), output_root=str(tmp_path / 'pilot'), run_id='pilot-fixture',
        gate_review=None)
    path = tmp_path / 'pilot-analysis.yaml'
    path.write_text(yaml.safe_dump(config))
    pilot = analyze_pilot(snapshot, path)
    assert check_gate(pilot, path).status == 'PENDING'
    found = _absolute_root_mentions(tmp_path)
    assert found == [], '\n'.join(found)

