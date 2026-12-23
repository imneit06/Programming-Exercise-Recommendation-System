from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from pers.experiments.analysis.per_user_temporal_probe import run, summarize


def day(number):
    return datetime(2025, 6, number, tzinfo=timezone.utc)


def submission(number, problem=None, activity='PRACTICE', *, on=None, team=False):
    return dict(submission_id=number, version_id=str(number), problem_id=problem or f'p{number}',
                event_time=day(on or number).isoformat(), observed_time=day(30).isoformat(), attribution_verified=True,
                verdict='OK', participant_type=activity, is_team=team, ghost=False)


def test_counts_first_ac_and_uses_only_catalogs_available_by_personal_cutoff():
    rows = [submission(i) for i in range(1, 11)]
    rows[7] = submission(8, activity='CONTESTANT')
    rows.append(submission(11, 'p8'))  # later Practice AC does not turn into a positive
    rows.append(submission(12, on=30))  # global audit horizon is exclusive
    evidence = [(day(8), {'p9'}), (day(10), {'p10'})]

    report = summarize(('u', 'empty'), {'u': rows, 'empty': []}.__getitem__, evidence, day(30))

    assert report['users'] == {'eligible': 1, 'too_few_pairs': 1}
    assert report['cutoff_months'] == {'validation': {'2025-06': 1}, 'test_proxy': {'2025-06': 1}}
    assert report['stages']['train'] == {'pairs': 7}
    assert report['stages']['validation'] == {'pairs': 1, 'users_with_prior_view': 1}
    assert report['stages']['test_proxy'] == dict(pairs=2, users_with_prior_view=1,
        practice_first_ac_pairs=2, pairs_with_catalog_evidence=1, users_with_catalog_evidence=1,
        practice_pairs_without_catalog_evidence=1)


def test_tied_timestamps_are_kept_together_and_empty_partitions_reported():
    rows = [submission(i) for i in range(1, 8)]
    rows.extend(submission(i, on=8) for i in range(8, 11))

    report = summarize(('u',), lambda _: rows, [], day(30))

    assert report['users'] == {'empty_stage_due_to_ties': 1}
    assert report['stages']['test_proxy'] == {}


def test_missing_catalog_and_uncertain_histories_have_distinct_counts():
    rows = [submission(i) for i in range(1, 11)]
    rows[9] = submission(10, team=True)
    unknown = rows + [dict(submission(11), problem_id=None)]

    report = summarize(('u', 'unknown'), {'u': rows, 'unknown': unknown}.__getitem__,
                       [(day(11), {'p8', 'p9'})], day(30))

    assert report['users'] == {'eligible': 1, 'unresolved_problem_identity': 1}
    assert report['stages']['test_proxy'] == dict(pairs=2, users_without_prior_view=1,
        practice_first_ac_pairs=1, practice_pairs_without_prior_view=1)


def test_run_reads_frozen_validation_inputs_and_writes_only_aggregate_report(case, tmp_path):
    user, add, make, *_ = case
    for index, problem in enumerate('ABCDE', 1):
        add(index, f'10/{problem}', f'2025-06-0{index}T00:00:00Z')
    _, view, policy_path = make()
    policy = yaml.safe_load(policy_path.read_text(encoding='utf-8'))
    config_dir = tmp_path / 'configs'
    config_dir.mkdir()

    def ref(path):
        path = Path(path)
        return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest())

    cohort = tmp_path / 'cohort.json'
    cohort.write_text(json.dumps({'user_ids': [user]}), encoding='utf-8')
    protocol = config_dir / 'protocol.yaml'
    protocol.write_text(yaml.safe_dump(dict(state='locked', protocol_version='fixture', cutoffs=dict(
        t_train=view.cutoff.isoformat(), t_test=policy['window_end']))), encoding='utf-8')
    freeze = config_dir / 'freeze.yaml'
    freeze.write_text(yaml.safe_dump(dict(freeze_id='fixture', cohort=ref(cohort),
        normalized_manifest=ref(policy['normalized_manifest']),
        train_as_of_manifest=ref(policy['as_of_manifest']))), encoding='utf-8')
    config = config_dir / 'probe.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1', audit_kind='per-user-temporal-coverage-probe',
        protocol=str(protocol), freeze_inputs=str(freeze), validation_label_policy=str(policy_path),
        catalog_views=[ref(policy['as_of_manifest'])], output='output/probe.json')), encoding='utf-8')

    report_path = run(config)
    report_text = report_path.read_text(encoding='utf-8')
    report = json.loads(report_text)

    assert report['history_before'] == '2025-07-01T00:00:00+00:00'
    assert report['summary']['stages']['test_proxy']['pairs_with_catalog_evidence'] == 1
    assert user not in report_text and '10/E' not in report_text
    with pytest.raises(ValueError, match='new file'):
        run(config)

    config.write_text(config.read_text(encoding='utf-8').replace('output/probe.json', 'output/next.json'),
                      encoding='utf-8')
    policy_path.write_text(yaml.safe_dump({**policy, 'window_end': '2025-08-01T00:00:00Z'}), encoding='utf-8')
    with pytest.raises(ValueError, match='frozen Validation history'):
        run(config)
    assert not (tmp_path / 'output/next.json').exists()
