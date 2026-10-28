"""P04 label-only future branch and development audit orchestration.

Future history is never passed back into the candidate builder.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import subprocess

import duckdb
import yaml

from pers.candidates import build_candidates, load_as_of
from pers.contracts import CandidateSet, LabelSet, SnapshotManifest, utc_datetime
from pers.datasets import SCHEMAS, _exact_keys, _json, _path, _sha, _user
from pers.temporal import _choose, _rows


def _config(path):
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','policy_id','as_of_manifest','normalized_manifest',
                        'window_end','output_root','run_id'),'P04 config')
    if config['schema_version']!='0.1' or config['policy_id']!='temporal-evidence-v1':
        raise ValueError('unsupported P04 policy')
    if not isinstance(config['run_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',config['run_id']):
        raise ValueError('invalid run_id')
    utc_datetime(config['window_end'],'window_end')
    root=path.parent.parent if path.parent.name=='configs' else path.parent
    return config,root


def _label_input(snapshot,path,boundary):
    publication=json.loads(path.read_text(encoding='utf-8'))
    if (publication.get('status')!='complete' or publication.get('artifact_kind')!='normalized_observations_not_as_of'
            or publication['contract']!=snapshot.to_dict()):
        raise ValueError('matching completed normalized snapshot required')
    if set(publication['outputs'])!={name+'.parquet' for name in SCHEMAS}|{'quality.json'}:
        raise ValueError('invalid normalized outputs')
    for name,digest in publication['outputs'].items():
        if _sha((path.parent/name).read_bytes())!=digest:
            raise ValueError('normalized checksum mismatch')
    raw_source=publication['raw_sources'][0]
    raw_path=Path(raw_source['path'])
    if _sha(raw_path.read_bytes())!=raw_source['sha256']:
        raise ValueError('raw manifest checksum mismatch')
    raw=json.loads(raw_path.read_text(encoding='utf-8'))
    complete={_user(handle):info['status']=='complete' for handle,info in raw['users'].items()}
    observed_until={}
    for request in raw['requests']:
        if request['method']=='user.status' and request['outcome']=='ok':
            observed=utc_datetime(request['received_at'],'received_at')
            if observed<=boundary:
                uid=_user(request['params']['handle'])
                observed_until[uid]=max(observed,observed_until.get(uid,observed))
    if raw['status']!='complete':
        raise ValueError('incomplete collected history')
    with duckdb.connect() as db:
        versions=_rows(db,path.parent/'submission_versions.parquet')
        observations=_rows(db,path.parent/'submission_observations.parquet')
    return versions,observations,complete,observed_until


def build_labels(snapshot: SnapshotManifest, cutoff: datetime, window_end: datetime,
                 candidates: CandidateSet, policy_path: Path) -> LabelSet:
    if not isinstance(candidates,CandidateSet):
        raise ValueError('CandidateSet required')
    path=policy_path.resolve()
    config,root=_config(path)
    cutoff=utc_datetime(cutoff,'cutoff')
    window_end=utc_datetime(window_end,'window_end')
    if cutoff!=candidates.cutoff or window_end!=utc_datetime(config['window_end'],'window_end') or window_end<=cutoff:
        raise ValueError('invalid or mismatching label window')
    view=load_as_of(_path(root,config['as_of_manifest']))
    if window_end>view.observed_through:
        raise ValueError('label window exceeds frozen observation boundary')
    if (view.view_id!=candidates.view_id or view.snapshot_id!=snapshot.snapshot_id
            or candidates.snapshot_id!=snapshot.snapshot_id or view.cutoff!=cutoff):
        raise ValueError('candidate/snapshot/cutoff mismatch')
    normalized_path=_path(root,config['normalized_manifest'])
    view_manifest=json.loads(_path(root,config['as_of_manifest']).read_text(encoding='utf-8'))
    if _sha(normalized_path.read_bytes())!=view_manifest['input_manifest_sha256']:
        raise ValueError('label snapshot provenance differs from as-of source')
    versions,observations,complete,observed_until=_label_input(snapshot,normalized_path,view.observed_through)
    if not complete.get(candidates.user_id,False):
        raise ValueError('user history is not complete in collected scope')
    if candidates.user_id not in observed_until or window_end>observed_until[candidates.user_id]:
        raise ValueError('label window exceeds observed collection horizon for user')
    by_version={r['version_id']:r for r in versions}
    groups=defaultdict(list)
    uncertain=set()
    unknown_user_history=False
    for observation in observations:
        if observation['user_id']!=candidates.user_id:
            continue
        row=by_version.get(observation['version_id'])
        if row is None or row['submission_id']!=observation['submission_id']:
            raise ValueError('broken label observation link')
        if utc_datetime(row['observed_time'],'observed_time')>view.observed_through:
            continue
        if row['event_time'] is not None and utc_datetime(row['event_time'],'event_time')>=window_end:
            continue
        if not row['problem_id']:
            unknown_user_history=True
            continue
        if row['event_time'] is None or not observation['attribution_verified']:
            uncertain.add(row['problem_id'])
            continue
        groups[row['submission_id']].append(row)
    by_problem=defaultdict(list)
    skipped=set()
    for rows in groups.values():
        if len({(r['problem_id'],r['event_time']) for r in rows})!=1:
            raise ValueError('conflicting label submission identity')
        # Same historical precedence as the as-of branch; future events use proxy.
        row,_=_choose(rows,cutoff)
        by_problem[row['problem_id']].append(row)
        if row['verdict']=='SKIPPED':
            skipped.add(row['problem_id'])
        if row['verdict'] is None:
            uncertain.add(row['problem_id'])
    positives=[]
    exclusions={}
    candidate_ids=set(candidates.problem_ids)
    catalog_ids=candidate_ids | set(candidates.exclusion_reasons)
    for problem,rows in sorted(by_problem.items()):
        accepted=[r for r in rows if r['verdict']=='OK']
        if unknown_user_history or problem in uncertain:
            reason='incomplete_or_ambiguous_history'
        elif not accepted:
            reason='no_accepted_in_observed_window'
        else:
            first_time=min(utc_datetime(r['event_time'],'event_time') for r in accepted)
            first=[r for r in accepted if utc_datetime(r['event_time'],'event_time')==first_time]
            if problem not in catalog_ids:
                reason='metadata_unverified_at_cutoff'
            elif problem not in candidate_ids:
                reason='not_candidate_at_cutoff'
            elif first_time<cutoff:
                reason='first_ac_before_cutoff'
            elif len(first)!=1:
                reason='ambiguous_first_ac_time'
            elif first[0]['is_team'] is not False:
                reason='ambiguous_team_first_ac'
            elif first[0]['ghost'] is True:
                reason='ambiguous_ghost_first_ac'
            elif first[0]['participant_type'] is None:
                reason='first_ac_activity_unknown'
            elif first[0]['participant_type']!='PRACTICE':
                reason='first_ac_not_practice'
            else:
                positives.append(problem)
                continue
        exclusions[problem]=reason
    for problem in uncertain-set(by_problem):
        exclusions[problem]='incomplete_or_ambiguous_history'
    ids=tuple(positives)
    sensitivity=tuple(pid for pid in ids if pid not in skipped and pid in candidates.sensitivity_problem_ids)
    identity=_sha(_json([candidates.candidate_set_id,window_end.isoformat(),ids,sensitivity]).encode())
    return LabelSet(identity,candidates.candidate_set_id,candidates.user_id,cutoff,window_end,
                    ids,sensitivity,exclusions)


def run_development(policy_path: Path) -> dict:
    """Bounded smoke protocol audit, not a main experiment or Gate decision."""
    path=policy_path.resolve()
    config,root=_config(path)
    output=_path(root,config['output_root'])/config['run_id']
    if output.exists():
        raise FileExistsError('P04 run already exists')
    view_path=_path(root,config['as_of_manifest'])
    view=load_as_of(view_path)
    normalized_path=_path(root,config['normalized_manifest'])
    publication=json.loads(normalized_path.read_text(encoding='utf-8'))
    snapshot=SnapshotManifest.from_dict(publication['contract'])
    _,_,complete,_=_label_input(snapshot,normalized_path,view.observed_through)
    window_end=utc_datetime(config['window_end'],'window_end')
    candidates=[]
    labels=[]
    for user in sorted(complete):
        candidate=build_candidates(view,user)
        label=build_labels(snapshot,view.cutoff,window_end,candidate,path)
        candidates.append(candidate)
        labels.append(label)
    if not candidates:
        raise ValueError('empty collected cohort')
    counts=dict(candidates[0].counts)
    shared={k:counts[k] for k in ('catalog','practice_confirmed','practice_unknown','practice_excluded','missing_rating','global_candidates')}
    for candidate in candidates:
        if any(candidate.counts[k]!=value for k,value in shared.items()):
            raise ValueError('global candidate counts differ by user')
    coverage=shared['global_candidates']/shared['catalog'] if shared['catalog'] else None
    result={'run_id':config['run_id'],'research_gate':'PENDING','purpose':'development_smoke_not_test',
        'snapshot_id':snapshot.snapshot_id,'view_id':view.view_id,'cutoff':view.cutoff.isoformat(),
        'window_end':window_end.isoformat(),'observed_through':view.observed_through.isoformat(),
        'global_counts':shared,'candidate_coverage':coverage,
        'coverage_denominator':'entire pinned historical catalog before Practice/rating/user filters; proxy for catalog at cutoff under P1',
        'users':len(candidates),'users_with_labels':sum(bool(label.problem_ids) for label in labels),
        'positive_pairs':sum(len(label.problem_ids) for label in labels),
        'candidate_pairs':sum(len(c.problem_ids) for c in candidates),
        'sensitivity_candidate_pairs':sum(len(c.sensitivity_problem_ids) for c in candidates),
        'sensitivity_positive_pairs':sum(len(label.sensitivity_problem_ids) for label in labels),
        'candidate_counts_per_user':{c.user_id:len(c.problem_ids) for c in candidates},
        'positive_counts_per_user':{label.user_id:len(label.problem_ids) for label in labels},
        'label_exclusion_counts':dict(Counter(reason for label in labels for reason in label.exclusion_reasons.values())),
        'limitations':['First AC is conditional on collected history and current-verdict proxy policy.',
            'Practice confirmation uses reviewed contest-end plus snapshot rule, not exact observed opening time.',
            'Catalog gap excludes newer problems systematically; coverage is within pinned catalog scope.',
            'Candidate sensitivity uses SKIPPED before cutoff only; future SKIPPED changes evaluator labels only.',
            'Development window/user smoke must remain separated from final Test as specified at G2.',
            'No approved Gate thresholds/review, no model training or ranking metrics.']}
    output.mkdir(parents=True,exist_ok=False)
    outputs={}
    for dirname,objects in [('candidates',candidates),('labels',labels)]:
        (output/dirname).mkdir()
        for obj in objects:
            payload={name:getattr(obj,name) for name in obj.__dataclass_fields__}
            for key,value in list(payload.items()):
                if isinstance(value,datetime):
                    payload[key]=value.isoformat()
                elif key in ('exclusion_reasons','counts'):
                    payload[key]=dict(value)
            relative=dirname+'/'+obj.user_id+'.json'
            dest=output/relative
            dest.write_text(_json(payload)+'\n',encoding='utf-8')
            outputs[relative]=_sha(dest.read_bytes())
    (output/'report.json').write_text(_json(result)+'\n',encoding='utf-8')
    outputs['report.json']=_sha((output/'report.json').read_bytes())
    revision=subprocess.run(['git','rev-parse','HEAD'],cwd=root,capture_output=True,text=True,check=False)
    manifest={'status':'complete','artifact_kind':'development_candidates_labels_audit','run_id':config['run_id'],
        'research_gate':'PENDING','config':config,'config_sha256':_sha(path.read_bytes()),
        'inputs':{str(p):_sha(p.read_bytes()) for p in (view_path,normalized_path)},
        'code_revision':revision.stdout.strip() if revision.returncode==0 else 'unversioned-fixture',
        'source_checksums':{str(p.relative_to(root)):_sha(p.read_bytes()) for folder,pattern in
            [('src','*.py'),('tests','*.py'),('configs','*.yaml')] for p in sorted((root/folder).rglob(pattern))},
        'runtime':{'python':platform.python_version(),'duckdb':duckdb.__version__},
        'lockfile_sha256':_sha((root/'uv.lock').read_bytes()) if (root/'uv.lock').exists() else None,
        'created_at':datetime.now(timezone.utc).isoformat(),'outputs':outputs}
    with (output/'manifest.json').open('x',encoding='utf-8') as stream:
        stream.write(_json(manifest)+'\n')
    return result
