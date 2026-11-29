"""P04 label-only future branch and development audit orchestration.

Future history is never passed back into the candidate builder.
"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import subprocess
import tempfile

import duckdb
import yaml

from pers.core.paths import config_root, record_path
from pers.recommendation.candidates import build_candidates, build_candidate_sets, load_as_of
from pers.core.contracts import CandidateSet, LabelSet, SnapshotManifest, utc_datetime
from pers.data.datasets import SCHEMAS, _exact_keys, _json, _path, _sha, _user
from pers.data.temporal import _choose, _query_rows, _rows
from pers.data.sources import read_normalized_sources


def _config(path):
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','policy_id','as_of_manifest','normalized_manifest',
                        'window_end','output_root','run_id'),'P04 config')
    if config['schema_version']!='0.1' or config['policy_id']!='temporal-evidence-v1':
        raise ValueError('unsupported P04 policy')
    if not isinstance(config['run_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',config['run_id']):
        raise ValueError('invalid run_id')
    utc_datetime(config['window_end'],'window_end')
    root=config_root(path)
    return config,root


def _verified_label_sources(snapshot,path,boundary, *, root):
    verified=read_normalized_sources(path,root=root,observed_through=boundary)
    verified.require_complete_history_at_boundary(boundary)
    if verified.publication['contract']!=snapshot.to_dict():
        raise ValueError('matching completed normalized snapshot required')
    return verified


def _label_input(snapshot,path,boundary, *, root, load_rows=True):
    verified=_verified_label_sources(snapshot,path,boundary,root=root)
    complete,observed_until=verified.complete,verified.observed_until
    if not load_rows:
        return complete,observed_until
    with duckdb.connect() as db:
        versions=_rows(db,path.parent/'submission_versions.parquet')
        observations=_rows(db,path.parent/'submission_observations.parquet')
    return versions,observations,complete,observed_until


def build_labels(snapshot: SnapshotManifest, cutoff: datetime, window_end: datetime,
                 candidates: CandidateSet, policy_path: Path) -> LabelSet:
    if not isinstance(candidates,CandidateSet):
        raise ValueError('CandidateSet required')
    with _label_reader(snapshot,cutoff,window_end,policy_path) as (_,_,build):
        return build(candidates)


@contextmanager
def _label_reader(snapshot,cutoff,window_end,policy_path):
    """Future-only context: verify once, index on disk, fetch one user's rows."""
    path=policy_path.resolve()
    config,root=_config(path)
    cutoff=utc_datetime(cutoff,'cutoff')
    window_end=utc_datetime(window_end,'window_end')
    if window_end!=utc_datetime(config['window_end'],'window_end') or window_end<=cutoff:
        raise ValueError('invalid or mismatching label window')
    view=load_as_of(_path(root,config['as_of_manifest']),include_events=False)
    if window_end>view.observed_through:
        raise ValueError('label window exceeds frozen observation boundary')
    if view.snapshot_id!=snapshot.snapshot_id or view.cutoff!=cutoff:
        raise ValueError('candidate/snapshot/cutoff mismatch')
    normalized_path=_path(root,config['normalized_manifest'])
    view_manifest=json.loads(_path(root,config['as_of_manifest']).read_text(encoding='utf-8'))
    if _sha(normalized_path.read_bytes())!=view_manifest['input_manifest_sha256']:
        raise ValueError('label snapshot provenance differs from as-of source')
    verified=_verified_label_sources(snapshot,normalized_path,view.observed_through,root=root)
    complete,observed_until=verified.complete,verified.observed_until
    with tempfile.TemporaryDirectory(prefix='pers-labels-') as working,duckdb.connect(str(Path(working)/'labels.duckdb')) as db:
        db.execute("SET memory_limit='512MB'")
        db.execute('SET threads=1')
        db.execute('SET preserve_insertion_order=false')
        for table in ('submission_versions','submission_observations'):
            db.read_parquet(str(normalized_path.parent/(table+'.parquet'))).create_view(table)
        broken=db.sql('''SELECT count(*) FROM submission_observations o
            LEFT JOIN submission_versions v USING(version_id)
            WHERE v.version_id IS NULL OR v.submission_id IS DISTINCT FROM o.submission_id''').fetchone()[0]
        if broken:raise ValueError('broken label observation link')
        db.execute('''CREATE TABLE label_rows AS SELECT o.user_id,o.attribution_verified,
            v.submission_id,v.version_id,v.problem_id,v.event_time,v.observed_time,
            v.verdict,v.participant_type,v.is_team,v.ghost
            FROM submission_observations o JOIN submission_versions v USING(version_id)
            WHERE v.observed_time<=?::TIMESTAMPTZ AND (v.event_time IS NULL OR v.event_time<?::TIMESTAMPTZ)''',
            [view.observed_through.isoformat(),window_end.isoformat()])
        db.execute('CREATE INDEX label_users ON label_rows(user_id)')
        def observed_rows(user_id):
            """Evaluator/audit-only rows; DB is bounded before Validation end."""
            if not complete.get(user_id,False):
                raise ValueError('user history is not complete in collected scope')
            if user_id not in observed_until or window_end>observed_until[user_id]:
                raise ValueError('label window exceeds observed collection horizon for user')
            return _query_rows(db,'SELECT to_json(t) FROM (SELECT * FROM label_rows WHERE user_id=?) t',[user_id])
        def build(candidates, *, relevance='solved'):
            if (not isinstance(candidates,CandidateSet) or candidates.view_id!=view.view_id
                    or candidates.snapshot_id!=snapshot.snapshot_id or candidates.cutoff!=cutoff):
                raise ValueError('candidate/snapshot/cutoff mismatch')
            if not complete.get(candidates.user_id,False):
                raise ValueError('user history is not complete in collected scope')
            if candidates.user_id not in observed_until or window_end>observed_until[candidates.user_id]:
                raise ValueError('label window exceeds observed collection horizon for user')
            rows=observed_rows(candidates.user_id)
            if relevance=='attempted':
                from pers.evaluation.relevance import attempted_from_rows
                return attempted_from_rows(rows,cutoff,window_end,set(candidates.problem_ids),set(candidates.sensitivity_problem_ids))
            if relevance!='solved':
                raise ValueError('unsupported relevance policy')
            return _labels_from_rows(rows,cutoff,window_end,candidates)
        build.sources=verified
        build.observed_rows=observed_rows
        yield view,complete,build
        verified.verify_unchanged()


