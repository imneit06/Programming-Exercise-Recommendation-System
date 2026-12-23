"""Fixture-only verification of chronological preparation and baseline scoring."""

import json

import pytest
import yaml

from pers.core.provenance import _digest
from pers.experiments.analysis.per_user_ac_audit import run as run_audit
from pers.experiments.per_user_temporal.runner import BASELINES, prepare, run
from pers.experiments.random_ac.preparation import CHRONOLOGICAL_POLICY, load_labels, load_stage, prepare_views
from pers.recommendation.candidates import _read_view, load_as_of


@pytest.fixture
def benchmark(make_as_of, tmp_path, project_root):
    problems = [dict(problem_id=f'10/{index}', rating=1000 + index * 100, tags=['dp']) for index in range(12)]
    events = [('u', f'10/{index}', 'OK', f'2024-08-{index + 1:02d}', True) for index in range(9)]
    events += [('v', f'10/{index}', 'OK', f'2024-09-{index - 1:02d}', True) for index in range(2, 12)]
    events += [('u', '10/7', 'WRONG_ANSWER', '2024-07-01', True),
               ('u', '10/0', 'WRONG_ANSWER', '2024-09-10', True),
               ('u', '10/9', 'OK', '2024-09-01', False),
               ('u', '10/10', 'OK', '2024-08-01', False),
               ('u', '10/11', 'OK', '2024-08-01', True)]
    source = make_as_of(events, problems, view_id='history')
    catalog = make_as_of([], problems[:-1], view_id='catalog')
    reference = prepare_views(source, catalog, ['u', 'v', 'empty'], tmp_path / 'random', 'fixture-random', 42)
    config_dir = tmp_path / 'configs'
    config_dir.mkdir()

    def ref(path):
        return dict(path=str(path), sha256=_digest(path))

    history_ref = ref(source.views['events'].parent / 'manifest.json')
    audit_config = config_dir / 'audit.yaml'
    audit_config.write_text(yaml.safe_dump(dict(schema_version='0.1', random_benchmark_manifest=ref(reference),
        history_manifest=history_ref, output='output/audit.json')), encoding='utf-8')
    report = run_audit(audit_config)
    recipe = project_root / 'configs/experiments/cf1000/temporal'
    full = recipe / 'cf1000-four-methods-full-v1'
    config = config_dir / 'baseline.yaml'
    config.write_text(yaml.safe_dump(dict(schema_version='0.1', seed=0,
        dataset_root='data/benchmarks/chronological-fixture', output='output/baselines', audit=ref(report),
        random_benchmark_manifest=ref(reference), history_manifest=history_ref,
        catalog_manifest=ref(catalog.views['events'].parent / 'manifest.json'),
        profiles_config=ref(full / 'profiles.yaml'), content_config=ref(full / 'content.yaml'),
        bpr_config=ref(full / 'bpr.yaml'), additional_cf_config=ref(recipe / 'cf1000-itemknn-als-v1/models.yaml'))),
        encoding='utf-8')
    return config


def test_materialized_dataset_masks_user_history_and_matches_audit(benchmark):
    dataset = prepare(benchmark)
    for stage, expected_observed in (('validation', {'10/0', '10/1', '10/2', '10/3', '10/4', '10/5', '10/10'}),
                                     ('test', {'10/0', '10/1', '10/2', '10/3', '10/4', '10/5', '10/6', '10/7', '10/10'})):
        view, users, candidates = load_stage(dataset, stage, policy=CHRONOLOGICAL_POLICY)
        labels = load_labels(dataset, stage, candidates, policy=CHRONOLOGICAL_POLICY)
        assert users == ('u', 'v', 'empty')
        observed = [row for row in _read_view(view)['events'] if row['user_id'] == 'u']
        assert {row['problem_id'] for row in observed} == expected_observed
        assert not any(row['event_time'].startswith('2024-09') for row in observed)
        assert not set(labels[0].problem_ids) & expected_observed
        assert set(labels[0].problem_ids) <= set(candidates[0].problem_ids)
        with pytest.raises(ValueError, match='as-of'):
            load_as_of(view.views['events'].parent / 'manifest.json')
    with pytest.raises(ValueError, match='already exists'):
        prepare(benchmark)


def test_all_five_baselines_rank_before_labels_with_one_seed(benchmark, monkeypatch):
    import pers.experiments.random_ac.runner as shared_runner
    from pers.recommendation import service

    prepare(benchmark)
    ranked = []
    actual_rank = service.rank_offline
    actual_labels = shared_runner.load_labels

    def rank(bundle, *args, **kwargs):
        ranked.append(bundle.family)
        return actual_rank(bundle, *args, **kwargs)

    def labels(path, stage, candidates, **kwargs):
        assert ranked == list(BASELINES) * (1 if stage == 'validation' else 2)
        return actual_labels(path, stage, candidates, **kwargs)

    def invalid_hybrid(*args, **kwargs):
        pytest.fail('Hybrid was fitted in the baseline-only benchmark')

    monkeypatch.setattr(service, 'rank_offline', rank)
    monkeypatch.setattr(shared_runner, 'load_labels', labels)
    monkeypatch.setattr(shared_runner, 'train_hybrid', invalid_hybrid)
    report_path = run(benchmark)
    report = json.loads(report_path.read_text(encoding='utf-8'))
    assert report['executed_stages'] == ['validation', 'test']
    assert report['models'] == list(BASELINES) and report['model_seed'] == 0
    assert report['ks'] == [10, 20, 50] and report['heldout_labels_used_by_trainers'] is False
    for stage in report['executed_stages']:
        models = report['stages'][stage]['models']
        assert [(row['model'], row['seed']) for row in models] == [
            (name, 0 if name in ('bpr', 'als') else None) for name in BASELINES]
        assert (report_path.parent / stage / 'top-k-report.md').is_file()
    with pytest.raises(ValueError, match='already exists'):
        run(benchmark)
