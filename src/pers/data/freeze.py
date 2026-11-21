"""Publish immutable dataset/protocol metadata after explicit bound Gate/G2 reviews.

This command never grants approval, trains models or builds/opens Test labels.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess

import yaml

from pers.core.paths import config_root, record_path
from pers.core.config import ProtocolConfig
from pers.core.contracts import GateDecision, SnapshotManifest, require_text, utc_datetime
from pers.data.datasets import SCHEMAS, _exact_keys, _json, _path, _user
from pers.recommendation.candidates import load_as_of


def _digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def _inputs(path):
    if path is None:
        raise ValueError('freeze inputs config required: use --inputs')
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    roles = ('normalized_manifest', 'train_as_of_manifest', 'test_as_of_manifest',
             'validation_manifest', 'cohort', 'study_policy')
    _exact_keys(data, ('schema_version', 'freeze_id', 'output_root', *roles), 'freeze inputs')
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', str(data['freeze_id'])):
        raise ValueError('unsupported freeze inputs version or ID')
    require_text(data['output_root'], 'output_root')
    root = config_root(path)
    for role in roles:
        _exact_keys(data[role], ('path', 'sha256'), role)
        require_text(data[role]['path'], role + ' path')
        if not isinstance(data[role]['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', data[role]['sha256']):
            raise ValueError('invalid input checksum')
    return data, root


def _reference(root, reference, files):
    path = _path(root, reference['path'])
    if _digest(path) != reference['sha256']:
        raise ValueError('input checksum mismatch: ' + str(path))
    files[str(path)] = reference['sha256']
    return path, json.loads(path.read_text(encoding='utf-8'))


def _publication(path, data, kind, files):
    if data.get('status') != 'complete' or data.get('artifact_kind') != kind:
        raise ValueError('completed ' + kind + ' publication required')
    outputs = data.get('outputs')
    if not isinstance(outputs, dict) or not outputs:
        raise ValueError('publication outputs required')
    for name, expected in outputs.items():
        child = (path.parent / name).resolve()
        if not child.is_relative_to(path.parent.resolve()) or child == path.resolve():
            raise ValueError('output path escapes publication')
        if _digest(child) != expected:
            raise ValueError('publication output checksum mismatch: ' + name)
        files[str(child)] = expected


def _review(path, kind, decision, protocol_hash, inputs_hash, files):
    body = path.read_bytes()
    data = json.loads(body)
    _exact_keys(data, ('schema_version', 'kind', 'decision', 'reviewed_by', 'reviewed_at',
                       'protocol_sha256', 'freeze_inputs_sha256'), kind)
    if (data['schema_version'] != '0.1' or data['kind'] != kind or data['decision'] != decision
            or data['protocol_sha256'] != protocol_hash or data['freeze_inputs_sha256'] != inputs_hash):
        raise ValueError('final review is not approved or bound to these inputs')
    require_text(data['reviewed_by'], 'reviewed_by')
    reviewed = utc_datetime(data['reviewed_at'], 'reviewed_at')
    if reviewed > datetime.now(timezone.utc):
        raise ValueError('review timestamp is in the future')
    files[str(path)] = hashlib.sha256(body).hexdigest()
    return body


def freeze_protocol(snapshot: SnapshotManifest, config_path: Path, gate: GateDecision,
                    *, inputs_path: Path | None = None) -> SnapshotManifest:
    """Pin metadata/references only; never modify source files or approve a Gate."""
    if not isinstance(gate, GateDecision) or gate.status != 'PASS' or not gate.main_experiment_allowed:
        raise ValueError('reviewed Gate PASS required before freeze')
    config_path = Path(config_path).resolve()
    protocol_digest=_digest(config_path)
    if inputs_path is None:raise ValueError('freeze inputs config required: use --inputs')
    inputs_path=Path(inputs_path).resolve()
    recipe_digest=_digest(inputs_path)
    code_root=Path(__file__).resolve().parents[3]
    code_pins={p:_digest(p) for folder,pattern in [('src','*.py'),('tests','*.py'),('configs','*.yaml')]
        for p in (code_root/folder).rglob(pattern)}
    lock_digest=_digest(code_root/'uv.lock')
    protocol = ProtocolConfig.from_path(config_path)
    protocol.require_main_experiment_ready()
    data, root = _inputs(inputs_path)
    inputs_path = Path(inputs_path).resolve()
    output = _path(root, data['output_root']) / data['freeze_id']
    if output.exists():
        raise FileExistsError('freeze output already exists; including partial runs')
    files = {str(config_path): protocol_digest, str(inputs_path): recipe_digest}
    protocol_root = config_root(config_path)
    review_bytes = {}
    for kind, decision, reference in (
            ('gate_review', 'PASS', protocol.gate_review_reference),
            ('g2_review', 'APPROVED', protocol.g2_review_reference)):
        review_bytes[kind] = _review(_path(protocol_root, reference), kind, decision,
                                    files[str(config_path)], files[str(inputs_path)], files)
    refs = {role: _reference(root, data[role], files) for role in
            ('normalized_manifest', 'train_as_of_manifest', 'test_as_of_manifest',
             'validation_manifest', 'cohort', 'study_policy')}
    normalized_path, normalized = refs['normalized_manifest']
    merged=normalized.get('artifact_kind')=='merged_normalized_observations_not_as_of'
    verified=None
    if merged:
        from pers.data.sources import read_normalized_sources
        train_publication=refs['train_as_of_manifest'][1]
        verified=read_normalized_sources(normalized_path,root=root,observed_through=train_publication['observed_through'])
        verified.require_complete_history_at_boundary(train_publication['observed_through'])
        if verified.inputs[normalized_path]!=data['normalized_manifest']['sha256']:
            raise ValueError('merged manifest changed during freeze')
        files.update({str(p):h for p,h in verified.inputs.items()})
        users=set(verified.complete)
    else:
        _publication(normalized_path, normalized, 'normalized_observations_not_as_of', files)
    if set(normalized['outputs']) != {name + '.parquet' for name in SCHEMAS} | (set() if merged else {'quality.json'}):
        raise ValueError('normalized output set mismatch')
    if not isinstance(snapshot, SnapshotManifest) or SnapshotManifest.from_dict(normalized['contract']) != snapshot:
        raise ValueError('snapshot contract does not match normalized manifest')
    for source in normalized.get('raw_sources',[]):
        source_path = _path(root, source['path'])
        if _digest(source_path) != source['sha256']:
            raise ValueError('raw source checksum mismatch')
        files[str(source_path)] = source['sha256']
    # Normalization pins the RawManifest first, followed by compressed response/archive bytes.
    # Only the RawManifest is JSON metadata; other sources are hashed without interpreting history.
    if not merged:
        raw_path = _path(root, normalized['raw_sources'][0]['path'])
        raw = json.loads(raw_path.read_text(encoding='utf-8'))
        if raw.get('status') != 'complete' or raw.get('manifest_id') != normalized['raw_manifest_id']:
            raise ValueError('complete matching raw collection required')
        users = {_user(handle) for handle, info in raw['users'].items() if info['status'] == 'complete'}
    _, cohort = refs['cohort']
    _exact_keys(cohort, ('schema_version', 'cohort_id', 'user_ids', 'selection_basis'), 'cohort')
    if cohort['schema_version'] != '0.1' or not isinstance(cohort['user_ids'], list) or not cohort['user_ids']:
        raise ValueError('nonempty versioned cohort required')
    for user in cohort['user_ids']:
        require_text(user, 'cohort user')
    if len(set(cohort['user_ids'])) != len(cohort['user_ids']) or not set(cohort['user_ids']) <= users:
        raise ValueError('cohort users must be unique and complete in raw source')
    if merged and set(cohort['user_ids'])!=users:
        raise ValueError('merged cohort must retain every collected user; no future-label filtering')
    require_text(cohort['cohort_id'], 'cohort_id')
    require_text(cohort['selection_basis'], 'selection_basis')
    _, policy = refs['study_policy']
    _exact_keys(policy, ('schema_version', 'policy_id', 'rules'), 'study policy')
    if policy['schema_version'] != '0.1' or not isinstance(policy['rules'], dict) or not policy['rules']:
        raise ValueError('versioned study policy rules required')
    require_text(policy['policy_id'], 'study policy ID')
    views = {}
    versions = dict(snapshot.policy_versions)
    for role, cutoff in [('train_as_of_manifest', protocol.cutoffs['t_train']),
                         ('test_as_of_manifest', protocol.cutoffs['t_test'])]:
        path, publication = refs[role]
        view = load_as_of(path, include_events=False)
        for name, digest in publication['outputs'].items():
            files[str((path.parent / name).resolve())] = digest
        if view.cutoff != cutoff or view.snapshot_id != snapshot.snapshot_id:
            raise ValueError('as-of cutoff/snapshot mismatch')
        if publication['input_manifest_sha256'] != data['normalized_manifest']['sha256']:
            raise ValueError('as-of normalized parent checksum mismatch')
        if view.observed_through < protocol.cutoffs['t_end']:
            raise ValueError('observation boundary does not cover study window')
        for key, value in view.policy_versions.items():
            if key in versions and versions[key] != value:
                raise ValueError('inconsistent policy versions')
            versions[key] = value
        views[role] = view
    if views['train_as_of_manifest'].observed_through != views['test_as_of_manifest'].observed_through:
        raise ValueError('as-of observation boundaries must match')
    validation_path, validation = refs['validation_manifest']
    if validation.get('artifact_kind')=='validation_dual_relevance_preparation':
        from pers.evaluation.prepared import verify_prepared
        report=verify_prepared(validation_path,validation,cohort['user_ids'],views['train_as_of_manifest'],protocol.cutoffs['t_test'],files)
        thresholds=protocol.thresholds
        if (report['candidate_coverage'] is None or report['candidate_coverage']<thresholds['coverage_min']
                or min(report['candidate_counts_per_user'].values())<thresholds['candidates_per_user_min']
                or report['users_with_labels']<thresholds['users_min']
                or report['positive_pairs']<thresholds['practice_labels_min']):
            raise ValueError('prepared Validation does not meet reviewed quantitative thresholds')
    else:
        if merged:raise ValueError('merged freeze requires prepared dual Validation format')
        _publication(validation_path, validation, 'development_candidates_labels_audit', files)
        expected = {'report.json'} | {folder + '/' + user + '.json'
                                    for folder in ('candidates', 'labels') for user in cohort['user_ids']}
        if set(validation['outputs']) != expected:
            raise ValueError('Validation output/cohort mismatch')
        report = json.loads((validation_path.parent / 'report.json').read_text(encoding='utf-8'))
    if (utc_datetime(report['cutoff'], 'Validation cutoff') != protocol.cutoffs['t_train']
            or utc_datetime(report['window_end'], 'Validation end') != protocol.cutoffs['t_test']
            or utc_datetime(validation['config']['window_end'], 'Validation config end') != protocol.cutoffs['t_test']):
        raise ValueError('Validation cutoff/window mismatch')
    if report['view_id'] != views['train_as_of_manifest'].view_id or report['snapshot_id'] != snapshot.snapshot_id:
        raise ValueError('Validation source/view mismatch')
    if set(report['candidate_counts_per_user']) != set(cohort['user_ids']):
        raise ValueError('Validation cohort mismatch')
    validation_inputs = {_path(root, name): digest for name, digest in validation['inputs'].items()}
    for role in ('normalized_manifest', 'train_as_of_manifest'):
        parent = refs[role][0]
        if validation_inputs.get(parent) != data[role]['sha256']:
            raise ValueError('Validation parent checksum mismatch')
        config_key = 'as_of_manifest' if role == 'train_as_of_manifest' else role
        if _path(root, validation['config'][config_key]) != parent:
            raise ValueError('Validation parent config mismatch')
    versions.update(study=policy['policy_id'], protocol=protocol.protocol_version)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=code_root, capture_output=True, text=True)
    contract = SnapshotManifest(data['freeze_id'], '0.1', snapshot.snapshot_id,
        protocol.cutoffs['t_train'], versions, files[str(config_path)],
        revision.stdout.strip() if revision.returncode == 0 else 'unversioned-fixture')
    copies = {'protocol.yaml': config_path.read_bytes(), 'freeze-inputs.yaml': inputs_path.read_bytes(),
              'gate-review.json': review_bytes['gate_review'], 'g2-review.json': review_bytes['g2_review'],
              'cohort.json': refs['cohort'][0].read_bytes(), 'study-policy.json': refs['study_policy'][0].read_bytes()}
    # Check captured external files again before publication; no partial output on invalid inputs.
    for name, digest in files.items():
        if _digest(Path(name)) != digest:
            raise ValueError('input checksum changed during freeze')
    output.mkdir(parents=True, exist_ok=False)
    for name, body in copies.items():
        with (output / name).open('xb') as stream:
            stream.write(body)
    publication = dict(status='complete', artifact_kind='frozen_dataset_protocol',
        contract=contract.to_dict(), created_at=datetime.now(timezone.utc).isoformat(),
        source_context=dict(protocol_path=record_path(config_path, root), inputs_path=record_path(inputs_path, root),
                            reference_root=record_path(root, root)),
        protocol_version=protocol.protocol_version, policy_versions=versions,
        cutoffs={k: v.isoformat().replace('+00:00', 'Z') for k, v in protocol.cutoffs.items()},
        gate_thresholds=dict(protocol.thresholds), research_gate='PASS',
        split_ids={'train': views['train_as_of_manifest'].view_id,
                   'test_cutoff': views['test_as_of_manifest'].view_id},
        feature_inputs={k: data[k] for k in ('train_as_of_manifest', 'test_as_of_manifest')},
        evaluation_inputs={'validation_manifest': data['validation_manifest']},
        provenance_inputs={'normalized_manifest': data['normalized_manifest'], 'cohort': data['cohort'],
                           'study_policy': data['study_policy']},
        sealed_test_scope=dict(cutoff=protocol.cutoffs['t_test'].isoformat().replace('+00:00', 'Z'),
            window_end=protocol.cutoffs['t_end'].isoformat().replace('+00:00', 'Z'),
            labels_loaded=False, label_audit_stage='P10 after G3; no Test label path at freeze'),
        inputs={record_path(Path(name), root): digest for name, digest in files.items()}, outputs={name: _digest(output / name) for name in copies},
        code_revision=contract.code_revision,
        source_checksums={p.relative_to(code_root).as_posix():h for p,h in code_pins.items()},
        lockfile_sha256=lock_digest, runtime={'python': platform.python_version()},
        limitations=['Review records bind declared decisions; this is not an authentication service.',
                    'Unfiltered normalized history is provenance only, not a feature input.',
                    'Validation input guards are implemented; P07/P08 model consumers must use the guarded runner.'])
    if verified:
        publication['source_manifests']=[record_path(p,root) for p in verified.source_manifests]
        publication['raw_manifests']=[record_path(p,root) for p in verified.raw_manifests]
        publication['evaluation_format']='validation_dual_relevance_preparation'
    for file,h in {**{Path(p):v for p,v in files.items()},**code_pins,code_root/'uv.lock':lock_digest}.items():
        if _digest(file)!=h:raise ValueError('freeze input/source changed before publication')
    with (output / 'manifest.json').open('x', encoding='utf-8') as stream:
        stream.write(_json(publication) + '\n')
    return contract


def freeze_from_config(config_path: Path, inputs_path: Path | None = None) -> SnapshotManifest:
    protocol = ProtocolConfig.from_path(config_path)
    protocol.require_main_experiment_ready()
    data, root = _inputs(inputs_path)
    _, publication = _reference(root, data['normalized_manifest'], {})
    snapshot = SnapshotManifest.from_dict(publication['contract'])
    return freeze_protocol(snapshot, config_path, GateDecision(protocol.gate_status, (), True), inputs_path=inputs_path)
