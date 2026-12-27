"""Stacked re-ranker end to end on the four-user synthetic frozen dataset (fixture only, not results)."""
import json

import yaml

from pers.core.provenance import _digest
from tests.integration.test_time_bpr_difficulty import _ref, study  # noqa: F401


def test_stacked_ranker_reports_every_variant_without_test_labels(study, tmp_path, monkeypatch):  # noqa: F811
    from pers.experiments.analysis import stacked_ranker

    monkeypatch.setattr(study['runner'], '_check_reproduced', lambda *a: None)
    fusion = study['runner'].run_study(study['recipe']()) / 'manifest.json'
    published = yaml.safe_load(study['recipe']().read_text())['published']
    path = tmp_path / 'stacked.yaml'
    path.write_text(yaml.safe_dump(dict(
        schema_version='0.1', run_id='stacked', output_root=str(tmp_path / 'study'), published=published,
        baseline=_ref(fusion), earlier_cohort=None, pseudo_cutoff='2024-11-02T00:00:00Z', half_life=180,
        profile_size=20, neighbors=10, negatives=10, l2=0.01, lambdas=[0, 1], max_ndcg_loss=0.02,
        bootstrap_samples=50, seed=0)))
    output = stacked_ranker.run_study(path)
    summary = json.loads((output / 'summary.json').read_text(encoding='utf-8'))
    assert summary['test_labels_loaded'] is False
    assert set(summary['groups']['all']['ndcg']) == {*stacked_ranker.VARIANTS, 'bpr_only', 'full+λ',
                                                    *stacked_ranker.BASELINES}
    assert summary['lambda'] in (0, 1)
    assert set(summary['detail']['full']) == {'band', 'retried', 'new'}
    assert (output / 'report.md').is_file()
    assert json.loads((output / 'manifest.json').read_text(encoding='utf-8'))['outputs']['report.md'] == _digest(
        output / 'report.md')
