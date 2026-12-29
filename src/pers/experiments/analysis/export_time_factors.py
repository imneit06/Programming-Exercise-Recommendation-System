"""Train the two time-aware models on the demo's scoring view and save their factors for the demo bundle.

Same trainers, configs, half life and seed as the post-hoc Temporal Test runs; nothing is tuned and no label is read.
Before anything is written, the new factors have to give the scores published in those runs' rankings.
"""
import argparse
from pathlib import Path

import numpy as np

from pers.core.paths import config_root, resolve_output, resolve_path
from pers.core.provenance import _digest
from pers.experiments.analysis.als_fusion_test import _runs
from pers.models.time_als import train_time_als
from pers.models.time_bpr import train_time_bpr
from pers.recommendation.candidates import load_as_of

HALF_LIFE, SEED, SCORE_TOLERANCE = 180, 0, 1e-5
EXPERIMENTS = 'configs/experiments'
TEST = 'output/cf5000/temporal/test'
DEFAULTS = dict(
    view='data/splits/cf5000/temporal/as-of-2025-07-01/manifest.json',
    bpr_config=f'{EXPERIMENTS}/cf5000/temporal/cf5000-bpr-fixed-v1/bpr.yaml',
    als_config=f'{EXPERIMENTS}/cf1000/temporal/cf1000-itemknn-als-v1/models.yaml',
    bpr_rankings=f'{TEST}/p10-cf5000-time-bpr-test-posthoc-v1/rankings-top50.json.gz',
    als_rankings=f'{TEST}/p10-cf5000-als-fusion-test-posthoc-v1/rankings-top50.json.gz',
    out='artifacts/demo-factors/cf5000-time-aware-v1')


def check_published(scorer, rankings: Path, run: str, source: str) -> int:
    """Compare warm-item scores with a published run; returns how many were compared."""
    rows = next((rows for name, rows in _runs(rankings) if name == run), None)
    if rows is None:
        raise ValueError(f'{run} not found in {rankings.name}')
    compared = 0
    for row in rows:
        published = {i['problem_id']: i['score'] for i in row['items'] if i['score_source'] == source}
        if not published or row['user_id'] not in scorer.user_index:
            continue
        found = scorer.score(row['user_id'], list(published))
        for problem, score in published.items():
            if found[problem][1] != source or abs(found[problem][0] - score) > SCORE_TOLERANCE:
                raise ValueError(f'{run}: scores differ from the published run; nothing written')
        compared += len(published)
    if not compared:
        raise ValueError(f'{run}: no published score to compare')
    return compared


def export(view_manifest, bpr_config, als_config, bpr_rankings, als_rankings, out: Path) -> dict[str, Path]:
    """Write <out>/<model>-seed-0-factors.npz for time_bpr and time_als; returns their paths."""
    if out.exists():
        raise ValueError(f'output already exists: {out}')
    view = load_as_of(view_manifest, include_events=False)
    scorers = {}
    for model, train, config, rankings, run, source in (
            ('time_als', train_time_als, als_config, als_rankings, f'time_als/seed-{SEED}', 'als'),
            ('time_bpr', train_time_bpr, bpr_config, bpr_rankings, f'decay_{HALF_LIFE}/seed-{SEED}', 'bpr')):
        print(f'{model}: training.', flush=True)
        scorers[model] = train(view, config, SEED, HALF_LIFE).scorer
        print(f'{model}: checking against {run}.', flush=True)
        print(f'{model}: {check_published(scorers[model], rankings, run, source)} published scores reproduced.', flush=True)
    out.mkdir(parents=True)  # not earlier: a failed training or check leaves nothing behind
    paths = {}
    for model, scorer in scorers.items():
        paths[model] = out / f'{model}-seed-{SEED}-factors.npz'
        np.savez_compressed(paths[model], user_factors=scorer.user_factors, item_factors=scorer.item_factors,
                            users=np.array(sorted(scorer.user_index, key=scorer.user_index.__getitem__)),
                            items=np.array(sorted(scorer.item_index, key=scorer.item_index.__getitem__)))
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    for name, default in DEFAULTS.items():
        parser.add_argument('--' + name.replace('_', '-'), default=default)
    args = parser.parse_args(argv)
    root = config_root(Path(args.als_config).resolve())
    inputs = [resolve_path(root, getattr(args, name)) for name in DEFAULTS if name != 'out']
    paths = export(*inputs, resolve_output(root, Path(args.out)))
    for model, path in paths.items():
        print(f'{model}: {path} sha256={_digest(path)}')


if __name__ == '__main__':
    main()
