"""Fail-closed Validation feature adapter. Never read future label payloads."""
import hashlib
import json
from pathlib import Path
import re

import yaml

from pers.core.config import ProtocolConfig
from pers.core.contracts import SnapshotManifest, ValidationFeatures, require_text, utc_datetime
from pers.core.paths import config_root, is_archived_config, rebase_recorded
from pers.data.datasets import _exact_keys, _json, _path
from pers.core.provenance import _digest
from pers.data.freeze import _inputs, _reference, _review
from pers.recommendation.candidates import load_as_of


def _verified_validation(config_path):
    path = Path(config_path).resolve()
    if is_archived_config(path):
        raise ValueError('archived run config is not executable')
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(data, ('schema_version', 'stage', 'protocol_path', 'frozen_manifest'), 'Validation run config')
    if data['schema_version'] != '0.1':
        raise ValueError('unsupported run config version')
    if data['stage'] != 'validation':
        raise ValueError('Test stage requires G3/P10; only Validation is implemented here')
    root = config_root(path)
    protocol_path = _path(root, require_text(data['protocol_path'], 'protocol_path'))
    protocol = ProtocolConfig.from_path(protocol_path)
    protocol.require_main_experiment_ready()
    reference = data['frozen_manifest']
    _exact_keys(reference, ('path', 'sha256'), 'frozen manifest reference')
    require_text(reference['path'], 'frozen manifest path')
    if not isinstance(reference['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', reference['sha256']):
        raise ValueError('reviewed frozen manifest checksum required')
    frozen_path = _path(root, reference['path'])
    if frozen_path.name != 'manifest.json':
        raise ValueError('frozen dataset manifest required, not labels or unfiltered data')
    _, frozen = _reference(root, reference, {})
    if (frozen.get('status') != 'complete' or frozen.get('artifact_kind') != 'frozen_dataset_protocol'
            or frozen.get('research_gate') != 'PASS'):
        raise ValueError('completed reviewed frozen dataset required')
    expected = {'protocol.yaml', 'freeze-inputs.yaml', 'gate-review.json', 'g2-review.json',
                'cohort.json', 'study-policy.json'}
    if set(frozen.get('outputs', {})) != expected:
        raise ValueError('frozen metadata output fields mismatch')
    directory = frozen_path.parent
    for name, digest in frozen['outputs'].items():
        if _digest(directory / name) != digest:
            raise ValueError('frozen metadata checksum mismatch')
    protocol_hash = _digest(protocol_path)
    contract = SnapshotManifest.from_dict(frozen['contract'])
    cutoffs = {k: v.isoformat().replace('+00:00', 'Z') for k, v in protocol.cutoffs.items()}
    if (contract.config_hash != protocol_hash or _digest(directory/'protocol.yaml') != protocol_hash
            or frozen['protocol_version'] != protocol.protocol_version or frozen['cutoffs'] != cutoffs
            or frozen['gate_thresholds'] != dict(protocol.thresholds) or contract.cutoff != protocol.cutoffs['t_train']):
        raise ValueError('frozen protocol/version/cutoffs mismatch')
    source = frozen['source_context']
    _exact_keys(source, ('protocol_path', 'inputs_path', 'reference_root'), 'frozen source context')
    # The freeze may come from another checkout; compare repository-relative paths.
    recorded_root = require_text(source['reference_root'], 'frozen reference root')
    if rebase_recorded(source['protocol_path'], recorded_root, root) != protocol_path:
        raise ValueError('live protocol path does not match reviewed freeze')
    inputs_path = rebase_recorded(source['inputs_path'], recorded_root, root)
    inputs_hash = _digest(directory/'freeze-inputs.yaml')
    if _digest(inputs_path) != inputs_hash:
        raise ValueError('original freeze recipe checksum changed')
    recipe, recipe_root = _inputs(inputs_path)
    if contract.manifest_id != recipe['freeze_id']:
        raise ValueError('frozen manifest ID differs from reviewed recipe')
    if recipe_root != rebase_recorded(recorded_root, recorded_root, root):
        raise ValueError('frozen reference root mismatch')
    for kind, decision, ref, copy in (
            ('gate_review', 'PASS', protocol.gate_review_reference, 'gate-review.json'),
            ('g2_review', 'APPROVED', protocol.g2_review_reference, 'g2-review.json')):
        body = _review(_path(config_root(protocol_path), ref), kind, decision, protocol_hash, inputs_hash, {})
        if hashlib.sha256(body).hexdigest() != frozen['outputs'][copy]:
            raise ValueError('live review differs from frozen approval')
    if frozen['feature_inputs'] != {k: recipe[k] for k in ('train_as_of_manifest', 'test_as_of_manifest')}:
        raise ValueError('feature role differs from reviewed recipe')
    if frozen['evaluation_inputs'] != {'validation_manifest': recipe['validation_manifest']}:
        raise ValueError('evaluation role differs from reviewed recipe')
    if frozen['provenance_inputs'] != {k: recipe[k] for k in ('normalized_manifest', 'cohort', 'study_policy')}:
        raise ValueError('provenance role differs from reviewed recipe')
    seal = frozen['sealed_test_scope']
    _exact_keys(seal, ('cutoff', 'window_end', 'labels_loaded', 'label_audit_stage'), 'sealed Test scope')
    if seal['cutoff'] != cutoffs['t_test'] or seal['window_end'] != cutoffs['t_end'] or seal['labels_loaded'] is not False:
        raise ValueError('invalid sealed Test scope')
    for role, name in [('cohort', 'cohort.json'), ('study_policy', 'study-policy.json')]:
        if frozen['outputs'][name] != recipe[role]['sha256']:
            raise ValueError('frozen cohort/policy differs from reviewed recipe')
    cohort = json.loads((directory/'cohort.json').read_text(encoding='utf-8'))
    _exact_keys(cohort, ('schema_version', 'cohort_id', 'user_ids', 'selection_basis'), 'cohort')
    policy = json.loads((directory/'study-policy.json').read_text(encoding='utf-8'))
    _exact_keys(policy, ('schema_version', 'policy_id', 'rules'), 'study policy')
    versions = dict(contract.policy_versions)
    if (frozen['policy_versions'] != versions or versions.get('study') != policy['policy_id']
            or versions.get('protocol') != protocol.protocol_version):
        raise ValueError('frozen policy version mismatch')
    # Select only Train at the Validation cutoff. Do not open Test-cutoff views,
    # Validation artifacts, normalized history or the broad frozen inputs hash map.
    train_path, train_publication = _reference(recipe_root, recipe['train_as_of_manifest'], {})
    if utc_datetime(train_publication['cutoff'], 'train cutoff') != protocol.cutoffs['t_train']:
        raise ValueError('Validation features use wrong cutoff')
    if train_publication['input_manifest_sha256'] != recipe['normalized_manifest']['sha256']:
        raise ValueError('Train view normalized parent mismatch')
    view = load_as_of(train_path, include_events=False)
    if view.snapshot_id != contract.snapshot_id or view.view_id != frozen['split_ids']['train']:
        raise ValueError('Train snapshot/view mismatch')
    if any(versions.get(k) != v for k, v in view.policy_versions.items()):
        raise ValueError('Train policy mismatch')
    fingerprint = hashlib.sha256(_json(dict(protocol=protocol_hash,
        train=recipe['train_as_of_manifest']['sha256'], cohort=recipe['cohort']['sha256'],
        policy=recipe['study_policy']['sha256'])).encode()).hexdigest()
    features = ValidationFeatures(fingerprint, contract.manifest_id, protocol.protocol_version,
                                  view, tuple(cohort['user_ids']), versions)
    return features, recipe, recipe_root, frozen


def require_main_run_ready(config_path: Path) -> None:
    """Require actual frozen metadata/reviews as well as the live Gate declaration."""
    _verified_validation(config_path)


def load_validation_features(config_path: Path) -> ValidationFeatures:
    return _verified_validation(config_path)[0]
