"""Read a draft protocol without inventing cutoffs or granting Gate approval."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

import yaml

from pers.core.contracts import require_text, utc_datetime


@dataclass(frozen=True)
class ProtocolConfig:
    schema_version: str
    protocol_version: str | None
    state: str
    evaluation_mode: str
    gate_status: str
    gate_review_reference: str | None
    g2_review_reference: str | None
    cutoffs: Mapping[str, datetime | None]
    thresholds: Mapping[str, float | int | None]

    def __post_init__(self) -> None:
        require_text(self.schema_version, "schema_version")
        for name in ("protocol_version", "gate_review_reference", "g2_review_reference"):
            value = getattr(self, name)
            if value is not None:
                require_text(value, name)
        if self.state not in ("draft", "locked"):
            raise ValueError("state must be draft or locked")
        if self.evaluation_mode != "historical_temporal":
            raise ValueError("a different evaluation mode needs a reviewed protocol")
        if self.gate_status not in ("PENDING", "PASS", "REVIEW_REQUIRED"):
            raise ValueError("invalid gate status")
        if not isinstance(self.cutoffs, Mapping) or self.cutoffs.keys() != {"t_train", "t_test", "t_end"}:
            raise ValueError("cutoffs require t_train, t_test and t_end")
        dates = {key: utc_datetime(value, key) if value is not None else None for key, value in self.cutoffs.items()}
        if not isinstance(self.thresholds, Mapping) or self.thresholds.keys() != {"coverage_min", "candidates_per_user_min", "users_min", "practice_labels_min"}:
            raise ValueError("gate thresholds are missing or unknown")
        object.__setattr__(self, "cutoffs", MappingProxyType(dates))
        object.__setattr__(self, "thresholds", MappingProxyType(dict(self.thresholds)))

    @classmethod
    def from_path(cls, path: Path) -> "ProtocolConfig":
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("protocol config must be a mapping")
        required = {"schema_version", "protocol_version", "state", "evaluation_mode", "cutoffs", "gate", "g2_review_reference"}
        if data.keys() != required:
            raise ValueError("protocol config has missing or unknown fields")
        gate = data["gate"]
        if not isinstance(gate, dict) or gate.keys() != {"status", "review_reference", "thresholds"}:
            raise ValueError("gate requires status, review_reference and thresholds")
        return cls(
            schema_version=data["schema_version"],
            protocol_version=data["protocol_version"],
            state=data["state"],
            evaluation_mode=data["evaluation_mode"],
            gate_status=gate["status"],
            gate_review_reference=gate["review_reference"],
            g2_review_reference=data["g2_review_reference"],
            cutoffs=data["cutoffs"],
            thresholds=gate["thresholds"],
        )

    def require_main_experiment_ready(self) -> None:
        """Check a declaration, not scientific evidence: P05/P06 own Gate evaluation."""
        problems = []
        if self.state != "locked":
            problems.append("protocol is not locked")
        if self.gate_status != "PASS":
            problems.append("Gate is not PASS")
        for name in ("protocol_version", "gate_review_reference", "g2_review_reference"):
            try:
                require_text(getattr(self, name), name)
            except ValueError:
                problems.append(f"missing {name}")
        dates = [self.cutoffs[name] for name in ("t_train", "t_test", "t_end")]
        if any(date is None for date in dates):
            problems.append("cutoffs are unresolved")
        elif not dates[0] < dates[1] < dates[2]:
            problems.append("cutoffs are not chronological")
        coverage = self.thresholds["coverage_min"]
        if type(coverage) not in (int, float) or not 0 < coverage <= 1:
            problems.append("coverage_min is unresolved or invalid")
        for name in ("candidates_per_user_min", "users_min", "practice_labels_min"):
            value = self.thresholds[name]
            if type(value) is not int or value <= 0:
                problems.append(f"{name} is unresolved or invalid")
        if problems:
            raise ValueError("main experiment not ready: " + "; ".join(problems))
