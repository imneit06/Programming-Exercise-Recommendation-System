"""Exercise grouped public imports without coupling candidates to future labels."""
import subprocess
import sys


def test_grouped_imports_keep_candidate_branch_independent():
    code = """
import sys
from pers.core.config import ProtocolConfig
from pers.core.contracts import AsOfDataset, CandidateSet, LabelSet
from pers.data.ingestion import Collector
from pers.data.datasets import prepare
from pers.data.temporal import prepare_as_of
from pers.recommendation.candidates import build_candidates
assert 'pers.evaluation.labels' not in sys.modules
from pers.evaluation.labels import build_labels
from pers.evaluation.pilot import summarize_events
assert summarize_events([], ['empty'], {})['per_user']['empty']['attempted_problems'] == 0
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_profiles_do_not_load_labels_or_run_inputs():
    code = """
import sys
import pers.profiles
assert 'pers.evaluation' not in sys.modules
assert 'pers.evaluation.labels' not in sys.modules
assert 'pers.evaluation.run_inputs' not in sys.modules
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_metrics_do_not_load_labels_or_run_inputs():
    code = """
import sys
import pers.evaluation.metrics
assert 'pers.evaluation.labels' not in sys.modules
assert 'pers.evaluation.run_inputs' not in sys.modules
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_models_and_service_do_not_load_evaluation_or_run_inputs():
    code = """
import sys
import pers.models.base
import pers.models.popularity
import pers.models.content
import pers.models.bpr
import pers.recommendation.service
loaded = [name for name in sys.modules if name.startswith('pers.')]
assert not [name for name in loaded if name.startswith('pers.evaluation')], loaded
assert not [name for name in loaded if 'labels' in name or 'run_inputs' in name], loaded
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_experiments_runner_loads_labels_only_when_the_guarded_runner_executes():
    code = """
import sys
import pers.experiments.temporal.runner
assert 'pers.evaluation.metrics' in sys.modules  # the evaluator callback lives here
assert 'pers.evaluation.labels' not in sys.modules
assert 'pers.evaluation.run_inputs' not in sys.modules
"""
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
