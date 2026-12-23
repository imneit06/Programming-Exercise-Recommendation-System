"""Supplementary random AC-pair benchmark. Never reads temporal Test labels.

Feature views retain actual event times, bounded by the original Test cutoff;
their random masking is explicit and is not a historical temporal split.
"""
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from pers.core.provenance import source_root as _source_root, source_files
import shutil

import duckdb
import yaml

from pers.core.contracts import AsOfDataset, CandidateSet
from pers.core.paths import config_root, resolve_path
from pers.core.provenance import _digest
from pers.recommendation.candidates import _build_candidates, _read_view, load_as_of

POLICY = 'random-ac-pairs-v1'
CHRONOLOGICAL_POLICY = 'per-user-chronological-ac-pairs-v1'
STAGES = {'validation': {'train'}, 'test': {'train', 'validation'}}
BENCHMARK_KINDS = {POLICY: 'random_ac_pair_benchmark', CHRONOLOGICAL_POLICY: 'chronological_ac_pair_benchmark'}
FEATURE_KINDS = {POLICY: 'random_pair_feature_views', CHRONOLOGICAL_POLICY: 'chronological_pair_feature_views'}


def execution_stages(values=None):
    """Explicit stage scope; old recipes default to the original two-stage run."""
    if values is None:
        return tuple(STAGES)
    if not isinstance(values,list) or tuple(values) not in (('validation',),('test',),('validation','test')):
        raise ValueError('stages must be validation, test, or validation followed by test')
    return tuple(values)


