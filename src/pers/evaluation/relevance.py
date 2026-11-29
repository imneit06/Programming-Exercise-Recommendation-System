"""Evaluator-only relevance policies and metrics for fixed AC-trained rankings.

Attempted follows attempted-practice-evaluator-v1 (reviewed 2026-11-14).
No trainer, profile or candidate filtering receives these future outcomes.
"""
from collections import Counter, defaultdict
import math

from pers.core.contracts import MAX_RECOMMENDATIONS, utc_datetime
from pers.data.temporal import _choose


def utc(value):
    return utc_datetime(value, 'relevance timestamp')


def attempted_from_rows(rows,start,end,candidate_ids,sensitivity_ids):
    groups=defaultdict(list)
    uncertain=set()
    unknown_history=False
    for row in rows:
        # Test/future events never affect Validation even if callers give broad input.
        if row['event_time'] is not None and utc(row['event_time'])>=end:
            continue
        pid=row['problem_id']
        if not pid:
            unknown_history=True
            continue
        if row['event_time'] is None or not row['attribution_verified']:
            uncertain.add(pid)
            continue
        groups[row['submission_id']].append(row)
    selected=[]
    skipped=set()
    prior=set()
    for versions in groups.values():
        if len({(r['problem_id'],r['event_time']) for r in versions})!=1:
            raise ValueError('conflicting submission identity')
        row,_=_choose(versions,start)
        selected.append(row)
        if row['verdict'] is None:
            uncertain.add(row['problem_id'])
        if row['verdict']=='SKIPPED':
            skipped.add(row['problem_id'])
        if utc(row['event_time'])<start:
            prior.add(row['problem_id'])
    eligible=set()
    rejection_events=Counter()
    eligible_event_verdicts=Counter()
    for row in selected:
        pid=row['problem_id']
        if not start<=utc(row['event_time'])<end:
            continue
        if row['participant_type']!='PRACTICE':
            rejection_events['not_practice']+=1
            continue
        if row['is_team'] is not False or row['ghost'] is True:
            rejection_events['team_or_ghost_or_team_unknown']+=1
            continue
        if unknown_history or pid in uncertain:
            rejection_events['incomplete_or_ambiguous_history']+=1
            continue
        if pid not in candidate_ids:
            rejection_events['not_candidate_at_cutoff']+=1
            continue
        eligible.add(pid)
        eligible_event_verdicts[row['verdict']]+=1
    return dict(problem_ids=sorted(eligible),retried_problem_ids=sorted(eligible&prior),
        sensitivity_problem_ids=sorted((eligible-skipped)&sensitivity_ids),
        skipped_problem_ids=sorted(eligible&skipped),
        unknown_problem_history=unknown_history,rejected_event_counts=dict(rejection_events),
        eligible_submission_verdict_counts=dict(eligible_event_verdicts))


def evaluate_stored(rows,labels,user_ids=None,*,k=MAX_RECOMMENDATIONS):
    if type(k) is not int or k < 1:
        raise ValueError('k must be a positive integer')
    by_user=dict(rows)
    if set(by_user) != set(labels):
        raise ValueError('ranking/label cohort mismatch')
    ids=set(by_user) if user_ids is None else set(user_ids)
    if not ids<=set(by_user) or not ids<=set(labels):
        raise ValueError('cohort mismatch')
    per_user=[]
    for uid in sorted(ids):
        top=tuple(by_user[uid])
        if len(top)>k or len(set(top))!=len(top):
            raise ValueError('invalid stored ranking')
        positives=set(labels[uid])
        ranks=[rank for rank,pid in enumerate(top,1) if pid in positives]
        ideal=sum(1/math.log2(rank+1) for rank in range(1,min(len(positives),k)+1))
        per_user.append(dict(user_id=uid,positives=len(positives),hit_count=len(ranks),hit_ranks=ranks,
            hit=int(bool(ranks)) if positives else None,
            reciprocal_rank=(1/ranks[0] if ranks else 0.) if positives else None,
            precision=len(ranks)/k if positives else None,
            recall=len(ranks)/len(positives) if positives else None,
            ndcg=sum(1/math.log2(rank+1) for rank in ranks)/ideal if ideal else None))
    ranking=[r for r in per_user if r['positives']]
    return dict(users_evaluated=len(ids),ranking_users=len(ranking),users_without_labels=len(ids)-len(ranking),
        total_positives=sum(r['positives'] for r in ranking),hit_pairs=sum(r['hit_count'] for r in ranking),
        users_with_hit=sum(r['hit_count']>0 for r in ranking),
        fraction_users_with_hit=sum(r['hit_count']>0 for r in ranking)/len(ranking) if ranking else None,
        macro_hit_rate=sum(r['hit'] for r in ranking)/len(ranking) if ranking else None,
        macro_mrr=sum(r['reciprocal_rank'] for r in ranking)/len(ranking) if ranking else None,
        macro_recall=sum(r['recall'] for r in ranking)/len(ranking) if ranking else None,
        macro_precision=sum(r['precision'] for r in ranking)/len(ranking) if ranking else None,
        macro_ndcg=sum(r['ndcg'] for r in ranking)/len(ranking) if ranking else None,per_user=per_user)
