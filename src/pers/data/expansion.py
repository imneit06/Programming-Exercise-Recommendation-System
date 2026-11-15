"""Separate raw expansion: offline selection plan, then one bounded batch.

No normalization, evaluator labels or integration with the frozen dataset.
New collection shares the proven pagination/retry implementation with legacy
collection, while preserving the legacy 300-user limit and fail-fast behavior.
"""
import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import random
import re
import time

import httpx
import yaml

from pers.core.contracts import utc_datetime
from pers.core.paths import config_root, record_path
from pers.data.ingestion import Collector, PilotConfig, CollectionError, BudgetExceeded, _json_bytes, _sha

BUDGET_KEYS = ('page_size','overlap','min_interval_seconds','max_attempts','timeout_seconds',
               'max_pages_per_scan','max_scans','max_requests','max_elapsed_seconds')
CONFIG_KEYS = ('schema_version','expansion_id','source_manifest','source_contest_id','train_cutoff',
               'expected_existing_users','additional_users','batch_size','seed','plan_root','raw_output_root','collector')
SOURCE_ROOT = Path(__file__).resolve().parents[3]


def _scope(additional, batch):
    if (type(additional) is not int or not 1 <= additional <= 4000 or type(batch) is not int
            or not 1 <= batch <= 500 or math.ceil(additional/batch) > 8):
        raise ValueError('expansion exceeds authorized 4000 users / 8 batches / 500 per batch')


def partition_population(rows, excluded, *, contest_id, cutoff_seconds, additional_users, batch_size, seed):
    _scope(additional_users, batch_size)
    blocked = {handle.casefold() for handle in excluded}
    population = {}
    for row in rows:
        handle, event = row.get('handle'), row.get('ratingUpdateTimeSeconds')
        if (not isinstance(handle,str) or not handle or handle != handle.strip()
                or row.get('contestId') != contest_id or type(event) is not int or not 0 < event < cutoff_seconds):
            continue
        key = handle.casefold()
        if key not in blocked:
            population[key] = min(population.get(key,handle),handle)
    if len(population) < additional_users:
        raise ValueError('eligible population smaller than requested expansion')
    selected = random.Random(seed).sample(sorted(population.values()), additional_users)
    return [selected[i:i+batch_size] for i in range(0,len(selected),batch_size)]


def _digest(path):
    return _sha(path.read_bytes())


def _read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def _write(path,data):
    with path.open('xb') as stream:
        stream.write(_json_bytes(data))


def _exact(data,keys):
    if not isinstance(data,dict) or set(data) != set(keys):
        raise ValueError('missing/unknown expansion config keys')


def _source_hashes():
    return {p.relative_to(SOURCE_ROOT).as_posix():_digest(p)
            for p in [Path(__file__).resolve(),Path(__file__).with_name('ingestion.py')]}


def _load(config_path):
    path = Path(config_path).resolve()
    root = config_root(path)
    data = yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact(data,CONFIG_KEYS)
    if data['schema_version'] != '0.1' or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,59}',data['expansion_id']):
        raise ValueError('invalid expansion ID/schema')
    _scope(data['additional_users'],data['batch_size'])
    if (type(data['expected_existing_users']) is not int or not 1 <= data['expected_existing_users'] <= 1000
            or data['expected_existing_users'] + data['additional_users'] > 5000):
        raise ValueError('invalid existing/target cohort size')
    if type(data['seed']) is not int or data['seed'] < 0 or type(data['source_contest_id']) is not int or data['source_contest_id'] <= 0:
        raise ValueError('invalid seed/contest')
    if utc_datetime(data['train_cutoff'],'train cutoff') != datetime(2025,5,1,tzinfo=timezone.utc):
        raise ValueError('this expansion keeps the approved 2025-05-01 cutoff')
    _exact(data['source_manifest'],('path','sha256'))
    if not re.fullmatch('[a-f0-9]{64}',data['source_manifest']['sha256']):
        raise ValueError('source manifest sha256 required')
    _exact(data['collector'],BUDGET_KEYS)
    plan_root = (root/data['plan_root']).resolve()
    raw_root = (root/data['raw_output_root']).resolve()
    if (not plan_root.is_relative_to(root/'data/collection-plans')
            or raw_root != root/'data/raw'/data['expansion_id']):
        raise ValueError('expansion outputs must remain in their separate workspace paths')
    # Validate operational caps before creating files or a client.
    ExpansionBatchConfig(run_id=data['expansion_id']+'-b01',output_root=raw_root,
        seed=data['seed'],sample_size=data['batch_size'],sampling_contest_id=data['source_contest_id'],
        **data['collector'],plan_path=plan_root/data['expansion_id']/'plan.json',plan_sha256='0'*64,batch_index=1)
    return path,root,data,plan_root/data['expansion_id'],raw_root


