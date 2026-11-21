"""Two-stage P09 analysis: select estimator before inspecting the Gap curve.

profiles: cutoff-only grid/coverage/sensitivity and evaluator-only rating reference;
band: explicitly reviewed estimator, then Validation relevance and fixed CF lists.
Both publish new immutable runs. Neither trains BPR, opens Test, or approves G3.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import re

import duckdb
import numpy as np
import yaml

from pers.core.contracts import RankedItem, RankedList, require_text, utc_datetime
from pers.core.execution import execute_validation
from pers.core.paths import config_root, rebase_recorded, record_path
from pers.data.datasets import _exact_keys, _path
from pers.data.freeze import _digest, _publication
from pers.data.run_inputs import load_validation_features
from pers.data.temporal import _query_rows
from pers.evaluation.metrics import K, _load_band, evaluate
from pers.evaluation.proficiency import (aggregate_curve, correlation, distribution, estimator_grid,
    leave_one_out, load_rating_reference, propose_band, user_curve)
from pers.experiments import _environment, _jsonable, _reference, _report_summary
from pers.profiles import _load_estimator, _window_start, build_profiles, effective_proficiency
from pers.recommendation.candidates import _read_view, build_candidate_sets


def estimator_id(point):
    return f"q{round(point['quantile'] * 10):02d}-{point['window']}-n{point['min_evidence']}"


def _write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(_jsonable(value), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def _gzip_write(path, value):
    with gzip.open(path, 'xt', encoding='utf-8') as stream:
        json.dump(_jsonable(value), stream, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


class _Run:
    def __init__(self, path):
        self.path = Path(path).resolve()
        data = yaml.safe_load(self.path.read_text(encoding='utf-8'))
        _exact_keys(data, ('schema_version', 'run_id', 'output_root', 'run_config',
                          'reference_profiles', 'ranking_manifest', 'decision_policy'), 'analysis config')
        policy = data['decision_policy']
        _exact_keys(policy, ('status', 'review_reference', 'spearman_epsilon', 'band_peak_fraction'), 'decision policy')
        if policy['status'] != 'approved':
            raise ValueError('decision thresholds require review before analysis; no data loaded')
        require_text(policy['review_reference'], 'decision review_reference')
        for name, low, high in [('spearman_epsilon', 0, 2), ('band_peak_fraction', 0, 1)]:
            v = policy[name]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not low <= v <= high:
                raise ValueError(f'invalid {name}')
        if policy['band_peak_fraction'] == 0:
            raise ValueError('band_peak_fraction must be positive')
        if data['schema_version'] != '0.1' or not isinstance(data['run_id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', data['run_id']):
            raise ValueError('invalid analysis version/run ID')
        self.root = config_root(self.path)
        require_text(data['output_root'], 'output_root')
        self.base = _path(self.root, data['output_root'])
        if not self.base.resolve().is_relative_to(self.root):
            raise ValueError('analysis output must stay inside workspace')
        self.refs = {name: _reference(self.root, data[name], name) for name in ('run_config', 'reference_profiles')}
        if data['ranking_manifest'] is not None:
            self.refs['ranking_manifest'] = _reference(self.root, data['ranking_manifest'], 'ranking_manifest')
        self.pinned = {self.path: _digest(self.path), **{p: h for p, h in self.refs.values()}}
        self.source_root = Path(__file__).resolve().parents[2]
        names = ('proficiency_analysis.py', 'evaluation/proficiency.py', 'profiles.py', 'evaluation/metrics.py',
                 'core/contracts.py', 'core/paths.py', 'core/execution.py', 'data/run_inputs.py',
                 'evaluation/run_inputs.py', 'data/freeze.py', 'data/datasets.py',
                 'recommendation/candidates.py', 'data/temporal.py', 'experiments.py')
        self.sources = {f'src/pers/{name}': _digest(self.source_root / 'src/pers' / name) for name in names}
        self.pinned.update({self.source_root / name: h for name, h in self.sources.items()})
        self.data = data
        self.verify()

    def verify(self):
        if any(_digest(p) != h for p, h in self.pinned.items()):
            raise ValueError('analysis input/source checksum changed')

    def start(self, stage):
        self.target = _path(self.root, self.base / (self.data['run_id'] + '-' + stage))
        if self.target.exists():
            raise ValueError('analysis output already exists; use a new run ID')
        self.started = datetime.now(timezone.utc)
        self.environment = _environment(self.source_root)
        self.target.mkdir(parents=True)
        (self.target / 'configs').mkdir()
        _write(self.target / 'run-plan.json', dict(status='planned', stage=stage, config=self.data,
            started_at=self.started.isoformat(), source_sha256=self.sources, environment=self.environment,
            note='Only manifest.json proves completion; partial output is retained, never overwritten.'))

    def config(self, cid, estimator, band):
        path = self.target / 'configs' / (cid + '.yaml')
        path.write_text(yaml.safe_dump(dict(schema_version='0.1', estimator=estimator,
            challenge_band=dict(delta_low=band[0], delta_high=band[1])), sort_keys=False), encoding='utf-8')
        self.pinned[path] = _digest(path)
        return path

    def publish(self, features, stage):
        self.verify()
        outputs = {p.relative_to(self.target).as_posix(): _digest(p) for p in sorted(self.target.rglob('*')) if p.is_file()}
        manifest = dict(schema_version='0.1', artifact_kind='proficiency_band_analysis', status='complete',
            analysis_stage=stage, stage='validation', run_id=self.data['run_id'], context_id=features.context_id,
            snapshot_id=features.as_of.snapshot_id, view_id=features.as_of.view_id, cutoff=features.as_of.cutoff,
            freeze_id=features.freeze_id, policy_versions=features.policy_versions, users=len(features.user_ids),
            configs=16 if stage == 'profiles' else 1, validation_labels_loaded=stage == 'band',
            test_labels_loaded=False, future_labels_used_by_trainers=False, g3_locked=False,
            started_at=self.started.isoformat(), finished_at=datetime.now(timezone.utc).isoformat(),
            environment=self.environment, source_sha256=self.sources, decision_policy=self.data['decision_policy'],
            inputs={record_path(p, self.root): h for p, h in self.pinned.items()}, outputs=outputs)
        _write(self.target / 'manifest.json', manifest)
        return self.target / 'manifest.json'


def candidate_gaps(profile, ids, catalog):
    cache = {}
    gaps = np.full(len(ids), np.nan)
    uncertain = np.zeros(len(ids), dtype=bool)
    for i, pid in enumerate(ids):
        item = catalog[pid]
        tags = tuple(item.get('tags') or ())
        if tags not in cache:
            cache[tags] = effective_proficiency(profile, tags)
        p, flag = cache[tags]
        if item['rating'] is not None and p is not None:
            gaps[i] = item['rating'] - p
            uncertain[i] = flag
    return gaps, uncertain


def band_counts(gaps, low, high):
    known = np.isfinite(gaps)
    return dict(candidates=len(gaps), valid=int(known.sum()), missing=int((~known).sum()),
        below=int(np.count_nonzero(gaps < low)), inside=int(np.count_nonzero((gaps >= low) & (gaps <= high))),
        above=int(np.count_nonzero(gaps > high)))


def paired_gap_change(reference, current, low, high):
    reference, current = np.asarray(reference, dtype=float), np.asarray(current, dtype=float)
    if reference.shape != current.shape or reference.ndim != 1:
        raise ValueError('paired gap arrays differ')
    old_known, new_known = np.isfinite(reference), np.isfinite(current)
    common = old_known & new_known
    old_band = (reference >= low) & (reference <= high)
    new_band = (current >= low) & (current <= high)
    return dict(known_to_unknown=int(np.count_nonzero(old_known & ~new_known)),
        unknown_to_known=int(np.count_nonzero(~old_known & new_known)),
        common_valid=int(common.sum()), band_changed_common=int(np.count_nonzero((old_band != new_band) & common)))


def _rated_history(features, catalog):
    history = defaultdict(dict)
    with duckdb.connect() as db:
        rows = list(_query_rows(db, "SELECT to_json(t) FROM (SELECT user_id, problem_id, min(event_time) AS event_time, list(DISTINCT participant_type) AS types "
            "FROM read_parquet(?) WHERE train_activity_eligible AND verdict='OK' "
            "GROUP BY user_id, problem_id) t", [str(features.as_of.views['events'])]))
    for row in rows:
        uid, pid, first, types = row['user_id'], row['problem_id'], utc_datetime(row['event_time'], 'first AC'), row['types']
        if pid in catalog and catalog[pid]['rating'] is not None:
            history[uid][pid] = (catalog[pid]['rating'], first, types)
    return history


def _report_profiles(summary):
    lines = ['# Proficiency — so sánh estimator trên Train', '',
        'Chưa mở nhãn Validation/Test. Contest rating là đối chiếu hồi cứu chỉ cho phân tích.',
        'Không suy hai thang rating trùng nhau; Spearman là mô tả, không kiểm định hay xác suất.', '',
        '| Estimator | User có global | Spearman mẫu chung | Spearman mẫu riêng | LOO thành unknown |',
        '| --- | ---: | ---: | ---: | ---: |']
    for row in summary['estimators']:
        lines.append(f"| {row['id']} | {row['global_users']} | {row['common_correlation']['spearman']} | "
                     f"{row['own_correlation']['spearman']} | {row['loo_became_unknown']} |")
    lines += ['', 'Shortlist theo epsilon khai báo; đây chưa là lựa chọn đã review: ' +
        ', '.join(summary['selection']['shortlist']), '',
        'Chọn estimator bằng Spearman/độ phủ/độ nhạy trước khi chạy stage band. '
        'Không dùng đường cong band để chọn ngược estimator. Xem summary.json và per_user.json.gz.',
        'Chưa khảo sát smoothing/tag evidence ngoài giá trị P08; chưa so mốc thời gian khác; '
        'LOO chỉ xét ba vị trí rating thấp/giữa/cao, không phải toàn bộ bài hoặc chứng minh độ chính xác.']
    return '\n'.join(lines) + '\n'


def run_profiles(config_path):
    run = _Run(config_path)
    run.start('profiles')
    run_path, reference = run.refs['run_config'][0], run.refs['reference_profiles'][0]
    base, band = _load_estimator(reference), _load_band(reference)
    features = load_validation_features(run_path)
    catalog = {p['problem_id']: p for p in _read_view(features.as_of, include_events=False)['problems']}
    candidates = {c.user_id: c for c in build_candidate_sets(features.as_of, features.user_ids)}
    history = _rated_history(features, catalog)
    baseline = build_profiles(features.as_of, features.user_ids, reference)
    reference_gaps = {u: candidate_gaps(baseline[u], candidates[u].problem_ids, catalog)[0] for u in features.user_ids}
    per_user, summaries, globals_by_config = {}, [], {}
    for index, point in enumerate(estimator_grid(), 1):
        run.verify()
        cid = estimator_id(point)
        estimator = {**base, **point, 'estimator_version': 'quantile-p09-' + cid}
        config = run.config(cid, estimator, band)
        profiles = build_profiles(features.as_of, features.user_ids, config)
        rows, loo_deltas = [], []
        for uid in features.user_ids:
            profile = profiles[uid]
            gaps, uncertain = candidate_gaps(profile, candidates[uid].problem_ids, catalog)
            ref_gaps = reference_gaps[uid]
            common = np.isfinite(gaps) & np.isfinite(ref_gaps)
            low, high = band
            transitions = paired_gap_change(ref_gaps, gaps, low, high)
            start = _window_start(features.as_of.cutoff, point['window'])
            rated = {p: rating for p, (rating, first, _) in history[uid].items()
                     if start == '-infinity' or first.isoformat() >= start}
            loo = leave_one_out(rated, quantile=point['quantile'], min_evidence=point['min_evidence'],
                               method=base['quantile_method'])
            loo_deltas.extend(abs(r['delta']) for r in loo if r['delta'] is not None)
            firsts = [v[1] for v in history[uid].values()]
            rows.append(dict(user_id=uid, global_proficiency=profile.global_proficiency,
                evidence_counts=profile.evidence_counts, band_counts=band_counts(gaps, *band),
                reference_global_known=baseline[uid].global_proficiency is not None,
                global_known=profile.global_proficiency is not None, candidate_evidence_transitions=transitions,
                uncertain_candidate_items=int(uncertain.sum()), common_valid_candidates=int(common.sum()),
                effective_delta_vs_p08=distribution((ref_gaps - gaps)[common]),
                band_membership_changed=transitions['band_changed_common'],
                global_delta_vs_p08=None if profile.global_proficiency is None or baseline[uid].global_proficiency is None
                    else profile.global_proficiency - baseline[uid].global_proficiency,
                loo=loo, rated_ac_activity_counts={kind: sum(kind in v[2] for v in history[uid].values())
                    for kind in ('PRACTICE', 'CONTESTANT')},
                newest_rated_first_ac_age_days=(features.as_of.cutoff - max(firsts)).total_seconds() / 86400 if firsts else None))
        per_user[cid] = rows
        globals_by_config[cid] = {u: p.global_proficiency for u, p in profiles.items()}
        counts = [r['band_counts'] for r in rows]
        summaries.append(dict(id=cid, estimator=estimator, users=len(rows),
            global_users=sum(p.global_proficiency is not None for p in profiles.values()),
            global_known_to_unknown=sum(r['reference_global_known'] and not r['global_known'] for r in rows),
            global_unknown_to_known=sum(not r['reference_global_known'] and r['global_known'] for r in rows),
            candidate_known_to_unknown=sum(r['candidate_evidence_transitions']['known_to_unknown'] for r in rows),
            candidate_unknown_to_known=sum(r['candidate_evidence_transitions']['unknown_to_known'] for r in rows),
            global_distribution=distribution(p.global_proficiency for p in profiles.values()),
            accepted_rated_distribution=distribution(p.evidence_counts['accepted_with_rating'] for p in profiles.values()),
            candidate_counts={k: sum(c[k] for c in counts) for k in counts[0]} if counts else {},
            users_with_valid_candidates=sum(c['valid'] > 0 for c in counts),
            users_no_valid_candidates=sum(c['valid'] == 0 for c in counts),
            users_zero_in_band=sum(c['inside'] == 0 for c in counts),
            users_fewer_than_10_in_band=sum(c['inside'] < 10 for c in counts),
            uncertain_candidate_items=sum(r['uncertain_candidate_items'] for r in rows),
            global_delta_vs_p08=distribution(r['global_delta_vs_p08'] for r in rows),
            band_membership_changed=sum(r['band_membership_changed'] for r in rows),
            loo_removals=sum(len(r['loo']) for r in rows),
            loo_became_unknown=sum(v['became_unknown'] for r in rows for v in r['loo']),
            loo_absolute_delta=distribution(loo_deltas)))
        print(f'Profiles {index}/16 {cid}: {summaries[-1]["global_users"]}/{len(rows)} global; no labels loaded.', flush=True)
    # Reference ratings are isolated from the profile builder and only opened now.
    ratings, rating_audit, pins = load_rating_reference(run_path, features.context_id)
    run.pinned.update(pins)
    common_users = sorted(set(ratings).intersection(*(set(u for u, p in values.items() if p is not None)
                                                    for values in globals_by_config.values())))
    for row in summaries:
        values = globals_by_config[row['id']]
        row['common_correlation'] = correlation(values, ratings, common_users)
        row['own_correlation'] = correlation(values, ratings)
    valid = [r for r in summaries if r['common_correlation']['spearman'] is not None]
    peak = max((r['common_correlation']['spearman'] for r in valid), default=None)
    shortlist = sorted(r['id'] for r in valid
        if peak - r['common_correlation']['spearman'] <= run.data['decision_policy']['spearman_epsilon'])
    summary = dict(reference_band=band, reference_estimator=base, rating_reference=rating_audit,
        common_reference_users=len(common_users), estimators=summaries,
        selection=dict(status='review_required' if shortlist else 'insufficient_evidence',
                       best_common_spearman=peak, shortlist=shortlist, selected_estimator=None),
        limitations=['Retrospective rating event reference; historical availability not verified.',
                     'Correlation and stability do not establish proficiency accuracy.',
                     'Smoothing/tag evidence fixed to reference values; no time-point sensitivity run.'])
    _write(run.target / 'summary.json', summary)
    _gzip_write(run.target / 'per_user.json.gz', per_user)
    (run.target / 'report.md').write_text(_report_profiles(summary), encoding='utf-8')
    return run.publish(features, 'profiles')


def _load_rankings(run, features, candidates, catalog):
    if 'ranking_manifest' not in run.refs:
        return []
    path, _ = run.refs['ranking_manifest']
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if (manifest['status'] != 'complete' or manifest['stage'] != 'validation'
            or manifest['test_labels_loaded'] or manifest['future_labels_used_by_trainers']
            or manifest['context_id'] != features.context_id or manifest['view_id'] != features.as_of.view_id):
        raise ValueError('CF ranking source differs from reviewed Validation context')

    def child(name):
        p = (path.parent / name).resolve()
        if not p.is_relative_to(path.parent.resolve()) or _digest(p) != manifest['outputs'][name]:
            raise ValueError('CF ranking output checksum/path mismatch')
        run.pinned[p] = manifest['outputs'][name]
        return p

    selected = json.loads(child('selection.json').read_text(encoding='utf-8'))
    out = []
    for seed in manifest['seeds']:
        name = f"rankings/{selected['config_id']}-seed-{seed}.json.gz"
        with gzip.open(child(name), 'rt', encoding='utf-8') as stream:
            rows = json.load(stream)
        rankings = [RankedList(row['ranked']['user_id'], row['ranked']['candidate_set_id'],
                    tuple(RankedItem(**item) for item in row['ranked']['items'])) for row in rows]
        if len(rankings) != len(candidates) or {r.user_id for r in rankings} != set(candidates):
            raise ValueError('CF ranking cohort differs')
        for ranking in rankings:
            candidate = candidates[ranking.user_id]
            if ranking.candidate_set_id != candidate.candidate_set_id:
                raise ValueError('CF ranking candidate identity differs')
            for item in ranking.items:
                if (item.problem_id not in candidate.problem_ids or item.rating != catalog[item.problem_id]['rating']
                        or item.tags != tuple(dict.fromkeys(catalog[item.problem_id].get('tags') or ()))):
                    raise ValueError('CF ranking candidate metadata differs')
        out.append((seed, rankings))
    return out


def run_band(config_path, profiles_manifest, selected_id, review_reference):
    require_text(review_reference, 'estimator review_reference')
    run = _Run(config_path)
    parent = Path(profiles_manifest).resolve()
    publication = json.loads(parent.read_text(encoding='utf-8'))
    if (publication.get('status') != 'complete' or publication.get('analysis_stage') != 'profiles'
            or publication.get('artifact_kind') != 'proficiency_band_analysis'
            or publication.get('stage') != 'validation'
            or publication.get('validation_labels_loaded') or publication.get('test_labels_loaded')):
        raise ValueError('completed label-free profiles stage required')
    run.pinned[parent] = _digest(parent)
    files = {}
    _publication(parent, publication, 'proficiency_band_analysis', files)
    run.pinned.update({Path(p): h for p, h in files.items()})
    # Every published source/input must match, including config and generated profiles.
    if publication['source_sha256'] != run.sources:
        raise ValueError('profiles analysis code differs; review before band stage')
    for name, expected in publication['inputs'].items():
        p = rebase_recorded(name, '.', run.root)
        if _digest(p) != expected:
            raise ValueError('profiles analysis input changed')
        run.pinned[p] = expected
    if publication['decision_policy'] != run.data['decision_policy']:
        raise ValueError('decision policy differs from pre-curve review')
    if selected_id not in {estimator_id(p) for p in estimator_grid()}:
        raise ValueError('estimator not in declared grid')
    summary = json.loads((parent.parent / 'summary.json').read_text(encoding='utf-8'))
    if selected_id not in summary['selection']['shortlist']:
        raise ValueError('estimator outside evidence shortlist; review insufficient/different evidence before band stage')
    profile_config = parent.parent / 'configs' / (selected_id + '.yaml')
    expected = publication['outputs']['configs/' + selected_id + '.yaml']
    if _digest(profile_config) != expected:
        raise ValueError('selected profile config checksum mismatch')
    run.pinned[profile_config] = expected
    run.start('band')
    state = {}

    def prepare(features):
        if features.context_id != publication['context_id']:
            raise ValueError('profiles/band feature context differs')
        profiles = build_profiles(features.as_of, features.user_ids, profile_config)
        candidates = {c.user_id: c for c in build_candidate_sets(features.as_of, features.user_ids)}
        catalog = {p['problem_id']: p for p in _read_view(features.as_of, include_events=False)['problems']}
        gaps = {u: candidate_gaps(profiles[u], candidates[u].problem_ids, catalog)[0] for u in features.user_ids}
        state.update(features=features, profiles=profiles, candidates=candidates, catalog=catalog, gaps=gaps)
        run.verify()
        _write(run.target / 'prepared.json', dict(context_id=features.context_id, estimator_id=selected_id,
            estimator_review_reference=review_reference, users=len(profiles), labels_loaded=False,
            candidates=sum(len(c.problem_ids) for c in candidates.values())))
        print('Band: profiles and all cutoff candidates prepared; labels not loaded.', flush=True)
        return [dict(context_id=features.context_id)]

    def evaluator(records, labels):
        run.verify()
        features, profiles, candidates, catalog, gaps = (state[k] for k in ('features', 'profiles', 'candidates', 'catalog', 'gaps'))
        if labels.context_id != features.context_id or records != [dict(context_id=features.context_id)]:
            raise ValueError('band evaluation context differs')
        if len(labels.labels) != len(candidates) or {label.user_id for label in labels.labels} != set(candidates):
            raise ValueError('band labels cohort differs')
        curves = {}
        for label in labels.labels:
            c = candidates[label.user_id]
            if label.candidate_set_id != c.candidate_set_id:
                raise ValueError('band label candidates differ')
            curves[label.user_id] = user_curve(c.problem_ids, gaps[label.user_id], label.problem_ids)
        curve = aggregate_curve(curves)
        proposal = propose_band(curve, run.data['decision_policy']['band_peak_fraction'])
        rankings = _load_rankings(run, features, candidates, catalog)
        bands = []
        if proposal['band'] is not None:
            lo, hi = proposal['band']
            bands = [('proposed', lo, hi), ('minus100', lo - 100, hi - 100), ('plus100', lo + 100, hi + 100)]
        else:
            bands = [('reference_only', *_load_band(profile_config))]
        analyses, coverage, per_user_ranking = [], {}, {}
        estimator = _load_estimator(profile_config)
        for name, lo, hi in bands:
            config = run.config(name, estimator, (lo, hi))
            counts = {uid: band_counts(g, lo, hi) for uid, g in gaps.items()}
            coverage[name] = dict(band=[lo, hi], per_user=counts,
                users_no_valid_candidates=sum(c['valid'] == 0 for c in counts.values()),
                users_zero_in_band=sum(c['inside'] == 0 for c in counts.values()),
                users_fewer_than_10_in_band=sum(c['inside'] < 10 for c in counts.values()))
            for seed, ranked in rankings:
                report = evaluate(ranked, labels.labels, profiles, config)
                per_user_ranking[f'{name}/seed-{seed}'] = [
                    {field: getattr(user, field) for field in user.__dataclass_fields__} for user in report.users]
                positive_ids = {l.user_id: set(l.problem_ids) for l in labels.labels}
                positive_items = [i for r in ranked for i in r.items[:K] if i.problem_id in positive_ids[r.user_id]]
                positive_gaps = [i.rating - effective_proficiency(profiles[r.user_id], i.tags)[0]
                    for r in ranked for i in r.items[:K] if i.problem_id in positive_ids[r.user_id]
                    and i.rating is not None and effective_proficiency(profiles[r.user_id], i.tags)[0] is not None]
                analyses.append(dict(band=name, seed=seed, report=_report_summary(report),
                    recommended_positive_items=len(positive_items), positive_items_with_gap=len(positive_gaps),
                    positive_gap_above_zero_ratio=sum(g > 0 for g in positive_gaps) / len(positive_gaps) if positive_gaps else None))
        summary = dict(estimator_id=selected_id, estimator=estimator, estimator_review_reference=review_reference,
            curve=curve, band_proposal=proposal, ranking_analysis=analyses,
            label_coverage=dict(users=len(labels.labels), ranking_users=sum(bool(l.problem_ids) for l in labels.labels),
                users_without_labels=sum(not l.problem_ids for l in labels.labels),
                positive_pairs=sum(len(l.problem_ids) for l in labels.labels),
                positive_pairs_with_gap=sum(r['positives'] for r in curve),
                positive_pairs_missing_gap=sum(len(l.problem_ids) for l in labels.labels) - sum(r['positives'] for r in curve),
                candidates=sum(len(c.problem_ids) for c in candidates.values()),
                candidates_with_gap=sum(r['candidates'] for r in curve)),
            denominator='All original valid candidates per user; equal-user bin mean includes users with no labels. '
                        'Users without a valid candidate in that bin are not in its macro denominator.',
            coverage={name: {k: v for k, v in value.items() if k != 'per_user'} for name, value in coverage.items()},
            limitations=['Observed first-Practice-AC relevance frequency is not a calibrated solve probability.',
                         'Support/users can vary by bin; sparse peaks require review, no automatic G3 approval.',
                         'Frozen CF lists are reused, not rescored or retrained; changing reference band leaves ranking fixed.'])
        _write(run.target / 'summary.json', summary)
        _gzip_write(run.target / 'per_user.json.gz', dict(curve=curves, coverage=coverage, ranking=per_user_ranking))
        lines = ['# Challenge band — Validation', '', f'Estimator đã chỉ định: `{selected_id}`.',
            f'Band đề xuất (chưa khóa G3): {proposal["band"]}.', '',
            '| Gap từ | Candidates | Nhãn | User có mẫu | Tỷ lệ gộp | Tỷ lệ đều user |',
            '| ---: | ---: | ---: | ---: | ---: | ---: |']
        for r in curve:
            lines.append(f"| {r['gap_low']} | {r['candidates']} | {r['positives']} | {r['users']} | {r['pooled_rate']:.8f} | {r['user_macro_rate']:.8f} |")
        lines += ['', summary['denominator'], '', *summary['limitations'],
                  '', 'Nhãn missing proficiency vẫn giữ trong evaluator ranking; chỉ thiếu mẫu Gap. '
                  'Không thay ground truth/candidates để dựng curve. Xem summary.json cho từng seed/band.']
        (run.target / 'report.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        return summary

    execute_validation(run.refs['run_config'][0], prepare, evaluator)
    return run.publish(state['features'], 'band')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True, type=Path)
    sub = parser.add_subparsers(dest='stage', required=True)
    sub.add_parser('profiles', help='16 estimators; no future labels or Gap curve')
    band = sub.add_parser('band', help='Only after reviewing stage profiles')
    band.add_argument('--profiles-manifest', required=True, type=Path)
    band.add_argument('--estimator-id', required=True)
    band.add_argument('--review-reference', required=True)
    args = parser.parse_args(argv)
    output = run_profiles(args.config) if args.stage == 'profiles' else run_band(
        args.config, args.profiles_manifest, args.estimator_id, args.review_reference)
    print(f'Complete: {output}. G3 remains open.', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
