"""Protect manifest provenance and unresolved protocol boundaries."""

import json
from datetime import datetime, timedelta, timezone

import pytest


def manifest_data():
    # Synthetic IDs and hash: never an actual dataset or Gate approval.
    return {
        "manifest_id": "synthetic-manifest",
        "schema_version": "0.1",
        "snapshot_id": "synthetic-snapshot",
        "cutoff": "2025-01-01T00:00:00Z",
        "policy_versions": {"temporal": "synthetic-v1"},
        "config_hash": "a" * 64,
        "code_revision": "synthetic-revision",
    }


def test_manifest_requires_versions_and_utc_cutoff():
    from pers.core.contracts import SnapshotManifest

    data = manifest_data()
    restored = SnapshotManifest.from_dict(json.loads(json.dumps(data)))
    assert restored.to_dict() == data
    assert restored.cutoff == datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert restored.config_hash == "a" * 64
    for field in ("schema_version", "cutoff", "policy_versions"):
        missing = {key: value for key, value in data.items() if key != field}
        with pytest.raises(ValueError, match=field):
            SnapshotManifest.from_dict(missing)


@pytest.mark.parametrize("field", ["manifest_id", "schema_version", "snapshot_id", "code_revision"])
def test_manifest_rejects_blank_provenance(field):
    from pers.core.contracts import SnapshotManifest

    with pytest.raises(ValueError, match=field):
        SnapshotManifest.from_dict({**manifest_data(), field: " "})


@pytest.mark.parametrize("cutoff", ["2025-01-01T00:00:00", "2025-01-01T00:00:00+07:00", "invalid"])
def test_manifest_rejects_non_utc_or_invalid_cutoff(cutoff):
    from pers.core.contracts import SnapshotManifest

    with pytest.raises(ValueError, match="cutoff"):
        SnapshotManifest.from_dict({**manifest_data(), "cutoff": cutoff})


@pytest.mark.parametrize("versions", [{}, {"temporal": ""}, {"": "v1"}, {"temporal": None}])
def test_manifest_rejects_missing_policy_versions(versions):
    from pers.core.contracts import SnapshotManifest

    with pytest.raises(ValueError, match="policy_versions"):
        SnapshotManifest.from_dict({**manifest_data(), "policy_versions": versions})


def test_manifest_rejects_future_label_fields():
    from pers.core.contracts import SnapshotManifest

    with pytest.raises(ValueError, match="labels"):
        SnapshotManifest.from_dict({**manifest_data(), "labels": ["future-problem"]})


def test_manifest_rejects_invalid_config_hash():
    from pers.core.contracts import SnapshotManifest

    with pytest.raises(ValueError, match="config_hash"):
        SnapshotManifest.from_dict({**manifest_data(), "config_hash": "not-a-sha256"})


def test_manifest_direct_construction_enforces_same_boundary():
    from pers.core.contracts import SnapshotManifest

    data = manifest_data()
    data["cutoff"] = datetime(2025, 1, 1, tzinfo=timezone(timedelta(hours=7)))
    with pytest.raises(ValueError, match="cutoff"):
        SnapshotManifest(**data)


def test_manifest_does_not_keep_mutable_policy_aliases():
    from pers.core.contracts import SnapshotManifest

    data = manifest_data()
    manifest = SnapshotManifest.from_dict(data)
    data["policy_versions"]["temporal"] = "future-policy"
    exported = manifest.to_dict()
    exported["policy_versions"]["temporal"] = "another-policy"
    assert manifest.to_dict()["policy_versions"] == {"temporal": "synthetic-v1"}


def test_initial_protocol_stays_pending_and_blocks_main_experiment(project_root):
    from pers.core.config import ProtocolConfig

    config = ProtocolConfig.from_path(project_root / "configs" / "protocol.yaml")
    assert config.gate_status == "PENDING"
    assert config.protocol_version is None
    assert all(value is None for value in config.cutoffs.values())
    assert all(value is None for value in config.thresholds.values())
    with pytest.raises(ValueError, match="not ready"):
        config.require_main_experiment_ready()