def _response(base,record):
    path = (base/record['raw_path']).resolve()
    if not path.is_relative_to((base/'responses').resolve()) or _digest(path) != record['sha256']:
        raise ValueError('sampling raw path/checksum mismatch')
    body = gzip.decompress(path.read_bytes())
    if _sha(body) != record['body_sha256']:
        raise ValueError('sampling raw body checksum mismatch')
    payload = json.loads(body)
    if payload.get('status') != 'OK' or not isinstance(payload.get('result'),list):
        raise ValueError('invalid sampling API envelope')
    return payload['result'],path


def build_plan(config_path):
    path,root,data,directory,raw_root = _load(config_path)
    if directory.exists() or raw_root.exists():
        raise ValueError('expansion plan/raw namespace already exists; use a new expansion ID')
    source = (root/data['source_manifest']['path']).resolve()
    if _digest(source) != data['source_manifest']['sha256']:
        raise ValueError('source manifest checksum mismatch')
    manifest = _read(source)
    users = manifest['users']
    excluded = manifest['sampling']['selected_handles']
    if (manifest['status'] != 'complete' or not manifest['raw_integrity_verified']
            or len(users) != data['expected_existing_users'] or any(u['status'] != 'complete' for u in users.values())
            or len(excluded) != len(users) or len({h.casefold() for h in excluded}) != len(users)
            or {h.casefold() for h in users} != {h.casefold() for h in excluded}
            or manifest['sampling']['contest_id'] != data['source_contest_id']):
        raise ValueError('existing cohort/source sampling is not verified')
    requests = manifest['requests']
    rating_records = [r for r in requests if r['outcome']=='ok' and r['method']=='contest.ratingChanges'
                      and r['params'].get('contestId')==data['source_contest_id']]
    contest_records = [r for r in requests if r['outcome']=='ok' and r['method']=='contest.list'
                       and r['params'].get('gym') in (False,'false')]
    if len(rating_records) != 1 or len(contest_records) != 1:
        raise ValueError('one unambiguous historical sampling response required')
    population,ratings_path = _response(source.parent,rating_records[0])
    contests,contests_path = _response(source.parent,contest_records[0])
    matching = [c for c in contests if c.get('id')==data['source_contest_id']]
    cutoff = int(utc_datetime(data['train_cutoff'],'cutoff').timestamp())
    if (len(matching)!=1 or type(matching[0].get('startTimeSeconds')) is not int
            or type(matching[0].get('durationSeconds')) is not int
            or matching[0]['startTimeSeconds'] <= 0 or matching[0]['durationSeconds'] <= 0
            or matching[0]['startTimeSeconds']+matching[0]['durationSeconds'] >= cutoff):
        raise ValueError('sampling contest not proven ended before cutoff')
    batches = partition_population(population,excluded,contest_id=data['source_contest_id'],cutoff_seconds=cutoff,
        additional_users=data['additional_users'],batch_size=data['batch_size'],seed=data['seed'])
    sources = {record_path(p,root):_digest(p) for p in [source,ratings_path,contests_path]}
    plan = dict(schema_version='0.1', artifact_kind='collection_selection_plan',status='complete',
        expansion_id=data['expansion_id'],config_sha256=_digest(path),
        expected_existing_users=len(users),additional_users=data['additional_users'],target_handle_count=len(users)+data['additional_users'],
        seed=data['seed'],source_contest_id=data['source_contest_id'],train_cutoff=data['train_cutoff'],
        excluded_handles=sorted(excluded),batches=[dict(index=i,handles=h) for i,h in enumerate(batches,1)],
        sources=sources,source_sha256=_source_hashes(),collector=data['collector'],
        research_gate='REVIEW_REQUIRED',
        limitations=['Rated-contest/current-visibility sampling bias; no current rating or future labels used for selection.',
                     'Case-insensitive known-handle exclusion is not proof against account renames; alias review still required.',
                     'Selection plan complete does not mean histories collected, temporal evidence verified or new G2 PASS.'])
    directory.mkdir(parents=True)
    _write(directory/'plan.json',plan)
    _write(directory/'manifest.json',dict(artifact_kind='collection_selection_plan',status='complete',
        created_at=datetime.now(timezone.utc).isoformat(),outputs={'plan.json':_digest(directory/'plan.json')},
        inputs={record_path(path,root):_digest(path),**sources},source_sha256=_source_hashes()))
    return directory/'plan.json'


