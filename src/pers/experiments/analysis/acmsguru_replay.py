"""Replay Validation labels with audit-only keys for verified acmsguru rows."""
from collections import Counter, defaultdict
import re

from pers.evaluation.labels import _labels_from_rows


def verified_keys(evidence, known_submission_ids):
    """Keep only keys corroborated by consistent raw identity in the observed data."""
    records = defaultdict(list)
    index_by_submission = defaultdict(set)
    names_by_index = defaultdict(set)
    for row in evidence:
        sid = row['submission_id']
        index = row['raw_index']
        name = row['raw_name']
        eligible = (row['raw_problemset_name'] == 'acmsguru'
                    and row['category'] == 'named_problemset_without_contest_id'
                    and isinstance(index, str) and re.fullmatch(r'[0-9]+', index))
        identity = index if eligible else None
        index_by_submission[sid].add(identity)
        records[sid].append(row)
        if eligible:
            names_by_index[index].add(name.strip() if isinstance(name, str) and name.strip() else None)

    keys = {}
    for sid, indices in index_by_submission.items():
        if sid in known_submission_ids or None in indices or len(indices) != 1:
            continue
        index = next(iter(indices))
        names = names_by_index[index]
        if None in names or len(names) != 1:
            continue
        for row in records[sid]:
            keys[sid, row['version_id']] = f'problemset:acmsguru/{index}'
    return keys


def resolve_history(rows, candidates, keys):
    repaired = []
    modified = 0
    candidate_ids = set(candidates.problem_ids) | set(candidates.exclusion_reasons)
    for row in rows:
        key = keys.get((row['submission_id'], row['version_id']))
        if key and not row['problem_id']:
            if key in candidate_ids:
                raise ValueError('audit-only acmsguru key collides with catalog')
            row = {**row, 'problem_id': key}
            modified += 1
        repaired.append(row)
    return repaired, modified


def replay_user(rows, candidates, baseline, keys, first_practice, *, compare_contest=False):
    repaired, modified = resolve_history(rows, candidates, keys)
    replayed = (_labels_from_rows(repaired, candidates.cutoff, baseline.window_end, candidates)
                if modified else baseline)
    old, new = set(baseline.problem_ids), set(replayed.problem_ids)
    if not old <= new or not set(baseline.sensitivity_problem_ids) <= set(replayed.sensitivity_problem_ids):
        raise ValueError('acmsguru replay removed frozen positives')
    ambiguous_first_practice = {
        pid for pid in first_practice
        if baseline.exclusion_reasons.get(pid) == 'incomplete_or_ambiguous_history'
    }
    if not new-old <= ambiguous_first_practice:
        raise ValueError('added labels fall outside the original ambiguous first-AC Practice pairs')
    result = dict(user_id=candidates.user_id, baseline_labels=len(old), replayed_labels=len(new),
                added_labels=len(new-old), resolved_observations=modified,
                ambiguous_first_practice_pairs=len(ambiguous_first_practice),
                remaining_rejections=dict(Counter(replayed.exclusion_reasons[pid]
                    for pid in ambiguous_first_practice if pid not in new)))
    if compare_contest:
        combined = _labels_from_rows(repaired, candidates.cutoff, baseline.window_end,
                                     candidates, include_contest=True)
        combined_ids = set(combined.problem_ids)
        if not new <= combined_ids:
            raise ValueError('combined relevance removed Practice positives')
        result.update(contest_practice_labels=len(combined_ids), contest_added_labels=len(combined_ids-new))
    return result
