"""Config moves preserve immutable recipes and reject unsafe aliases."""
import hashlib
import json

import pytest

from pers.core.paths import is_archived_config, rebase_recorded, resolve_path


def registry(root, source='configs/g2/run.yaml', target='configs/protocols/fixture/run.yaml', **changes):
    path = root / target
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b'schema_version: fixture\r\n')
    row = dict(source=source, target=target, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    row.update(changes)
    config = root / 'configs/config-relocations.json'
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(json.dumps(dict(schema_version='0.1', aliases=[row])), encoding='utf-8')
    return path


def test_old_config_references_and_foreign_manifest_paths_resolve_with_same_bytes(tmp_path):
    target = registry(tmp_path)
    assert resolve_path(tmp_path, 'configs/g2/run.yaml') == target
    assert rebase_recorded(r'C:\old\repo\configs\g2\run.yaml', r'C:\old\repo', tmp_path) == target
    assert resolve_path(tmp_path, 'configs/g2/run.yaml.extra') != target


def test_config_alias_checks_target_bytes(tmp_path):
    target = registry(tmp_path)
    target.write_bytes(b'changed')
    with pytest.raises(ValueError, match='checksum'):
        resolve_path(tmp_path, 'configs/g2/run.yaml')


@pytest.mark.parametrize('changes', [
    dict(source='../outside.yaml'), dict(target='data/private.yaml'),
    dict(source='configs/../secret.yaml'), dict(target='configs\\unsafe.yaml'),
    dict(source='configs/g2'), dict(sha256='invalid'),
    dict(source='configs/protocols/fixture/run.yaml'),
])
def test_config_alias_rejects_unsafe_or_ambiguous_rows(tmp_path, changes):
    registry(tmp_path, **changes)
    with pytest.raises(ValueError):
        resolve_path(tmp_path, 'configs/g2/run.yaml')


def test_config_alias_rejects_chains(tmp_path):
    registry(tmp_path)
    path = tmp_path / 'configs/config-relocations.json'
    data = json.loads(path.read_text())
    data['aliases'].append(dict(source=data['aliases'][0]['target'],
                              target='configs/protocols/fixture/next.yaml',
                              sha256='0' * 64))
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match='chained|cyclic'):
        resolve_path(tmp_path, 'configs/g2/run.yaml')


def test_archived_alias_remains_read_only(tmp_path):
    registry(tmp_path, target='configs/archive/g2/run.yaml')
    assert is_archived_config(tmp_path / 'configs/g2/run.yaml')


def test_existing_source_retains_normal_path_semantics(tmp_path):
    registry(tmp_path)
    source = tmp_path / 'configs/g2/run.yaml'
    source.parent.mkdir(parents=True)
    source.write_text('local fixture')
    assert resolve_path(tmp_path, source) == source


def test_moved_frozen_protocol_and_recipe_keep_validation_guard(freeze_case, tmp_path):
    """Move config files only; the frozen manifest/reviews must stay valid."""
    import yaml

    from pers.core.contracts import GateDecision
    from pers.data.freeze import freeze_protocol
    from pers.data.run_inputs import load_validation_features

    snapshot, protocol, inputs, _, recipe, _ = freeze_case
    old = tmp_path / 'configs/g2'
    old.mkdir(parents=True)
    protocol = protocol.rename(old / 'protocol.yaml')
    inputs = inputs.rename(old / 'inputs.yaml')
    freeze_protocol(snapshot, protocol, GateDecision('PASS', (), True), inputs_path=inputs)
    frozen = tmp_path / 'frozen' / recipe['freeze_id'] / 'manifest.json'
    frozen_bytes = frozen.read_bytes()
    run = old / 'run.yaml'
    run.write_text(yaml.safe_dump(dict(schema_version='0.1', stage='validation',
        protocol_path=str(protocol), frozen_manifest=dict(path=str(frozen),
        sha256=hashlib.sha256(frozen_bytes).hexdigest()))))
    before = load_validation_features(run)
    new = tmp_path / 'configs/protocols/fixture'
    new.mkdir(parents=True)
    rows = []
    for source in (protocol, inputs, run):
        target = new / source.name
        rows.append(dict(source=source.relative_to(tmp_path).as_posix(),
                         target=target.relative_to(tmp_path).as_posix(),
                         sha256=hashlib.sha256(source.read_bytes()).hexdigest()))
        source.rename(target)
    (tmp_path / 'configs/config-relocations.json').write_text(json.dumps(
        dict(schema_version='0.1', aliases=rows)))
    after = load_validation_features(new / 'run.yaml')
    assert after.context_id == before.context_id
    assert after.user_ids == before.user_ids
    assert frozen.read_bytes() == frozen_bytes
