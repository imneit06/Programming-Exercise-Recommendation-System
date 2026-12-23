from datetime import datetime, timezone
import json

import pytest
import yaml

from pers.core.provenance import _digest
from pers.experiments.analysis.per_user_ac_audit import coverage, run
from pers.experiments.random_ac.preparation import prepare_views


def day(number):
    return datetime(2024, 8, number, tzinfo=timezone.utc)


def test_coverage_uses_first_eligible_ac_and_masks_all_held_out_pairs():
    catalog = ('a', 'b', 'c', 'd', 'e', 'f')
    users = ('u', 'v', 'empty')
    accepted = {
        ('u', 'a'): (day(1), day(5)),  # earlier non-train AC does not set ordering
        ('u', 'b'): (day(2), day(2)),
        ('u', 'c'): (day(5), day(5)),  # tie at boundary, ordered by problem ID
        ('u', 'd'): (day(4), None),
        ('u', 'e'): (day(6), None),  # auxiliary AC after the user boundary
        ('v', 'c'): (day(1), day(1)),
        ('v', 'f'): (day(6), day(6)),
    }
    reference = {('u', 'a'): 'test', ('u', 'b'): 'validation', ('u', 'c'): 'train',
                 ('v', 'c'): 'test', ('v', 'f'): 'train'}

    result = coverage(users, catalog, accepted, reference, day(7))

    assert result['pairs_by_split'] == {'train': 2, 'validation': 1, 'test': 2}
    assert result['users_with_both_holdouts'] == 1
    validation, test = (result['stages'][stage] for stage in ('validation', 'test'))
    assert validation['warm_label_pairs'] == 0  # label a, fit sees b and c
    assert validation['users_with_labels'] == 1
    assert validation['candidate_counts']['min'] == 4  # u: b and d known Accepted
    assert test['warm_label_pairs'] == 1  # label c is warm from other user v
    assert test['users_with_labels'] == 2
    assert test['candidate_counts']['min'] == 3  # u: a, b and d known Accepted
    assert test['labels_in_candidates'] == 2
    assert test['users_with_boundary_tie'] == 1
    assert test['auxiliary_ac_pairs_outside_observed_history'] == 1


def test_coverage_rejects_any_pair_universe_difference():
    with pytest.raises(ValueError, match='pair universe'):
        coverage(('u',), ('a', 'b'), {('u', 'a'): (day(1), day(1))},
                 {('u', 'b'): 'train'}, day(7))


def test_audit_uses_published_catalog_and_writes_only_aggregate_output(make_as_of, tmp_path):
    problems = [dict(problem_id=f'10/{index}', rating=1200, tags=['dp']) for index in 'ABCD']
    events = [('u', problem['problem_id'], 'OK', f'2024-08-0{day}', True)
              for day, problem in enumerate(reversed(problems), 1)]
    events.append(('u', '10/A', 'OK', '2024-09-01', True))
    source = make_as_of(events, problems, view_id='history')
    catalog = make_as_of([], problems[:3], view_id='catalog')
    reference = prepare_views(source, catalog, ['u', 'empty'], tmp_path / 'random', 'fixture-random', 42)
    (reference.parent / 'test-labels.json').unlink()
    (reference.parent / 'validation-labels.json').unlink()
    config_dir = tmp_path / 'configs'
    config_dir.mkdir()
    config = config_dir / 'audit.yaml'

    def ref(path):
        return dict(path=str(path), sha256=_digest(path))

    inputs = dict(schema_version='0.1', random_benchmark_manifest=ref(reference),
                  history_manifest=ref(source.views['events'].parent / 'manifest.json'),
                  output='output/audit/summary.json')
    config.write_text(yaml.safe_dump(inputs), encoding='utf-8')

    report_path = run(config)
    report_text = report_path.read_text(encoding='utf-8')
    report = json.loads(report_text)
    assert report['catalog_size'] == 3 and report['cohort_size'] == 2
    assert report['coverage']['pairs_by_split'] == {'train': 1, 'validation': 1, 'test': 1}
    assert report['coverage']['stages']['test']['labels_in_candidates'] == 1
    assert '10/A' not in report_text and '"empty"' not in report_text
    assert list(report_path.parent.iterdir()) == [report_path]
    with pytest.raises(ValueError, match='new file'):
        run(config)