@dataclass(frozen=True)
class ExpansionBatchConfig(PilotConfig):
    MAX_SAMPLE_SIZE = 500
    plan_path: Path
    plan_sha256: str
    batch_index: int

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self,'plan_path',Path(self.plan_path).resolve())
        if (type(self.batch_index) is not int or not 1 <= self.batch_index <= 8
                or not re.fullmatch('[a-f0-9]{64}',self.plan_sha256)):
            raise ValueError('invalid plan/batch reference')
        if (self.max_requests > 4000 or self.max_elapsed_seconds > 10800 or self.max_attempts > 3
                or self.max_scans > 3 or self.max_pages_per_scan > 100 or self.page_size > 500
                or self.timeout_seconds > 30 or self.min_interval_seconds < 2.1):
            raise ValueError('collection exceeds bounded expansion budget')

    def to_dict(self):
        data = super().to_dict()
        root = getattr(self,'_record_root',None)
        data['plan_path'] = record_path(self.plan_path,root) if root is not None else str(self.plan_path)
        return data


class ExpansionCollector(Collector):
    def __init__(self,config,*,plan,**kwargs):
        self.plan = plan
        self.prior_elapsed = 0.0
        super().__init__(config,**kwargs)
        self.prior_elapsed = float(self.checkpoint.get('expansion_elapsed_seconds',0))
        if self.prior_elapsed >= config.max_elapsed_seconds or len(self.checkpoint['requests']) >= config.max_requests:
            raise BudgetExceeded('batch budget already exhausted; review required, not automatic resume')
        self._save()

    def _validate_checkpoint(self):
        super()._validate_checkpoint()
        elapsed = self.checkpoint.get('expansion_elapsed_seconds',0)
        if (type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed < 0
                or ('expansion_elapsed_seconds' not in self.checkpoint and self.checkpoint['requests'])):
            raise ValueError('invalid/missing cumulative expansion elapsed budget')

    def _save(self):
        self.checkpoint['expansion_elapsed_seconds'] = self.prior_elapsed+self.monotonic()-self.started
        super()._save()

    def _budget(self):
        super()._budget()
        if self.prior_elapsed+self.monotonic()-self.started >= self.config.max_elapsed_seconds:
            raise BudgetExceeded('batch cumulative elapsed budget exhausted')

    def _sample(self):
        expected = self.plan['batches'][self.config.batch_index-1]['handles']
        if self.checkpoint['sampling']:
            if self.checkpoint['sampling']['selected_handles'] != expected:
                raise ValueError('resume cohort differs from frozen expansion plan')
        else:
            self.checkpoint['sampling'] = dict(method='seeded_pre_cutoff_contest_expansion_v1',
                seed=self.config.seed,contest_id=self.config.sampling_contest_id,
                selected_handles=expected,plan_sha256=self.config.plan_sha256,
                scope='supplementary_raw_only; alias/temporal/completeness review pending')
            self._save()
        return expected

    def _collect_user(self,handle):
        try:
            super()._collect_user(handle)
        except BudgetExceeded:
            raise
        except CollectionError as error:
            self._budget()  # scan_user may have caught a global BudgetExceeded
            state = self.checkpoint['users'].setdefault(handle,dict(status='partial',observed_ids=[],
                verified_ids=[],restart_count=0,scans=[],warnings=[]))
            state['status']='partial'
            state['warnings']=sorted(set(state['warnings']+[str(error)]))
            self.checkpoint['errors'].append(dict(user=handle,message=str(error)))
            self._save()

    def _completion_status(self):
        handles = self.checkpoint['sampling']['selected_handles']
        return 'complete' if all(self.checkpoint['users'].get(h,{}).get('status')=='complete' for h in handles) else 'partial'

    def _provenance(self):
        data = super()._provenance()
        data.update(submission_scan_policy=data['collector_policy'],
            collector_policy='bounded-expansion-two-stable-scans-v1',
            user_failure_policy='continue_remaining_users_with_partial_flag',
            elapsed_budget_policy='cumulative_checkpoint_no_automatic_renewal',
            selection_plan_sha256=self.config.plan_sha256)
        return data

    def _publication_details(self):
        return dict(elapsed_seconds_cumulative=self.prior_elapsed+self.monotonic()-self.started,
            selection_plan_sha256=self.config.plan_sha256,batch_index=self.config.batch_index,
            limitations=[
                'complete means observed scope and two stable ID scans, not guaranteed platform history',
                'metadata/verdict observed at crawl time; historical availability not established',
                'max_requests and recorded active max_elapsed_seconds are cumulative across batch invocations',
                'no training, evaluation, source code or statement collection',
                'known-handle exclusion does not resolve account renames; expanded G2 review pending'])


