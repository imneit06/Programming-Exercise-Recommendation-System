"""Published manifests must stay valid when the checkout moves to another path."""
import json
from pathlib import Path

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
    from pers.core.execution import execute_validation
    path, *_ = validation_run
    def evaluate(rankings, labels):
        assert labels.labels[0].problem_ids == ('10/B',)
        return 'evaluated'
    assert execute_validation(path, lambda features: ['synthetic-ranking'], evaluate) == 'evaluated'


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

