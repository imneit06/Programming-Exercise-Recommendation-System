"""Evaluator/freeze adapter for immutable gzip Validation preparations.

Never imported by the feature-only loader. All unfiltered history remains a
provenance input, not a member of ValidationFeatures.
"""
from collections import Counter
import gzip
import json

from pers.core.contracts import CandidateSet, LabelSet, utc_datetime
from pers.data.datasets import _json, _sha


KIND='validation_dual_relevance_preparation'


def read_user(directory, folder, user, *, compressed=True):
    path=directory/folder/(user+('.json.gz' if compressed else '.json'))
    if compressed:
        with gzip.open(path,'rt',encoding='utf-8') as stream:return json.load(stream)
    return json.loads(path.read_text(encoding='utf-8'))


def prepared_user(directory,user,view,end):
    candidate=CandidateSet(**read_user(directory,'candidates',user))
    if (candidate.user_id!=user or candidate.view_id!=view.view_id or candidate.snapshot_id!=view.snapshot_id
            or candidate.cutoff!=view.cutoff or tuple(sorted(candidate.problem_ids))!=candidate.problem_ids
            or tuple(sorted(candidate.sensitivity_problem_ids))!=candidate.sensitivity_problem_ids):
        raise ValueError('prepared candidate user/view/cutoff mismatch')
    cid=_sha(_json([view.view_id,user,candidate.problem_ids,candidate.sensitivity_problem_ids,{}]).encode())
    if candidate.candidate_set_id!=cid:raise ValueError('prepared candidate identity mismatch')
    if (candidate.counts['user_candidates']!=len(candidate.problem_ids)
            or candidate.counts['sensitivity_candidates']!=len(candidate.sensitivity_problem_ids)):
        raise ValueError('prepared candidate count mismatch')
    solved=LabelSet(**read_user(directory,'solved',user))
    attempt=read_user(directory,'attempted',user)
    attempted=LabelSet(_sha(_json(['attempted',cid,end.isoformat(),attempt['problem_ids'],
        attempt['sensitivity_problem_ids']]).encode()),attempt['candidate_set_id'],attempt['user_id'],
        attempt['cutoff'],attempt['window_end'],attempt['problem_ids'],attempt['sensitivity_problem_ids'],{})
    for label in (solved,attempted):
        if (label.user_id!=user or label.candidate_set_id!=cid or label.cutoff!=view.cutoff or label.window_end!=end
                or not set(label.problem_ids)<=set(candidate.problem_ids)
                or not set(label.sensitivity_problem_ids)<=set(candidate.sensitivity_problem_ids)):
            raise ValueError('prepared label candidate/user/window mismatch')
    expected_solved=_sha(_json([cid,end.isoformat(),solved.problem_ids,solved.sensitivity_problem_ids]).encode())
    if solved.label_set_id!=expected_solved:raise ValueError('prepared Solved label identity mismatch')
    return candidate,solved,attempted


def verify_prepared(path,publication,users,view,end,files):
    from pers.data.freeze import _publication
    _publication(path,publication,KIND,files)
    expected={'summary.json','per_user.json','report.md'}|{
        folder+'/'+user+'.json.gz' for folder in ('candidates','solved','attempted') for user in users}
    if set(publication['outputs'])!=expected or publication.get('test_labels_loaded') is not False:
        raise ValueError('prepared Validation output/cohort/Test mismatch')
    summary=json.loads((path.parent/'summary.json').read_text(encoding='utf-8'))
    if (summary.get('test_labels_loaded') is not False or summary['users']!=len(users)
            or summary['snapshot_id']!=view.snapshot_id or summary['view_id']!=view.view_id
            or utc_datetime(summary['cutoff'],'cutoff')!=view.cutoff
            or utc_datetime(summary['window_end'],'end')!=end
            or utc_datetime(summary['observed_through'],'boundary')!=view.observed_through
            or summary['policies']!={'solved':'first-ac-practice-temporal-evidence-v1','attempted':'attempted-practice-evaluator-v1'}):
        raise ValueError('prepared Validation summary scope/policy mismatch')
    counts={};positives={};per_user_counts={};totals={'solved':Counter(),'attempted':Counter()}
    candidate_pairs=sensitivity_pairs=0
    for user in users:
        candidate,solved,attempted=prepared_user(path.parent,user,view,end)
        counts[user]=len(candidate.problem_ids);positives[user]=len(solved.problem_ids)
        candidate_pairs+=len(candidate.problem_ids);sensitivity_pairs+=len(candidate.sensitivity_problem_ids)
        per_user_counts[user]=dict(candidates=len(candidate.problem_ids),sensitivity_candidates=len(candidate.sensitivity_problem_ids),
            solved=len(solved.problem_ids),attempted=len(attempted.problem_ids))
        for key,value in summary['global_counts'].items():
            if candidate.counts[key]!=value:raise ValueError('prepared global counts mismatch')
        for name,label in [('solved',solved),('attempted',attempted)]:
            totals[name].update(positive_pairs=len(label.problem_ids),users_with_labels=int(bool(label.problem_ids)),
                sensitivity_positive_pairs=len(label.sensitivity_problem_ids))
    for name,total in totals.items():
        total['users_without_labels']=len(users)-total['users_with_labels']
        if dict(total)!=summary[name]:raise ValueError('prepared label summary counts mismatch')
    catalog=summary['global_counts']['catalog'];global_candidates=summary['global_counts']['global_candidates']
    coverage=global_candidates/catalog if catalog else None
    if (summary['candidate_pairs']!=candidate_pairs or summary['sensitivity_candidate_pairs']!=sensitivity_pairs
            or summary['candidate_coverage']!=coverage):
        raise ValueError('prepared candidate coverage/count mismatch')
    per_user=json.loads((path.parent/'per_user.json').read_text(encoding='utf-8'))
    if len(per_user)!=len(users) or {r['user_id'] for r in per_user}!=set(users):
        raise ValueError('prepared per-user cohort mismatch')
    for row in per_user:
        if any(row[key]!=value for key,value in per_user_counts[row['user_id']].items()):
            raise ValueError('prepared per-user counts mismatch')
    return {**summary,'candidate_counts_per_user':counts,'positive_counts_per_user':positives,
        'users_with_labels':summary['solved']['users_with_labels'],'positive_pairs':summary['solved']['positive_pairs']}
