"""Verified normalized inputs and raw-history coverage, without creating labels.

Merged inputs rely on the immutable merge audit for exact per-user submission
membership. Every normalized/raw parent and every output is checked again.
This reader grants neither temporal eligibility nor a research Gate.
"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path

from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import record_path, relocation_config
from pers.data.datasets import SCHEMAS, _path, _user


SINGLE_KIND = 'normalized_observations_not_as_of'
MERGED_KIND = 'merged_normalized_observations_not_as_of'


@dataclass
class NormalizedSources:
    publication: dict
    tables: dict
    source_manifests: tuple
    raw_manifests: tuple
    complete: dict
    observed_until: dict
    inputs: dict
    collection_observed_until: dict

    def require_complete_history_at_boundary(self, boundary):
        boundary=utc_datetime(boundary,'observation boundary')
        if any(uid not in self.collection_observed_until or self.collection_observed_until[uid]>boundary
               for uid in self.complete):
            raise ValueError('complete collected history exceeds observed collection boundary')

    def verify_unchanged(self):
        """Consumers must call again immediately before publishing outputs."""
        from pers.core.provenance import _digest
        for path, expected in self.inputs.items():
            if _digest(path) != expected:
                raise ValueError('normalized input changed: ' + str(path))


def read_normalized_sources(manifest, *, root, observed_through):
    """Read all provenance parents; successful request coverage is boundary-bound.

    User completeness denotes the collector's verified observed scope, never
    guaranteed platform history. Users without a successful request by the
    observation boundary remain in ``complete`` but absent from ``observed_until``.
    Paths/checksums stay private in the consumer manifest. No Parquet rows or
    future labels are exposed by this function; hashing is streamed from disk.
    """
    from pers.core.provenance import _digest
    root = Path(root).resolve()
    boundary = utc_datetime(observed_through, 'observed_through')
    path = _path(root, manifest)
    pins = {}

    def pin(file, expected=None):
        file = Path(file).resolve()
        actual = _digest(file)
        if expected is not None and actual != expected:
            raise ValueError('input checksum mismatch: ' + str(file))
        if file in pins and pins[file] != actual:
            raise ValueError('input changed while reading')
        pins[file] = actual
        return file

    def read(file, expected=None):
        file = pin(file, expected)
        body = json.loads(file.read_text(encoding='utf-8'))
        pin(file, pins[file])
        return body

    def outputs(directory, body, expected):
        if set(body.get('outputs', {})) != expected:
            raise ValueError('invalid normalized/audit output set')
        for name, digest in body['outputs'].items():
            pin(directory / name, digest)

    registry = relocation_config(root)
    if registry is not None:
        pin(registry)
    publication = read(path)
    contract = SnapshotManifest.from_dict(publication['contract'])
    kind = publication.get('artifact_kind')
    if publication.get('status') != 'complete' or kind not in {SINGLE_KIND, MERGED_KIND}:
        raise ValueError('completed normalized input required')
    if contract.policy_versions.get('evidence') != 'temporal-evidence-v1':
        raise ValueError('unsupported evidence policy')
    expected = {name + '.parquet' for name in SCHEMAS}
    outputs(path.parent, publication, expected | ({'quality.json'} if kind == SINGLE_KIND else set()))

    audit = summary = None
    if kind == MERGED_KIND:
        if (publication['policy'].get('merge') != 'exact-observation-union-v1'
                or contract.policy_versions.get('merge') != 'exact-observation-union-v1'):
            raise ValueError('unsupported merge policy')
        audit_path = _path(root, publication['audit_manifest'])
        audit = read(audit_path)
        staged = audit.get('staged_manifest') or {}
        if (audit.get('status') != 'complete' or audit.get('merge_status') != 'staged'
                or audit.get('artifact_kind') != 'multi_source_merge_audit'
                or _path(root, staged.get('path', '')) != path
                or staged.get('sha256') != pins[path]):
            raise ValueError('merge audit does not bind this staged manifest')
        outputs(audit_path.parent, audit, {'summary.json', 'per_user.json', 'report.md'})
        summary = read(audit_path.parent / 'summary.json', audit['outputs']['summary.json'])
        if summary.get('blockers') != []:
            raise ValueError('merge audit has blockers')
        refs = publication.get('source_snapshots')
        if not isinstance(refs, list) or len(refs) < 2:
            raise ValueError('multiple source snapshots required')
    else:
        refs = [dict(path=record_path(path, root), sha256=pins[path], snapshot_id=contract.snapshot_id)]

    parents, raw_paths, snapshot_ids, raw_ids = [], [], set(), set()
    audited_sources = set()
    complete, observed_until, collection_observed_until = {}, {}, {}
    metadata = publication['policy']['metadata_snapshots']
    for ref in refs:
        parent = _path(root, ref['path'])
        body = read(parent, ref['sha256'])
        source = SnapshotManifest.from_dict(body['contract'])
        if (parent in parents or source.snapshot_id in snapshot_ids
                or source.snapshot_id != ref['snapshot_id']):
            raise ValueError('duplicate or mismatching source snapshot')
        parents.append(parent)
        snapshot_ids.add(source.snapshot_id)
        if (body.get('status') != 'complete' or body.get('artifact_kind') != SINGLE_KIND
                or source.policy_versions.get('evidence') != 'temporal-evidence-v1'
                or source.policy_versions.get('normalization') != 'p03-v1'
                or body['policy']['metadata_snapshots'] != metadata):
            raise ValueError('incompatible normalized parent')
        outputs(parent.parent, body, expected | {'quality.json'})
        raw_ref = body['raw_sources'][0]
        raw_path = _path(root, raw_ref['path'])
        raw = read(raw_path, raw_ref['sha256'])
        if (raw_path in raw_paths or raw.get('manifest_id') in raw_ids
                or raw.get('manifest_id') != body['raw_manifest_id']
                or raw.get('status') != 'complete' or not raw.get('users')):
            raise ValueError('complete unique matching raw source required')
        raw_paths.append(raw_path)
        raw_ids.add(raw['manifest_id'])
        quality = read(parent.parent / 'quality.json', body['outputs']['quality.json'])
        audited_sources.update([parent, raw_path])
        audited_sources.update(parent.parent / name for name in body['outputs'])
        # Raw payloads are transitively bound through each verified parent.
        # The merge audit directly pins manifests/normalized outputs only.
        for raw_source in body['raw_sources'][1:]:
            pin(_path(root, raw_source['path']), raw_source['sha256'])
        if quality['users'] != len(raw['users']):
            raise ValueError('normalized/raw user count differs')
        for handle, user in raw['users'].items():
            uid = _user(handle)
            ids = user['observed_ids']
            if (user.get('status') != 'complete' or uid in complete
                    or not isinstance(ids, list)
                    or any(type(sid) is not int or sid <= 0 for sid in ids)
                    or len(set(ids)) != len(ids)):
                raise ValueError('incomplete, duplicate or invalid raw user history')
            complete[uid] = True
        for request in raw['requests']:
            if request['method'] == 'user.status' and request['outcome'] == 'ok':
                handle = request['params']['handle']
                if handle not in raw['users']:
                    raise ValueError('user.status request outside raw cohort')
                observed = utc_datetime(request['received_at'], 'received_at')
                uid = _user(handle)
                collection_observed_until[uid]=max(observed,collection_observed_until.get(uid,observed))
                if observed <= boundary:
                    observed_until[uid] = max(observed, observed_until.get(uid, observed))
        # Discard raw request arrays and submission-ID lists before next parent.
        del raw

    if audit is not None:
        if (summary.get('sources') != len(parents) or summary.get('users') != len(complete)
                or summary.get('expected_users') != len(complete)):
            raise ValueError('merge audit source/user count differs')
        audit_inputs = {_path(root, p): h for p, h in audit['inputs'].items()}
        # Bind every parent/output/raw manifest to the exact audit inputs.
        for file in audited_sources:
            if audit_inputs.get(file) != pins[file]:
                raise ValueError('source provenance differs from merge audit')
    result = NormalizedSources(publication,
        {name: path.parent / (name + '.parquet') for name in SCHEMAS},
        tuple(parents), tuple(raw_paths), complete, observed_until, pins, collection_observed_until)
    result.verify_unchanged()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--observed-through', required=True)
    args = parser.parse_args()
    result = read_normalized_sources(args.manifest, root=args.root, observed_through=args.observed_through)
    print(json.dumps(dict(status='verified', sources=len(result.source_manifests),
        raw_sources=len(result.raw_manifests), users=len(result.complete),
        users_with_request_by_boundary=len(result.observed_until), research_gate='PENDING',
        labels_loaded=False)))


if __name__ == '__main__':
    main()
