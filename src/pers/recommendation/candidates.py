"""Cutoff-only candidates. This module never loads labels or normalized history."""
from collections.abc import Mapping
from datetime import timedelta
import json
from pathlib import Path
import tempfile

import duckdb

from pers.core.contracts import AsOfDataset, CandidateSet, require_text, utc_datetime
from pers.data.datasets import _json, _sha
from pers.data.temporal import _rows


def load_as_of(path: Path, *, include_events=True) -> AsOfDataset:
    path = path.resolve()
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if manifest.get('status') != 'complete' or manifest.get('artifact_kind') != 'as_of_development_views':
        raise ValueError('completed as-of manifest required')
    view = AsOfDataset(manifest['view_id'], manifest['snapshot_id'], manifest['cutoff'],
        manifest['observed_through'], manifest['policy_versions'],
        {name:path.parent/(name+'.parquet') for name in ('events','problems','contests')})
    _read_view(view,include_events=include_events)
    return view


def _read_view(view, *, include_events=True):
    from pers.core.provenance import _digest
    if not isinstance(view, AsOfDataset):
        raise ValueError('candidates require AsOfDataset, never labels or unfiltered snapshot')
    directory = view.views['events'].parent
    manifest = json.loads((directory/'manifest.json').read_text(encoding='utf-8'))
    random_view = (manifest.get('artifact_kind')=='random_pair_feature_views'
        and manifest.get('protocol_kind')=='random-ac-pairs-v1'
        and view.policy_versions.get('random_mask')=='random-ac-pairs-v1')
    chronological_policy = 'per-user-chronological-ac-pairs-v1'
    chronological_view = (manifest.get('artifact_kind')=='chronological_pair_feature_views'
        and manifest.get('protocol_kind')==chronological_policy
        and view.policy_versions.get('chronological_mask')==chronological_policy)
    masked_view = random_view or chronological_view
    if (manifest.get('status')!='complete' or (manifest.get('artifact_kind')!='as_of_development_views' and not masked_view)
            or manifest['view_id']!=view.view_id or manifest['snapshot_id']!=view.snapshot_id
            or utc_datetime(manifest['cutoff'],'cutoff')!=view.cutoff
            or utc_datetime(manifest['observed_through'],'observed_through')!=view.observed_through
            or manifest['policy_versions']!=dict(view.policy_versions)):
        raise ValueError('as-of contract mismatch')
    expected={name+'.parquet' for name in ('events','problems','contests')} | {
        'split-audit.json' if masked_view else 'temporal-audit.json'}
    if set(manifest['outputs'])!=expected:
        raise ValueError('unexpected as-of outputs')
    for name,digest in manifest['outputs'].items():
        if _digest(directory/name)!=digest:
            raise ValueError('as-of output checksum mismatch')
    for name,path in view.views.items():
        if path.resolve()!=(directory/(name+'.parquet')).resolve():
            raise ValueError('as-of view path mismatch')
    with duckdb.connect() as db:
        tables={name:_rows(db,path) for name,path in view.views.items() if name!='events' or include_events}
        if not include_events:
            future=db.execute('SELECT count(*) FROM read_parquet(?) WHERE event_time>=?::TIMESTAMPTZ',
                [str(view.views['events']),view.cutoff.isoformat()]).fetchone()[0]
            if future:raise ValueError('future event in as-of view')
            tables['events']=[]
    if any(utc_datetime(r['event_time'],'event_time')>=view.cutoff for r in tables['events']):
        raise ValueError('future event in as-of view')
    return tables


def build_candidates(as_of: AsOfDataset, user_id: str, filters: Mapping | None = None) -> CandidateSet:
    """Internal user IDs only; handle/account verification belongs to the service.

    Filters are a small metadata mapping until the P11 request adapter exists.
    """
    return _build_candidates(as_of,user_id,filters,_read_view(as_of))


def build_candidate_sets(as_of: AsOfDataset, user_ids):
    """Batch reads cutoff-only tables once; future histories are not accepted."""
    tables=_read_view(as_of,include_events=False)
    catalog = _candidate_catalog(as_of, tables)
    with tempfile.TemporaryDirectory(prefix='pers-candidates-') as working,duckdb.connect(str(Path(working)/'history.duckdb')) as db:
        db.execute("SET memory_limit='512MB'")
        db.execute('SET threads=1')
        db.execute('SET preserve_insertion_order=false')
        db.execute('''CREATE TABLE history AS SELECT DISTINCT user_id,verdict,problem_id
            FROM read_parquet(?) WHERE verdict IN ('OK','SKIPPED')''',[str(as_of.views['events'])])
        db.execute('CREATE INDEX candidate_users ON history(user_id)')
        for user_id in user_ids:
            rows=db.execute('SELECT verdict,problem_id FROM history WHERE user_id=?',[user_id]).fetchall()
            events=[dict(user_id=user_id,verdict=verdict,problem_id=pid) for verdict,pid in rows]
            yield _build_candidates(as_of,user_id,None,{'events':events},catalog=catalog)


