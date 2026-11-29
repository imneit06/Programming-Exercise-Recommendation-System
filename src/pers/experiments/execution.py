"""Guarded Validation dispatch; concrete models/evaluator belong to P07/P08."""
from pathlib import Path

from pers.core.provenance import _digest
from pers.data.run_inputs import load_validation_features


def execute_validation(config_path: Path, train_and_score, evaluator):
    """Exhaust the iterable of ranked records before evaluator-only future labels.

    This is a Python input contract, not filesystem access control for callbacks.
    """
    path = Path(config_path).resolve()
    config_hash = _digest(path)
    features = load_validation_features(path)
    rankings = list(train_and_score(features))
    if _digest(path) != config_hash:
        raise ValueError('run config changed during ranking')
    from pers.evaluation.run_inputs import load_validation_labels

    labels = load_validation_labels(path, expected_context_id=features.context_id)
    return evaluator(rankings, labels)
