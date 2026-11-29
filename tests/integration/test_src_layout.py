"""Module moves retain import boundaries, entry points and source provenance."""
import subprocess
import sys

import pytest


def isolated(code):
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_new_experiment_packages_do_not_eagerly_import_runners_or_labels():
    isolated('''
import sys
import pers.experiments
import pers.experiments.temporal
import pers.experiments.random_ac
import pers.experiments.selection
import pers.experiments.analysis
assert 'pers.experiments.temporal.runner' not in sys.modules
assert not any(n.startswith('pers.evaluation') for n in sys.modules)
''')


def test_from_package_submodule_import_and_unknown_attribute_stay_lazy():
    isolated('''
import sys
from pers.experiments import temporal, common, random_ac, selection, analysis
import pers.experiments as package
assert not hasattr(package, 'unknown_attribute')
assert 'pers.experiments.temporal.runner' not in sys.modules
assert not any(n.startswith('pers.evaluation') for n in sys.modules)
''')


def test_all_models_including_hybrid_stay_outside_evaluator_branch():
    isolated('''
import sys
import pers.models.hybrid
import pers.models.itemknn
import pers.models.als
import pers.recommendation.service
assert not any(n.startswith('pers.evaluation') for n in sys.modules)
assert not any(n.startswith('pers.experiments') for n in sys.modules)
''')


def test_data_helpers_do_not_load_experiment_runners():
    isolated('''
import sys
import pers.core.provenance
import pers.data.merge
import pers.data.g2_candidate
assert 'pers.experiments.temporal.runner' not in sys.modules
assert 'pers.experiments' not in sys.modules
''')


def test_source_inventory_covers_whole_package(project_root):
    from pers.core.provenance import source_root, source_files
    assert source_root() == project_root
    files = set(source_files())
    assert project_root / 'src/pers/models/bpr.py' in files
    assert project_root / 'src/pers/experiments/random_ac/runner.py' in files
    assert project_root / 'src/pers/core/provenance.py' in files


def test_source_reuse_checks_legacy_paths_instead_of_skipping_them():
    from pers.core.provenance import require_matching_sources
    with pytest.raises(ValueError, match='source.*review'):
        require_matching_sources({'src/pers/experiments.py': 'old-bytes'},
                                 {'src/pers/experiments/temporal/runner.py': 'new-bytes'})


def test_matching_source_subset_remains_reusable():
    from pers.core.provenance import require_matching_sources
    require_matching_sources({'models/bpr.py': 'same'},
                             {'models/bpr.py': 'same', 'core/provenance.py': 'extra'})


@pytest.mark.parametrize('module', [
    'pers.experiments.selection.bpr',
    'pers.experiments.selection.hybrid',
    'pers.experiments.analysis.bpr_diagnostics',
    'pers.experiments.analysis.proficiency_band',
    'pers.experiments.analysis.cohorts',
    'pers.experiments.analysis.catalog_audit',
    'pers.experiments.temporal.dual_evaluation',
    'pers.experiments.random_ac.runner',
    'pers.evaluation.validation_preparation',
])
def test_canonical_cli_help_runs_without_loading_data(module):
    result = subprocess.run([sys.executable, '-B', '-m', module, '--help'],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert '--help' in result.stdout