def collect_batch(config_path,batch_index,*,resume=False,client=None,monotonic=time.monotonic,sleep=time.sleep):
    path,root,data,directory,raw_root = _load(config_path)
    plan_path = directory/'plan.json'
    publication = _read(directory/'manifest.json')
    if publication['status']!='complete' or _digest(plan_path)!=publication['outputs']['plan.json']:
        raise ValueError('expansion plan checksum/status mismatch')
    plan = _read(plan_path)
    if plan['config_sha256'] != _digest(path) or plan['source_sha256'] != _source_hashes():
        raise ValueError('expansion config/source changed after plan')
    for name,digest in plan['sources'].items():
        if _digest((root/name).resolve()) != digest:
            raise ValueError('expansion source checksum changed')
    if type(batch_index) is not int or not 1 <= batch_index <= len(plan['batches']):
        raise ValueError('invalid batch index')
    batches = plan['batches']
    handles = [h.casefold() for batch in batches for h in batch['handles']]
    if (len(handles)!=data['additional_users'] or len(handles)!=len(set(handles))
            or set(handles)&{h.casefold() for h in plan['excluded_handles']}
            or any(len(batch['handles'])>data['batch_size'] or batch['index']!=i for i,batch in enumerate(batches,1))):
        raise ValueError('invalid/overlapping expansion cohort')
    config = ExpansionBatchConfig(run_id=f"{data['expansion_id']}-b{batch_index:02d}",output_root=raw_root,
        seed=data['seed'],sample_size=len(batches[batch_index-1]['handles']),sampling_contest_id=data['source_contest_id'],
        **data['collector'],plan_path=plan_path,plan_sha256=_digest(plan_path),batch_index=batch_index)
    object.__setattr__(config,'_record_root',root)
    checkpoint = raw_root/config.run_id/'checkpoint.json'
    if checkpoint.exists() and not resume:
        raise ValueError('batch checkpoint exists; inspect it and use --resume explicitly')
    if resume and not checkpoint.exists():
        raise ValueError('no checkpoint exists to resume')
    lock = root/'data/raw/.codeforces-expansion-network.lock'
    lock.parent.mkdir(parents=True,exist_ok=True)
    try:
        with lock.open('x',encoding='utf-8') as stream:
            stream.write(datetime.now(timezone.utc).isoformat())
    except FileExistsError as error:
        raise ValueError('another expansion collector or stale network lock; verify before recovery') from error
    try:
        # A different invocation may have created a checkpoint before this
        # process acquired the lock. Never turn a fresh command into resume.
        if checkpoint.exists() and not resume:
            raise ValueError('batch checkpoint exists; inspect it and use --resume explicitly')
        if resume and not checkpoint.exists():
            raise ValueError('no checkpoint exists to resume')
        with client or httpx.Client(headers={'User-Agent':'PERS-academic-expansion/0.1'},follow_redirects=False) as active:
            collector = ExpansionCollector(config,plan=plan,client=active,monotonic=monotonic,sleep=sleep)
            return collector.run()
    finally:
        lock.unlink()  # only the lock exclusively created by this invocation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('plan','collect'))
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--batch',type=int)
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    if args.action=='plan':
        if args.batch is not None or args.resume: parser.error('plan does not accept batch/resume')
        path=build_plan(args.config)
        plan=_read(path)
        print(json.dumps(dict(status='selection_planned',plan_path=str(path),new_handles=plan['additional_users'],
            target_handles=plan['target_handle_count'],batches=len(plan['batches']),network_requests=0)))
    else:
        if args.batch is None: parser.error('collect requires --batch')
        result = collect_batch(args.config,args.batch,resume=args.resume)
        report=_read(result.manifest_path)
        complete=sum(u['status']=='complete' for u in report['users'].values())
        selected=len(report['sampling']['selected_handles'])
        print(json.dumps(dict(status=result.status,manifest_path=str(result.manifest_path),request_count=result.request_count,
            selected_users=selected,complete_users=complete,partial_users=len(report['users'])-complete,
            not_attempted_users=selected-len(report['users']),elapsed_seconds_cumulative=report['elapsed_seconds_cumulative'])))
        raise SystemExit(0 if result.status=='complete' else 2)


if __name__=='__main__':
    main()