def _labels_from_rows(rows,cutoff,window_end,candidates,*,include_contest=False):
    eligible_activities = {'PRACTICE', 'CONTESTANT'} if include_contest else {'PRACTICE'}
    groups=defaultdict(list)
    uncertain=set()
    unknown_user_history=False
    for row in rows:
        if not row['problem_id']:
            unknown_user_history=True
            continue
        if row['event_time'] is None or not row['attribution_verified']:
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
            elif first[0]['participant_type'] not in eligible_activities:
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
    view=load_as_of(view_path,include_events=False)
    normalized_path=_path(root,config['normalized_manifest'])
    publication=json.loads(normalized_path.read_text(encoding='utf-8'))
    snapshot=SnapshotManifest.from_dict(publication['contract'])
    window_end=utc_datetime(config['window_end'],'window_end')
    candidates=[]
    labels=[]
    with _label_reader(snapshot,view.cutoff,window_end,path) as (bounded_view,complete,build):
        for candidate in build_candidate_sets(bounded_view,sorted(complete)):
            candidates.append(candidate)
            labels.append(build(candidate))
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
        'inputs':{record_path(p,root):_sha(p.read_bytes()) for p in (view_path,normalized_path)},
        'code_revision':revision.stdout.strip() if revision.returncode==0 else 'unversioned-fixture',
        'source_checksums':{str(p.relative_to(root)):_sha(p.read_bytes()) for folder,pattern in
            [('src','*.py'),('tests','*.py'),('configs','*.yaml')] for p in sorted((root/folder).rglob(pattern))},
        'runtime':{'python':platform.python_version(),'duckdb':duckdb.__version__},
        'lockfile_sha256':_sha((root/'uv.lock').read_bytes()) if (root/'uv.lock').exists() else None,
        'created_at':datetime.now(timezone.utc).isoformat(),'outputs':outputs}
    with (output/'manifest.json').open('x',encoding='utf-8') as stream:
        stream.write(_json(manifest)+'\n')
    return result