def test_pass_text_without_review_and_parameters_does_not_unlock_runs(tmp_path, project_root):
    import yaml
    from pers.core.config import ProtocolConfig

    source = project_root / "configs" / "protocol.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data["gate"]["status"] = "PASS"
    path = tmp_path / "unreviewed.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="not ready"):
        ProtocolConfig.from_path(path).require_main_experiment_ready()


@pytest.fixture
def declared_protocol(tmp_path, project_root):
    """A synthetic declaration, not evidence of scientific Gate approval."""
    import yaml

    source = project_root / "configs" / "protocol.yaml"
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data.update(protocol_version="synthetic-v1", state="locked", g2_review_reference="synthetic-review")
    data["cutoffs"] = {"t_train": "2024-01-01T00:00:00Z", "t_test": "2024-02-01T00:00:00Z", "t_end": "2024-03-01T00:00:00Z"}
    data["gate"] = {"status": "PASS", "review_reference": "synthetic-gate-review", "thresholds": {"coverage_min": 0.5, "candidates_per_user_min": 2, "users_min": 3, "practice_labels_min": 4}}
    path = tmp_path / "synthetic-protocol.yaml"
    return data, path


def test_complete_declaration_passes_config_check_not_scientific_gate(declared_protocol):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    ProtocolConfig.from_path(path).require_main_experiment_ready()


@pytest.mark.parametrize("missing", ["protocol_version", "g2_review_reference", "gate_review_reference", "t_train", "coverage_min", "users_min"])
def test_readiness_requires_each_declared_boundary(declared_protocol, missing):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    if missing == "gate_review_reference":
        data["gate"]["review_reference"] = None
    elif missing == "t_train":
        data["cutoffs"][missing] = None
    elif missing in ("coverage_min", "users_min"):
        data["gate"]["thresholds"][missing] = None
    else:
        data[missing] = None
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="not ready"):
        ProtocolConfig.from_path(path).require_main_experiment_ready()


@pytest.mark.parametrize("threshold", [True, -1, 0, 1.5])
def test_readiness_rejects_invalid_count_threshold(declared_protocol, threshold):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    data["gate"]["thresholds"]["users_min"] = threshold
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="users_min"):
        ProtocolConfig.from_path(path).require_main_experiment_ready()


def test_readiness_rejects_nonchronological_cutoffs(declared_protocol):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    data["cutoffs"]["t_test"] = data["cutoffs"]["t_train"]
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="chronological"):
        ProtocolConfig.from_path(path).require_main_experiment_ready()


@pytest.mark.parametrize("case", ["evaluation_mode", "gate_status", "naive_cutoff", "missing_cutoff"])
def test_direct_protocol_construction_enforces_temporal_boundaries(declared_protocol, case):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    values = dict(vars(ProtocolConfig.from_path(path)))
    if case == "naive_cutoff":
        values["cutoffs"] = {**values["cutoffs"], "t_train": datetime(2024, 1, 1)}
    elif case == "missing_cutoff":
        values["cutoffs"] = {"t_train": None}
    else:
        values[case] = "unexpected"
    with pytest.raises(ValueError):
        ProtocolConfig(**values)


def test_direct_protocol_construction_copies_mutable_inputs(declared_protocol):
    import yaml
    from pers.core.config import ProtocolConfig

    data, path = declared_protocol
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    values = dict(vars(ProtocolConfig.from_path(path)))
    cutoffs = dict(values["cutoffs"])
    thresholds = dict(values["thresholds"])
    config = ProtocolConfig(**{**values, "cutoffs": cutoffs, "thresholds": thresholds})
    cutoffs["t_train"] = None
    thresholds["users_min"] = None
    config.require_main_experiment_ready()
