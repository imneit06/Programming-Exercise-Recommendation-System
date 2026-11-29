"""Evaluator-only Validation labels. No Test stage or model training here."""
from dataclasses import dataclass, fields
import json
from pathlib import Path

from pers.core.contracts import LabelSet, utc_datetime
from pers.core.paths import rebase_recorded
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _publication, _reference
from pers.data.run_inputs import _verified_validation


@dataclass(frozen=True)
class ValidationLabels:
    context_id: str
    labels: tuple[LabelSet, ...]
    relevance: str = 'solved'


def load_validation_labels(config_path: Path, *, expected_context_id: str | None = None, relevance='solved') -> ValidationLabels:
    if relevance not in {'solved','attempted'}:raise ValueError('unsupported Validation relevance')
    features, recipe, root, frozen = _verified_validation(config_path)
    if expected_context_id is not None and features.context_id != expected_context_id:
        raise ValueError('feature context changed before evaluation')
    path, publication = _reference(root, recipe['validation_manifest'], {})
    end = utc_datetime(frozen['cutoffs']['t_test'], 'Validation end')
    prepared=publication.get('artifact_kind')=='validation_dual_relevance_preparation'
    if prepared:
        from pers.evaluation.prepared import verify_prepared, prepared_user
        report=verify_prepared(path,publication,features.user_ids,features.as_of,end,{})
    else:
        _publication(path, publication, 'development_candidates_labels_audit', {})
        expected = {'report.json'} | {folder+'/'+user+'.json' for folder in ('candidates', 'labels') for user in features.user_ids}
        if set(publication['outputs']) != expected:
            raise ValueError('Validation outputs/cohort mismatch')
        report = json.loads((path.parent/'report.json').read_text(encoding='utf-8'))
    if (utc_datetime(report['cutoff'], 'Validation cutoff') != features.as_of.cutoff
            or utc_datetime(report['window_end'], 'Validation end') != end
            or utc_datetime(publication['config']['window_end'], 'Validation config end') != end
            or report['view_id'] != features.as_of.view_id or report['snapshot_id'] != features.as_of.snapshot_id
            or set(report['candidate_counts_per_user']) != set(features.user_ids)):
        raise ValueError('Validation cutoff/source/cohort mismatch')
    # Publication input keys are absolute paths from the checkout that built them.
    recorded_root = frozen['source_context']['reference_root']
    inputs = {rebase_recorded(name, recorded_root, root): digest for name, digest in publication['inputs'].items()}
    for role, key in [('train_as_of_manifest', 'as_of_manifest'), ('normalized_manifest', 'normalized_manifest')]:
        parent = _path(root, recipe[role]['path'])
        if (inputs.get(parent) != recipe[role]['sha256']
                or _path(root, publication['config'][key]) != parent):
            raise ValueError('Validation parent mismatch')
    labels = []
    for user in features.user_ids:
        if prepared:
            _,solved,attempted=prepared_user(path.parent,user,features.as_of,end)
            label=solved if relevance=='solved' else attempted
        else:
            data = json.loads((path.parent/'labels'/(user+'.json')).read_text(encoding='utf-8'))
            _exact_keys(data, tuple(f.name for f in fields(LabelSet)), 'Validation label set')
            label = LabelSet(**data)
        if label.user_id != user or label.cutoff != features.as_of.cutoff or label.window_end != end:
            raise ValueError('Validation label user/window mismatch')
        labels.append(label)
    if not prepared and relevance=='attempted':
        # Compatibility bridge for the frozen 1,000-user dataset. This function
        # is evaluator-only; the shared dual loader also replays Solved labels.
        from pers.experiments.temporal.dual_evaluation import load_relevances
        from pers.data.datasets import _json, _sha
        from pers.core.provenance import _digest
        pins={}
        branches,_,_=load_relevances(config_path,features,recipe,root,frozen,pins)
        if any(_digest(p)!=digest for p,digest in pins.items()):
            raise ValueError('legacy Attempted input changed during evaluation')
        labels=[LabelSet(_sha(_json([label.candidate_set_id,end.isoformat(),
                    branches['attempted'][label.user_id],branches['attempted_sensitivity'][label.user_id]]).encode()),
                label.candidate_set_id,label.user_id,label.cutoff,label.window_end,
                branches['attempted'][label.user_id],branches['attempted_sensitivity'][label.user_id],{})
                for label in labels]
    return ValidationLabels(features.context_id, tuple(labels),relevance)