def write_json(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def partition_pairs(pairs, seed):
    """70/15/15 per user; SHA ordering avoids dependency on input/NumPy versions."""
    if type(seed) is not int or seed < 0:
        raise ValueError('split seed must be a nonnegative integer')
    groups = defaultdict(list)
    seen = set()
    for user, problem in pairs:
        if (user, problem) in seen:
            raise ValueError('duplicate positive pair')
        seen.add((user, problem))
        groups[user].append(problem)
    result = {}
    for user, problems in sorted(groups.items()):
        problems.sort(key=lambda pid: (hashlib.sha256(json.dumps(
            [POLICY, seed, user, pid], separators=(',', ':')).encode()).digest(), pid))
        n = len(problems)
        if n < 3:
            counts = [1, 0, n-1]
        else:
            # Exact integer largest remainder, ties Train -> Validation -> Test.
            weights = [70, 15, 15]
            counts = [n*w//100 for w in weights]
            order = sorted(range(3), key=lambda i: (-(n*weights[i] % 100), i))
            for i in order[:n-sum(counts)]:
                counts[i] += 1
            for i in range(3):
                if counts[i] == 0:
                    donor = max(range(3), key=lambda j: counts[j])
                    counts[donor] -= 1
                    counts[i] += 1
        offset = 0
        for split, count in zip(('train', 'validation', 'test'), counts):
            for pid in problems[offset:offset+count]:
                result[user, pid] = split
            offset += count
    return result


def prepare_views(source, catalog_view, users, destination, dataset_id, split_seed, *, provenance=None, verify=lambda:None):
    """Prepare a new immutable benchmark; source inputs have already been pinned."""
    destination = Path(destination)
    if destination.exists():
        raise ValueError('random dataset folder already exists')
    users = tuple(users)
    if not users or len(users) != len(set(users)) or any(not isinstance(u,str) or not u for u in users):
        raise ValueError('unique nonempty cohort required')
    if source.snapshot_id != catalog_view.snapshot_id or source.cutoff < catalog_view.cutoff:
        raise ValueError('random source/catalog mismatch')
    _read_view(source, include_events=False)
    tables = _read_view(catalog_view, include_events=False)
    global_set = _build_candidates(catalog_view, 'catalog-only', None, tables)
    catalog = global_set.problem_ids
    with duckdb.connect() as db:
        db.execute('SET threads=1')
        db.execute("SET memory_limit='512MB'")
        db.execute('CREATE TABLE events AS SELECT * FROM read_parquet(?)', [str(source.views['events'])])
        pairs = db.execute("SELECT DISTINCT user_id,problem_id FROM events WHERE train_activity_eligible AND verdict='OK'").fetchall()
        universe = set(catalog)
        cohort = set(users)
        assignment = partition_pairs(((u,p) for u,p in pairs if u in cohort and p in universe), split_seed)
        destination.mkdir(parents=True)
        write_json(destination/'users.json', users)
        write_json(destination/'catalog.json', catalog)
        rows = [dict(user_id=u, problem_id=p, split=s) for (u,p),s in sorted(assignment.items())]
        write_json(destination/'assignments.json', rows)
        db.execute('CREATE TABLE assignment (user_id VARCHAR, problem_id VARCHAR, split VARCHAR)')
        if rows:
            db.executemany('INSERT INTO assignment VALUES (?,?,?)', [(r['user_id'],r['problem_id'],r['split']) for r in rows])
        db.execute('CREATE TABLE cohort (user_id VARCHAR)')
        db.executemany('INSERT INTO cohort VALUES (?)', [(u,) for u in users])
        stages = {}
        for stage, retained in STAGES.items():
            directory = destination/stage
            directory.mkdir()
            keep = sorted(retained)
            # Anti-join the PAIR, not just eligible AC events: remove failures and other activity types too.
            query = '''SELECT e.* FROM events e JOIN cohort c USING (user_id)
                LEFT JOIN assignment a USING (user_id,problem_id)
                WHERE a.split IS NULL OR a.split IN (''' + ','.join('?' for _ in keep) + ')'
            db.execute('CREATE OR REPLACE TEMP TABLE retained_events AS '+query, keep)
            db.execute('COPY retained_events TO ? (FORMAT PARQUET)', [str(directory/'events.parquet')])
            source_events=db.execute('SELECT count(*) FROM events JOIN cohort USING (user_id)').fetchone()[0]
            retained_events=db.execute('SELECT count(*) FROM retained_events').fetchone()[0]
            leaked=db.execute('''SELECT count(*) FROM retained_events JOIN assignment USING (user_id,problem_id)
                WHERE split NOT IN ('''+','.join('?' for _ in keep)+')',keep).fetchone()[0]
            if leaked:
                raise ValueError('heldout pair leaked into random features')
            for name in ('problems', 'contests'):
                shutil.copyfile(catalog_view.views[name], directory/(name+'.parquet'))
            counts = {s: sum(r['split']==s for r in rows) for s in ('train','validation','test')}
            audit = dict(protocol_kind=POLICY, stage=stage, positive_pairs=counts,
                source_cohort_events=source_events,retained_events=retained_events,
                removed_events=source_events-retained_events,heldout_pair_events_in_features=leaked,
                retained_splits=keep, all_submissions_of_heldout_pairs_removed=True,
                auxiliary_policy='failed-only and outside-catalog pairs retained; all-type AC excludes known solved',
                original_temporal_test_labels_loaded=False)
            write_json(directory/'split-audit.json', audit)
            policies = {**source.policy_versions, 'random_mask':POLICY}
            view_manifest = dict(status='complete', artifact_kind='random_pair_feature_views', protocol_kind=POLICY,
                view_id=dataset_id+'-'+stage, snapshot_id=source.snapshot_id, cutoff=source.cutoff.isoformat(),
                observed_through=source.observed_through.isoformat(), policy_versions=policies,
                outputs={p.name:_digest(p) for p in directory.iterdir()})
            write_json(directory/'manifest.json', view_manifest)
            # No artificial future timestamp or temporal LabelSet for random labels.
            labels = {u:[] for u in users}
            for (u,p),s in assignment.items():
                if s==stage:
                    labels[u].append(p)
            labels = {u:sorted(ids) for u,ids in labels.items()}
            write_json(destination/(stage+'-labels.json'), labels)
            stages[stage] = dict(view=stage+'/manifest.json', labels=stage+'-labels.json', audit=audit)
    manifest = dict(status='complete', artifact_kind='random_ac_pair_benchmark', protocol_kind=POLICY,
        dataset_id=dataset_id, split_seed=split_seed, ratios=[70,15,15], stages=stages,
        history_before=source.cutoff.isoformat(), catalog_cutoff=catalog_view.cutoff.isoformat(),
        snapshot_id=source.snapshot_id, original_temporal_test_labels_loaded=False,
        label_definition='held-out personal Contest + Practice Accepted pairs; not first-AC Practice',
        source_views={name:dict(path=str(view.views['events'].parent/'manifest.json'),
            sha256=_digest(view.views['events'].parent/'manifest.json')) for name,view in [('history',source),('catalog',catalog_view)]},
        provenance=provenance or {},
        outputs={p.relative_to(destination).as_posix():_digest(p) for p in destination.rglob('*') if p.is_file()})
    verify()
    write_json(destination/'manifest.json',manifest)
    return destination/'manifest.json'


def _manifest(path, *, policy=POLICY):
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf-8'))
    if (data.get('status')!='complete' or data.get('artifact_kind')!=BENCHMARK_KINDS[policy]
            or data.get('protocol_kind')!=policy):
        raise ValueError(f'completed benchmark required for {policy}')
    return path.parent, data


def _verified_file(directory, manifest, name):
    path = directory/name
    if not path.resolve().is_relative_to(directory.resolve()) or _digest(path)!=manifest['outputs'][name]:
        raise ValueError('random benchmark checksum mismatch')
    return path


def load_stage(path, stage, *, policy=POLICY):
    """Only masked history, users and fixed catalog; heldout label files stay unread."""
    if stage not in STAGES:
        raise ValueError('unsupported random stage')
    directory, manifest = _manifest(path, policy=policy)
    users = tuple(json.loads(_verified_file(directory,manifest,'users.json').read_text(encoding='utf-8')))
    catalog = tuple(json.loads(_verified_file(directory,manifest,'catalog.json').read_text(encoding='utf-8')))
    view_path = _verified_file(directory,manifest,stage+'/manifest.json')
    meta = json.loads(view_path.read_text(encoding='utf-8'))
    if (meta.get('artifact_kind')!=FEATURE_KINDS[policy] or meta.get('protocol_kind')!=policy
            or meta.get('snapshot_id')!=manifest['snapshot_id'] or meta.get('cutoff')!=manifest['history_before']
            or meta.get('view_id')!=manifest['dataset_id']+'-'+stage):
        raise ValueError('random stage contract mismatch')
    view = AsOfDataset(meta['view_id'],meta['snapshot_id'],meta['cutoff'],meta['observed_through'],
        meta['policy_versions'],{n:view_path.parent/(n+'.parquet') for n in ('events','problems','contests')})
    _read_view(view,include_events=False)
    with duckdb.connect() as db:
        solved = defaultdict(set)
        for u,p in db.execute("SELECT DISTINCT user_id,problem_id FROM read_parquet(?) WHERE verdict='OK'",
                [str(view.views['events'])]).fetchall():
            solved[u].add(p)
    candidates = []
    catalog_ids = set(catalog)
    # Reuse JSON-escaped catalog IDs while preserving the published identity bytes.
    encoded = {pid: json.dumps(pid) for pid in catalog}
    view_id = json.dumps(view.view_id)
    for user in users:
        accepted = solved[user]
        ids = tuple(p for p in catalog if p not in accepted) if accepted else catalog
        encoded_ids = ', '.join(map(encoded.__getitem__, ids))
        payload = f'[{view_id}, {json.dumps(user)}, [{encoded_ids}]]'
        identity = hashlib.sha256(payload.encode()).hexdigest()
        candidates.append(CandidateSet(identity,user,view.view_id,view.snapshot_id,view.cutoff,ids,ids,
            {p:'retained_history_accepted' for p in catalog_ids & accepted},
            dict(global_candidates=len(catalog),already_accepted=len(catalog)-len(ids),user_candidates=len(ids))))
    return view,users,candidates


@dataclass(frozen=True)
class RandomLabels:
    user_id: str
    candidate_set_id: str
    problem_ids: tuple[str,...]


def load_labels(path, stage, candidates, *, policy=POLICY):
    """Evaluator-only entry point, called after all stage rankings are materialized."""
    if stage not in STAGES:
        raise ValueError('unsupported random stage')
    directory, manifest = _manifest(path, policy=policy)
    body = json.loads(_verified_file(directory,manifest,stage+'-labels.json').read_text(encoding='utf-8'))
    if set(body) != {c.user_id for c in candidates}:
        raise ValueError('random labels/cohort mismatch')
    result = []
    for c in candidates:
        ids = tuple(body[c.user_id])
        if len(ids)!=len(set(ids)) or not set(ids)<=set(c.problem_ids):
            raise ValueError('random labels must be unique and inside candidates')
        result.append(RandomLabels(c.user_id,c.candidate_set_id,ids))
    return result


def prepare_config(config_path):
    """Pinned frozen cohort/source boundary: pre-original-Test history only."""
    config_path = Path(config_path).resolve()
    root = config_root(config_path)
    data = yaml.safe_load(config_path.read_text(encoding='utf-8'))
    expected={'schema_version','dataset_id','dataset_root','split_seed','frozen_manifest','history_manifest',
        'catalog_manifest','cohort','experiments_config','output_root','run_id'}
    if isinstance(data,dict) and 'stages' in data:
        expected.add('stages')
    if not isinstance(data,dict) or set(data)!=expected or data['schema_version']!='0.1':
        raise ValueError('invalid random preparation config')
    execution_stages(data.get('stages'))
    import re
    if not isinstance(data['dataset_id'],str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',data['dataset_id']):
        raise ValueError('invalid random dataset ID')
    pinned={config_path:_digest(config_path)}
    def ref(name):
        value = data[name]
        if not isinstance(value,dict) or set(value)!={'path','sha256'}:
            raise ValueError('invalid random reference '+name)
        path = resolve_path(root,value['path'])
        if _digest(path)!=value['sha256']:
            raise ValueError(name+' checksum mismatch')
        pinned[path]=value['sha256']
        return path
    frozen_path = ref('frozen_manifest')
    frozen = json.loads(frozen_path.read_text(encoding='utf-8'))
    if frozen.get('research_gate')!='PASS' or frozen.get('status')!='complete':
        raise ValueError('frozen source requires G2 PASS')
    history_path, catalog_path = ref('history_manifest'),ref('catalog_manifest')
    for path,key in [(history_path,'test_as_of_manifest'),(catalog_path,'train_as_of_manifest')]:
        if _digest(path)!=frozen['feature_inputs'][key]['sha256']:
            raise ValueError('source view is not pinned in frozen dataset')
    cohort_path = ref('cohort')
    if _digest(cohort_path)!=frozen['outputs']['cohort.json']:
        raise ValueError('cohort is not frozen')
    cohort = json.loads(cohort_path.read_text(encoding='utf-8'))
    history,catalog = load_as_of(history_path,include_events=False),load_as_of(catalog_path,include_events=False)
    from pers.core.contracts import utc_datetime
    if history.cutoff!=utc_datetime(frozen['cutoffs']['t_test'],'history boundary') or catalog.cutoff!=utc_datetime(frozen['cutoffs']['t_train'],'catalog boundary'):
        raise ValueError('source must stop before original temporal Test')
    target = resolve_path(root,data['dataset_root'])
    if not target.is_relative_to(root):
        raise ValueError('dataset output escapes workspace')
    ref('experiments_config')
    sources={p:_digest(p) for p in source_files()}
    def verify():
        if any(_digest(p)!=sha for p,sha in {**pinned,**sources}.items()):
            raise ValueError('random preparation inputs changed')
        _read_view(history,include_events=False)
        _read_view(catalog,include_events=False)
    return prepare_views(history,catalog,cohort['user_ids'],target,data['dataset_id'],data['split_seed'],
        provenance=dict(preparation_config=dict(path=str(config_path),sha256=pinned[config_path]),
            inputs={str(p):sha for p,sha in pinned.items()},
            source_checksums={str(p.relative_to(_source_root()/'src/pers')):sha for p,sha in sources.items()}),verify=verify)