def _build_candidates(as_of,user_id,filters,tables,*,catalog=None):
    require_text(user_id,'user_id')
    filters={} if filters is None else dict(filters)
    if set(filters)-{'tags','rating_min','rating_max'}:
        raise ValueError('unsupported candidate filters')
    tags=filters.get('tags',())
    if not isinstance(tags,(list,tuple)) or any(not isinstance(t,str) or not t for t in tags):
        raise ValueError('tags must be strings')
    lower,upper=filters.get('rating_min'),filters.get('rating_max')
    if any(value is not None and (type(value) is not int or value<0) for value in (lower,upper)):
        raise ValueError('rating bounds must be nonnegative integers')
    if lower is not None and upper is not None and lower>upper:
        raise ValueError('invalid rating range')
    tag_filter = set(tags)
    events=[r for r in tables['events'] if r['user_id']==user_id]
    solved={r['problem_id'] for r in events if r['verdict']=='OK'}
    skipped={r['problem_id'] for r in events if r['verdict']=='SKIPPED'}
    eligible, base_exclusions, base_counts = _candidate_catalog(as_of, tables) if catalog is None else catalog
    counts = dict(base_counts)
    exclusions = dict(base_exclusions)
    candidates = []
    for pid, problem in eligible.items():
        if pid in solved:
            counts['already_accepted'] += 1
            exclusions[pid] = 'already_accepted_before_cutoff'
        elif ((tag_filter and not tag_filter.intersection(problem['tags'] or []))
                or (lower is not None and problem['rating'] < lower)
                or (upper is not None and problem['rating'] > upper)):
            counts['filtered'] += 1
            exclusions[pid] = 'metadata_filter'
        else:
            candidates.append(pid)
    ids = tuple(candidates)
    sensitivity = tuple(pid for pid in ids if pid not in skipped) if skipped else ids
    counts.update(user_candidates=len(ids),sensitivity_candidates=len(sensitivity))
    identity=_sha(_json([as_of.view_id,user_id,ids,sensitivity,filters]).encode())
    return CandidateSet(identity,user_id,as_of.view_id,as_of.snapshot_id,as_of.cutoff,
                        ids,sensitivity,exclusions,counts)


def _candidate_catalog(as_of, tables):
    """Validate and partition the problem catalog once for the cutoff."""
    contests={r['contest_id']:r for r in tables['contests']}
    counts=dict(catalog=0,practice_confirmed=0,practice_unknown=0,practice_excluded=0,
                missing_rating=0,global_candidates=0,already_accepted=0,filtered=0,
                user_candidates=0,sensitivity_candidates=0)
    eligible={}
    exclusions={}
    seen=set()
    for problem in tables['problems']:
        pid=problem['problem_id']
        if pid in seen:
            raise ValueError('duplicate catalog problem')
        seen.add(pid)
        if (problem['source_kind']!='wayback'
                or utc_datetime(problem['available_time'],'metadata availability')>=as_of.cutoff):
            raise ValueError('catalog metadata is not historical')
        counts['catalog']+=1
        contest=contests.get(problem['contest_id'])
        if (contest is None or contest['start_time'] is None or contest['duration_seconds'] is None
                or contest['duration_seconds']<=0):
            status='unknown'
        else:
            end=utc_datetime(contest['start_time'],'contest start')+timedelta(seconds=contest['duration_seconds'])
            status='confirmed' if end<as_of.cutoff else 'excluded'
        counts['practice_'+status]+=1
        if status!='confirmed':
            exclusions[pid]='practice_'+status
        elif problem['rating'] is None:
            counts['missing_rating']+=1
            exclusions[pid]='missing_rating'
        else:
            counts['global_candidates']+=1
            eligible[pid]=problem
    if sum(counts['practice_'+s] for s in ('confirmed','unknown','excluded'))!=counts['catalog']:
        raise ValueError('Practice partition does not reconcile')
    return dict(sorted(eligible.items())), exclusions, counts
