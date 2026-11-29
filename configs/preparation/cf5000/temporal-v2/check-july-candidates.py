"""Count July candidates solely from the cutoff view and frozen 5,000-user cohort."""

from pathlib import Path
import json

import yaml

from pers.core.config import ProtocolConfig
from pers.core.provenance import _digest
from pers.recommendation.candidates import build_candidate_sets, load_as_of


def main():
    root = Path(__file__).resolve().parents[4]
    draft_path = Path(__file__).with_name('protocol-draft.yaml')
    draft = ProtocolConfig.from_path(draft_path)
    original = root/'configs/protocols/cf5000-historical-v1/freeze-inputs.yaml'
    old_recipe = yaml.safe_load(original.read_bytes())
    old_view = old_recipe['test_as_of_manifest']
    view_path = root/old_view['path']
    cohort_path = root/'data/frozen/cf5000-historical-v1/cohort.json'
    output = root/'output/preparation/cf5000/cf5000-historical-v2-july-candidates.json'
    if output.exists():
        raise FileExistsError(output)

    expected = {view_path: old_view['sha256'], cohort_path: old_recipe['cohort']['sha256'],
                draft_path: _digest(draft_path)}
    if any(_digest(path) != digest for path, digest in expected.items()):
        raise ValueError('July view, cohort or draft checksum mismatch')
    view = load_as_of(view_path, include_events=False)
    if view.cutoff != draft.cutoffs['t_test'] or view.observed_through < draft.cutoffs['t_end']:
        raise ValueError('July cutoff or observation boundary does not match the draft')
    users = json.loads(cohort_path.read_bytes())['user_ids']
    if len(users) != 5000 or len(set(users)) != len(users):
        raise ValueError('Expected the full frozen 5,000-user cohort')

    counts = []
    catalog_pairs = set()
    for row in build_candidate_sets(view, users):
        counts.append(len(row.problem_ids))
        catalog_pairs.add((row.counts['global_candidates'], row.counts['catalog']))
    if len(counts) != len(users) or len(catalog_pairs) != 1:
        raise ValueError('Inconsistent cutoff candidate counts')
    eligible, total = catalog_pairs.pop()
    if not total or any(_digest(path) != digest for path, digest in expected.items()):
        raise ValueError('Empty catalog or input changed during counting')

    result = dict(status='complete', view_id=view.view_id, cutoff=view.cutoff.isoformat(),
                  observed_through=view.observed_through.isoformat(), test_labels_loaded=False,
                  users=len(users), catalog_problems=total, globally_eligible_problems=eligible,
                  coverage=eligible/total, min_candidates_per_user=min(counts),
                  candidate_pairs=sum(counts),
                  thresholds_met=dict(coverage=eligible/total >= draft.thresholds['coverage_min'],
                                     candidates=min(counts) >= draft.thresholds['candidates_per_user_min']),
                  inputs={path.relative_to(root).as_posix(): digest for path, digest in expected.items()})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(output)


if __name__ == '__main__':
    main()
