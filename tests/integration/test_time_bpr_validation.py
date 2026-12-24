"""Time-aware BPR Validation runner on the four-user synthetic frozen dataset (fixture only, not results)."""
import json

import pytest
import yaml

from pers.core.paths import resolve_path
from pers.core.provenance import _digest


@pytest.fixture
def published(multi_validation_run, tmp_path, project_root):
    from pers.experiments.temporal.runner import run_validation

    run_config, _ = multi_validation_run
    base = project_root / 'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'
    data = yaml.safe_load(base.read_text())
    for key in ('profiles_config', 'content_config', 'bpr_config'):
        data[key]['path'] = str(resolve_path(project_root, data[key]['path']))
    data.pop('hybrid_config')
    data.update(models=['popularity', 'content', 'bpr'], run_config=str(run_config),
                output_root=str(tmp_path / 'published'), run_id='published-fixture', save_factors=True)
    path = tmp_path / 'experiments.yaml'
    path.write_text(yaml.safe_dump(data))
    return run_validation(path)


def recipe(tmp_path, published, stage, *, gate=None, min_ratio=0.0, name=None, **extra):
    path = tmp_path / f'{name or stage}.yaml'
    path.write_text(yaml.safe_dump(dict(
        schema_version='0.1', run_id=name or stage, output_root=str(tmp_path / 'study'),
        published=dict(path=str(published), sha256=_digest(published)), earlier_cohort=None, stage=stage,
        half_lives=[] if stage == 'control' else [180, 365], gate=None if gate is None else str(gate),
        min_ratio=min_ratio, bootstrap_samples=50, seed=0, **extra)))
    return path


def test_control_then_decay_reuse_the_published_protocol(published, tmp_path, monkeypatch):
    import pers.evaluation.run_inputs as label_inputs
    from pers.experiments.analysis import time_bpr_validation as study

    ranked = []
    real_recommend, real_labels = study.recommend_many, label_inputs.load_validation_labels
    monkeypatch.setattr(study, 'recommend_many',
                        lambda *a, **k: ranked.append(1) or real_recommend(*a, **k))

    def labels(*args, **kwargs):
        assert len(ranked) == 3  # every control seed is ranked before any label is opened
        return real_labels(*args, **kwargs)

    monkeypatch.setattr(label_inputs, 'load_validation_labels', labels)
    control = study.run_study(recipe(tmp_path, published, 'control'))
    monkeypatch.setattr(label_inputs, 'load_validation_labels', real_labels)

    summary = json.loads((control / 'summary.json').read_text())
    assert summary['test_labels_loaded'] is False
    assert summary['gate']['passed'] is True
    assert set(summary['groups']['all']['ndcg']) == {'control', 'bpr', 'popularity'}
    assert 0 <= summary['gate']['top10_overlap_control_vs_published'] <= 1

    treatment = study.run_study(recipe(tmp_path, published, 'treatment', gate=control / 'manifest.json'))
    summary = json.loads((treatment / 'summary.json').read_text())
    assert set(summary['groups']['all']['ndcg']) == {'decay_180', 'decay_365', 'recent_180', 'recent_365', 'control',
                                                    'bpr', 'popularity'}
    assert set(summary['go']) == {'group', 'beats_control', 'beats_bpr_by_5_percent', 'recall_and_hit_not_lower',
                                  'all_on_this_dataset'}
    rows = json.loads((treatment / 'per_user.json').read_text())
    assert set(rows['runs']) == {f'decay_{h}/seed-{s}' for h in (180, 365) for s in (0, 1, 2)} | {'recent_180',
                                                                                                'recent_365'}
    assert (treatment / 'report.md').is_file()


def test_treatment_refuses_to_run_without_a_passed_gate(published, tmp_path, monkeypatch):
    from pers.experiments.analysis import time_bpr_validation as study

    control = study.run_study(recipe(tmp_path, published, 'control', min_ratio=99.0))
    monkeypatch.setattr(study, 'execute_validation', lambda *a: pytest.fail('features loaded'))
    with pytest.raises(ValueError, match='gate'):
        study.run_study(recipe(tmp_path, published, 'treatment', gate=control / 'manifest.json'))
    with pytest.raises(ValueError, match='gate'):
        study.run_study(recipe(tmp_path, published, 'treatment', name='ungated'))


def test_extended_ranking_reports_top_50_and_keeps_the_same_top_10(published, tmp_path):
    from pers.experiments.analysis import time_bpr_validation as study

    control = study.run_study(recipe(tmp_path, published, 'control'))
    gate = control / 'manifest.json'
    plain = study.run_study(recipe(tmp_path, published, 'treatment', gate=gate))
    extended = study.run_study(recipe(tmp_path, published, 'treatment', gate=gate, name='top50', extended=True))
    assert json.loads((extended / 'rankings.json').read_text()) == json.loads((plain / 'rankings.json').read_text())
    summary = json.loads((extended / 'summary.json').read_text())
    assert set(summary['extended']) == {'decay_180', 'decay_365', 'recent_180', 'recent_365'}
    assert set(summary['extended']['decay_180']) == {'10', '20', '50'}
    assert summary['extended']['decay_180']['10']['macro_ndcg'] == pytest.approx(
        summary['groups']['all']['ndcg']['decay_180'])
    assert 'Top 10, 20, 50' in (extended / 'report.md').read_text(encoding='utf-8')
    assert json.loads((plain / 'summary.json').read_text())['extended'] is None
