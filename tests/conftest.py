"""Shared synthetic fixtures; never real research data or experimental results."""
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path

import pytest
import yaml

from pers.data.datasets import prepare
from pers.data.temporal import prepare_as_of


def sha(body):
    return hashlib.sha256(body).hexdigest()


@pytest.fixture
def project_root():
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def inputs(tmp_path):
    raw = tmp_path / 'raw'
    (raw / 'responses').mkdir(parents=True)
    problem = {'contestId': 10, 'index': 'A', 'name': 'Fixture', 'rating': 1200, 'tags': ['dp']}
    submission = {'id': 1, 'creationTimeSeconds': 1700000000, 'problem': problem,
                  'verdict': 'OK', 'author': {'participantType': 'PRACTICE', 'members': [{'handle': 'Alice'}]}}
    requests = []

    def add(method, result, observed='2026-01-01T00:00:00Z', params=None):
        body = json.dumps({'status': 'OK', 'result': result}).encode()
        compressed = gzip.compress(body)
        index = str(len(requests))
        (raw / 'responses' / (index + '.gz')).write_bytes(compressed)
        requests.append({'request_id': index, 'method': method, 'params': params or {},
                         'outcome': 'ok', 'http_status': 200, 'raw_path': 'responses/' + index + '.gz',
                         'received_at': observed, 'sha256': sha(compressed), 'body_sha256': sha(body)})

    add('user.status', [submission, submission], params={'handle': 'Alice'})
    add('user.status', [dict(submission, verdict='WRONG_ANSWER')], '2026-01-02T00:00:00Z', {'handle': 'Alice'})
    add('contest.list', [{'id': 10, 'startTimeSeconds': 1690000000, 'durationSeconds': 7200}])
    add('problemset.problems', {'problems': [dict(problem, rating=3000)]})
    manifest = {'manifest_id': 'raw-fixture', 'run_id': 'fixture', 'status': 'complete',
                'config_hash': 'a' * 64, 'requests': requests,
                'users': {'Alice': {'status': 'complete', 'observed_ids': [1]}}}
    manifest_path = raw / 'manifest.json'
    manifest_path.write_text(json.dumps(manifest))
    archive_body = json.dumps({'status': 'OK', 'result': {'problems': [problem]}}).encode()
    archive = tmp_path / 'snapshot.gz'
    archive.write_bytes(gzip.compress(gzip.compress(archive_body)))
    config = {'schema_version': '0.1', 'policy_id': 'temporal-evidence-v1',
              'raw_manifest': str(manifest_path), 'output_root': str(tmp_path / 'processed'),
              'snapshot_id': 'fixture', 'reference_cutoff': '2025-01-01T00:00:00Z',
              'metadata_snapshots': [{'path': str(archive), 'timestamp': '20241116133254',
                                      'observed_at': '2026-01-03T00:00:00Z', 'cdx_digest': 'FIXTURE',
                                      'stored_sha256': sha(archive.read_bytes()), 'body_sha256': sha(archive_body)}]}
    path = tmp_path / 'normalization.yaml'

    def save():
        manifest_path.write_text(json.dumps(manifest))
        path.write_text(yaml.safe_dump(config))
        return path

    save()
    return config, manifest, save



@pytest.fixture
def case(inputs, tmp_path):
    config, raw, raw_save = inputs
    raw_root = Path(config['raw_manifest']).parent
    counter = 0

    def replace(record, result):
        body = json.dumps({'status':'OK','result':result}).encode()
        path = raw_root/record['raw_path']
        path.write_bytes(gzip.compress(body))
        record.update(sha256=sha(path.read_bytes()),body_sha256=sha(body))

    for record in raw['requests']:
        if record['method']=='user.status':
            replace(record, [])

    archive = config['metadata_snapshots'][0]
    problems = [dict(contestId=10,index=index,name='fixture',rating=1200,tags=['dp']) for index in 'ABCDE']

    def event(sid=1, problem='10/A', when='2025-02-01T00:00:00Z', verdict='OK', ptype='PRACTICE', team=False):
        cid, index = problem.split('/')
        sub = dict(id=sid, creationTimeSeconds=int(datetime.fromisoformat(when.replace('Z','+00:00')).timestamp()),
                   problem={'contestId':int(cid),'index':index}, verdict=verdict,
                   author={'participantType':ptype,'members':[{'handle':'Alice'}]})
        if team:
            sub['author'].update(teamId=42,members=[{'handle':'Bob'},{'handle':'Alice'}])
        record = raw['requests'][0]
        payload = json.loads(gzip.decompress((raw_root/record['raw_path']).read_bytes()))
        replace(record,payload['result']+[sub])

    def make():
        nonlocal counter
        counter += 1
        archive_body = json.dumps({'status':'OK','result':{'problems':problems}}).encode()
        Path(archive['path']).write_bytes(gzip.compress(gzip.compress(archive_body)))
        archive.update(stored_sha256=sha(Path(archive['path']).read_bytes()),body_sha256=sha(archive_body))
        ids = {s['id'] for r in raw['requests'] if r['method']=='user.status'
               for s in json.loads(gzip.decompress((raw_root/r['raw_path']).read_bytes()))['result']}
        raw['users']['Alice']['observed_ids'] = sorted(ids)
        config['snapshot_id'] = f'normalized-{counter}'
        snapshot = prepare(raw_save())
        temporal = dict(schema_version='0.1',policy_id='temporal-evidence-v1',
            normalized_manifest=str(Path(config['output_root'])/config['snapshot_id']/'manifest.json'),
            output_root=str(tmp_path/'asof'),view_id=f'view-{counter}',cutoff='2025-01-01T00:00:00Z',
            observed_through='2026-01-04T00:00:00Z')
        temporal_path = tmp_path/'temporal.yaml'
        temporal_path.write_text(yaml.safe_dump(temporal))
        view,_ = prepare_as_of(temporal_path)
        policy = dict(schema_version='0.1',policy_id='temporal-evidence-v1',
            as_of_manifest=str(tmp_path/'asof'/temporal['view_id']/'manifest.json'),
            normalized_manifest=temporal['normalized_manifest'],window_end='2025-07-01T00:00:00Z',
            output_root=str(tmp_path/'runs'),run_id=f'run-{counter}')
        policy_path = tmp_path/'p04.yaml'
        policy_path.write_text(yaml.safe_dump(policy))
        return snapshot,view,policy_path

    user = 'u_'+sha(b'Alice')[:24]
    return user,event,make,problems,raw,replace



def file_sha(path):
    return sha(path.read_bytes())


@pytest.fixture
def freeze_case(case, tmp_path):
    from pers.evaluation.labels import run_development
    user, add, make, *_ = case
    add(when='2024-12-01T00:00:00Z')
    add(2, problem='10/B')
    snapshot, train, p04 = make()
    audit = run_development(p04)
    p04config = yaml.safe_load(p04.read_text())
    normalized = Path(p04config['normalized_manifest'])
    validation = Path(p04config['output_root'])/audit['run_id']/'manifest.json'
    temporal = yaml.safe_load((tmp_path/'temporal.yaml').read_text())
    temporal.update(view_id='fixture-test-cutoff', cutoff='2025-07-01T00:00:00Z')
    test_config = tmp_path/'test-cutoff.yaml'
    test_config.write_text(yaml.safe_dump(temporal))
    test_view, _ = prepare_as_of(test_config)
    cohort = tmp_path/'cohort.json'
    cohort.write_text(json.dumps(dict(schema_version='0.1', cohort_id='synthetic',
                                     user_ids=[user], selection_basis='synthetic pre-cutoff cohort')))
    policy = tmp_path/'study-policy.json'
    policy.write_text(json.dumps(dict(schema_version='0.1', policy_id='synthetic-study-v1',
                                     rules={'scope':'fixture only; not an actual scientific decision'})))
    protocol = dict(schema_version='0.1', protocol_version='synthetic-v1', state='locked',
        evaluation_mode='historical_temporal',
        cutoffs=dict(t_train='2025-01-01T00:00:00Z',t_test='2025-07-01T00:00:00Z',t_end='2025-09-01T00:00:00Z'),
        gate=dict(status='PASS',review_reference=str(tmp_path/'gate-review.json'),
                  thresholds=dict(coverage_min=0.5,candidates_per_user_min=1,users_min=1,practice_labels_min=1)),
        g2_review_reference=str(tmp_path/'g2-review.json'))
    protocol_path = tmp_path/'protocol.yaml'
    def ref(path):
        return dict(path=str(path), sha256=file_sha(path))
    recipe = dict(schema_version='0.1',freeze_id='synthetic-freeze',output_root=str(tmp_path/'frozen'),
        normalized_manifest=ref(normalized),train_as_of_manifest=ref(train.views['events'].parent/'manifest.json'),
        test_as_of_manifest=ref(test_view.views['events'].parent/'manifest.json'),
        validation_manifest=ref(validation),cohort=ref(cohort),study_policy=ref(policy))
    recipe_path = tmp_path/'freeze-inputs.yaml'
    def approve():
        protocol_path.write_text(yaml.safe_dump(protocol))
        recipe_path.write_text(yaml.safe_dump(recipe))
        for kind, decision, path in [('gate_review','PASS',protocol['gate']['review_reference']),
                                     ('g2_review','APPROVED',protocol['g2_review_reference'])]:
            Path(path).write_text(json.dumps(dict(schema_version='0.1',kind=kind,decision=decision,
                reviewed_by='synthetic-reviewer',reviewed_at='2026-01-05T00:00:00Z',
                protocol_sha256=file_sha(protocol_path),freeze_inputs_sha256=file_sha(recipe_path))))
    approve()
    return snapshot,protocol_path,recipe_path,protocol,recipe,approve



@pytest.fixture
def validation_run(freeze_case, tmp_path):
    from pers.core.contracts import GateDecision
    from pers.data.freeze import freeze_protocol
    snapshot,protocol_path,inputs_path,_,recipe,_=freeze_case
    freeze_protocol(snapshot,protocol_path,GateDecision('PASS',(),True),inputs_path=inputs_path)
    frozen=Path(recipe['output_root'])/recipe['freeze_id']/'manifest.json'
    config=dict(schema_version='0.1',stage='validation',protocol_path=str(protocol_path),
        frozen_manifest=dict(path=str(frozen),sha256=file_sha(frozen)))
    path=tmp_path/'configs/g2/validation-run.yaml'
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(config))
    return path,config,freeze_case,frozen.parent
@pytest.fixture
def pending_protocol(tmp_path):
    """Synthetic unresolved declaration, independent of the approved live protocol."""
    import yaml

    path = tmp_path / 'pending-protocol.yaml'
    data = dict(schema_version='0.1', protocol_version=None, state='draft',
                evaluation_mode='historical_temporal',
                cutoffs=dict(t_train=None, t_test=None, t_end=None),
                gate=dict(status='PENDING', review_reference=None,
                          thresholds=dict(coverage_min=None, candidates_per_user_min=None,
                                          users_min=None, practice_labels_min=None)),
                g2_review_reference=None)
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    return path


@pytest.fixture
def make_as_of(tmp_path):
    """Factory for a published as-of view with several users, written straight to parquet (synthetic only).

    events: (user, problem_id, verdict, 'YYYY-MM-DD', train_activity_eligible); problems: dicts with
    problem_id and optional rating/tags; any other key becomes an extra integer column (used to prove that
    scorers ignore current-metadata counters).
    """
    import duckdb
    from pers.core.contracts import AsOfDataset
    from pers.data.datasets import SCHEMAS
    from pers.data.temporal import CONTEST_SCHEMA, EVENT_SCHEMA

    def make(events, problems, view_id='view-synthetic', snapshot_id='snapshot-synthetic'):
        directory = tmp_path / 'synthetic-asof' / view_id
        directory.mkdir(parents=True)
        when = '2024-06-01T00:00:00+00:00'
        problem_rows = [dict(contest_id=int(p['problem_id'].split('/')[0]), problem_index=p['problem_id'].split('/')[1],
                             name='fixture', available_time=when, observed_time=when, source_kind='wayback', **p)
                        for p in problems]
        contest_rows = [dict(contest_id=c, name='fixture', start_time='2024-01-01T00:00:00+00:00',
                             duration_seconds=7200, observed_time=when, available_time=when)
                        for c in sorted({row['contest_id'] for row in problem_rows})]
        event_rows = [dict(user_id=user, submission_id=number, problem_id=problem, event_time=day + 'T00:00:00+00:00',
                           observed_time=when, available_time=when, verdict=verdict,
                           participant_type='PRACTICE' if eligible else 'VIRTUAL', train_activity_eligible=eligible)
                      for number, (user, problem, verdict, day, eligible) in enumerate(events, 1)]
        problem_schema = {**SCHEMAS['problem_versions'],
                          **{key: 'BIGINT' for row in problem_rows for key in row if key not in SCHEMAS['problem_versions']}}
        with duckdb.connect() as db:
            for name, rows, schema in (('events', event_rows, EVENT_SCHEMA), ('problems', problem_rows, problem_schema),
                                       ('contests', contest_rows, CONTEST_SCHEMA)):
                db.execute(f'CREATE TABLE {name} (' + ', '.join(f'"{key}" {kind}' for key, kind in schema.items()) + ')')
                for row in rows:
                    db.execute(f'INSERT INTO {name} VALUES (' + ', '.join('?' for _ in schema) + ')',
                               [row.get(key) for key in schema])
                db.execute(f"COPY {name} TO '{(directory / (name + '.parquet')).as_posix()}' (FORMAT PARQUET)")
        (directory / 'temporal-audit.json').write_text('{}', encoding='utf-8')
        outputs = {name: sha((directory / name).read_bytes())
                   for name in ('events.parquet', 'problems.parquet', 'contests.parquet', 'temporal-audit.json')}
        policies = {'evidence': 'temporal-evidence-v1'}
        (directory / 'manifest.json').write_text(json.dumps(dict(
            status='complete', artifact_kind='as_of_development_views', view_id=view_id, snapshot_id=snapshot_id,
            cutoff='2025-01-01T00:00:00Z', observed_through='2026-01-04T00:00:00Z', policy_versions=policies,
            outputs=outputs)), encoding='utf-8')
        return AsOfDataset(view_id, snapshot_id, '2025-01-01T00:00:00Z', '2026-01-04T00:00:00Z', policies,
                           {name: directory / (name + '.parquet') for name in ('events', 'problems', 'contests')})

    return make



# Synthetic multi-user cohort for the experiment runner (P08d). Same chain as `validation_run`, but with four users:
#   Alice: train AC 10/A            label 10/B          Bob:   train AC 10/A, 10/C   label 10/D
#   Carol: train AC 10/C            label 10/B, 10/E    Dave:  train WRONG_ANSWER 10/A only (profile, no BPR factor)
#                                                              label 10/C
# Candidates (everything not Accepted before the cutoff): Alice B,C,D,E; Bob B,D,E; Carol A,B,D,E; Dave A,B,C,D,E.
MULTI_HISTORY = {
    'Alice': [('10/A', 'OK', '2024-12-01T00:00:00Z'), ('10/B', 'OK', '2025-02-01T00:00:00Z')],
    'Bob': [('10/A', 'OK', '2024-11-01T00:00:00Z'), ('10/C', 'OK', '2024-11-02T00:00:00Z'),
            ('10/D', 'OK', '2025-02-02T00:00:00Z')],
    'Carol': [('10/C', 'OK', '2024-11-03T00:00:00Z'), ('10/B', 'OK', '2025-02-03T00:00:00Z'),
              ('10/E', 'OK', '2025-02-04T00:00:00Z')],
    'Dave': [('10/A', 'WRONG_ANSWER', '2024-12-05T00:00:00Z'), ('10/C', 'OK', '2025-02-05T00:00:00Z')]}


@pytest.fixture
def multi_validation_run(inputs, tmp_path):
    """(guarded run config path, {handle: user_id}) over a four-user synthetic frozen dataset."""
    from pers.core.contracts import GateDecision
    from pers.data.freeze import freeze_protocol
    from pers.evaluation.labels import run_development

    config, raw, raw_save = inputs
    raw_root = Path(config['raw_manifest']).parent
    users = {handle: 'u_' + sha(handle.encode())[:24] for handle in MULTI_HISTORY}

    def write(path, result):
        body = json.dumps({'status': 'OK', 'result': result}).encode()
        path.write_bytes(gzip.compress(body))
        return dict(sha256=sha(path.read_bytes()), body_sha256=sha(body))

    for record in raw['requests']:
        if record['method'] == 'user.status':
            record.update(write(raw_root / record['raw_path'], []))
    first = next(record for record in raw['requests'] if record['method'] == 'user.status')
    sid = 0
    raw['users'] = {}
    for handle, history in MULTI_HISTORY.items():
        submissions = []
        for problem, verdict, when in history:
            sid += 1
            contest, index = problem.split('/')
            submissions.append(dict(id=sid, creationTimeSeconds=int(datetime.fromisoformat(when.replace('Z', '+00:00')).timestamp()),
                                    problem={'contestId': int(contest), 'index': index}, verdict=verdict,
                                    author={'participantType': 'PRACTICE', 'members': [{'handle': handle}]}))
        if handle == 'Alice':
            record = first
        else:
            number = str(len(raw['requests']))
            record = {'request_id': number, 'method': 'user.status', 'params': {'handle': handle}, 'outcome': 'ok',
                      'http_status': 200, 'raw_path': 'responses/' + number + '.gz', 'received_at': '2026-01-01T00:00:00Z'}
            raw['requests'].append(record)
        record.update(write(raw_root / record['raw_path'], submissions))
        raw['users'][handle] = {'status': 'complete', 'observed_ids': [s['id'] for s in submissions]}
    archive = config['metadata_snapshots'][0]
    archive_body = json.dumps({'status': 'OK', 'result': {'problems': [
        dict(contestId=10, index=index, name='fixture', rating=1200, tags=['dp']) for index in 'ABCDE']}}).encode()
    Path(archive['path']).write_bytes(gzip.compress(gzip.compress(archive_body)))
    archive.update(stored_sha256=sha(Path(archive['path']).read_bytes()), body_sha256=sha(archive_body))
    config['snapshot_id'] = 'normalized-multi'
    snapshot = prepare(raw_save())

    def publish(name, **changes):
        temporal = dict(schema_version='0.1', policy_id='temporal-evidence-v1',
                        normalized_manifest=str(Path(config['output_root']) / config['snapshot_id'] / 'manifest.json'),
                        output_root=str(tmp_path / 'asof'), view_id=name, cutoff='2025-01-01T00:00:00Z',
                        observed_through='2026-01-04T00:00:00Z')
        temporal.update(changes)
        path = tmp_path / (name + '.yaml')
        path.write_text(yaml.safe_dump(temporal))
        return temporal, prepare_as_of(path)[0]

    temporal, train = publish('view-multi')
    _, test_view = publish('view-multi-test', cutoff='2025-07-01T00:00:00Z')
    policy = dict(schema_version='0.1', policy_id='temporal-evidence-v1',
                  as_of_manifest=str(tmp_path / 'asof' / 'view-multi' / 'manifest.json'),
                  normalized_manifest=temporal['normalized_manifest'], window_end='2025-07-01T00:00:00Z',
                  output_root=str(tmp_path / 'runs'), run_id='run-multi')
    policy_path = tmp_path / 'p04-multi.yaml'
    policy_path.write_text(yaml.safe_dump(policy))
    audit = run_development(policy_path)
    cohort = tmp_path / 'cohort.json'
    cohort.write_text(json.dumps(dict(schema_version='0.1', cohort_id='synthetic', user_ids=list(users.values()),
                                      selection_basis='synthetic pre-cutoff cohort')))
    study = tmp_path / 'study-policy.json'
    study.write_text(json.dumps(dict(schema_version='0.1', policy_id='synthetic-study-v1',
                                     rules={'scope': 'fixture only; not an actual scientific decision'})))
    protocol = dict(schema_version='0.1', protocol_version='synthetic-v1', state='locked',
        evaluation_mode='historical_temporal',
        cutoffs=dict(t_train='2025-01-01T00:00:00Z', t_test='2025-07-01T00:00:00Z', t_end='2025-09-01T00:00:00Z'),
        gate=dict(status='PASS', review_reference=str(tmp_path / 'gate-review.json'),
                  thresholds=dict(coverage_min=0.5, candidates_per_user_min=1, users_min=1, practice_labels_min=1)),
        g2_review_reference=str(tmp_path / 'g2-review.json'))
    protocol_path = tmp_path / 'protocol.yaml'

    def ref(path):
        return dict(path=str(path), sha256=file_sha(path))

    recipe = dict(schema_version='0.1', freeze_id='synthetic-freeze', output_root=str(tmp_path / 'frozen'),
        normalized_manifest=ref(Path(policy['normalized_manifest'])),
        train_as_of_manifest=ref(train.views['events'].parent / 'manifest.json'),
        test_as_of_manifest=ref(test_view.views['events'].parent / 'manifest.json'),
        validation_manifest=ref(Path(policy['output_root']) / audit['run_id'] / 'manifest.json'),
        cohort=ref(cohort), study_policy=ref(study))
    recipe_path = tmp_path / 'freeze-inputs.yaml'
    protocol_path.write_text(yaml.safe_dump(protocol))
    recipe_path.write_text(yaml.safe_dump(recipe))
    for kind, decision, path in [('gate_review', 'PASS', protocol['gate']['review_reference']),
                                 ('g2_review', 'APPROVED', protocol['g2_review_reference'])]:
        Path(path).write_text(json.dumps(dict(schema_version='0.1', kind=kind, decision=decision,
            reviewed_by='synthetic-reviewer', reviewed_at='2026-01-05T00:00:00Z',
            protocol_sha256=file_sha(protocol_path), freeze_inputs_sha256=file_sha(recipe_path))))
    freeze_protocol(snapshot, protocol_path, GateDecision('PASS', (), True), inputs_path=recipe_path)
    frozen = Path(recipe['output_root']) / recipe['freeze_id'] / 'manifest.json'
    run = dict(schema_version='0.1', stage='validation', protocol_path=str(protocol_path),
               frozen_manifest=dict(path=str(frozen), sha256=file_sha(frozen)))
    path = tmp_path / 'configs/g2/validation-run.yaml'
    path.parent.mkdir(parents=True)
    path.write_text(yaml.safe_dump(run))
    return path, users


@pytest.fixture
def demo_sources(tmp_path, make_as_of, project_root):
    """Synthetic demo config (temporal + random_ac contexts over one tiny view); fixture data only, never research data."""
    import duckdb
    import numpy as np
    from pers.experiments.random_ac.preparation import prepare_views
    from pers.recommendation.candidates import _read_view

    # 12 problems in two contests; 'dp'-only and 'greedy'-only tags are present on purpose (tag variety for demo tests).
    tags = [['dp'], ['greedy'], ['math'], ['dp', 'greedy'], ['math', 'dp'], ['greedy', 'math']]
    problems = [dict(problem_id=f'{contest}/{index}', rating=800 + 100 * number, tags=tags[number % len(tags)])
                for contest in (10, 11) for number, index in enumerate('ABCDEF')]
    ids = [p['problem_id'] for p in problems]
    events = [('u_hist', p, 'OK', '2024-08-01', True) for p in ids[:10]]
    events += [('u_hist', ids[11], 'WRONG_ANSWER', '2024-07-01', True)]
    events += [('u_few', p, 'OK', '2024-08-02', True) for p in ids[:7]]
    events += [('u_few', ids[11], 'SKIPPED', '2024-07-02', True)]
    events += [('u_cold', ids[0], 'WRONG_ANSWER', '2024-08-03', True)]
    view = make_as_of(events, problems, view_id='demo-history')
    users = ['u_hist', 'u_few', 'u_cold']
    benchmark = prepare_views(view, view, users, tmp_path / 'random', 'fixture-random', 42)
    cohort = tmp_path / 'cohort.json'
    cohort.write_text(json.dumps(dict(schema_version='0.1', cohort_id='synthetic', user_ids=users)))

    # Factors follow the real trainer: users/items are the sorted users/problems with a train-eligible Accepted event in
    # the context's scoring view. Problems without one (11/E, 11/F here) are cold items for every CF user.
    rng = np.random.default_rng(0)
    scoring_events = dict(temporal=view.views['events'], random_ac=tmp_path / 'random/test/events.parquet')
    factor_files = {}
    for context, events_path in scoring_events.items():
        with duckdb.connect() as db:
            pairs = db.execute("SELECT DISTINCT user_id, problem_id FROM read_parquet(?) "
                               "WHERE train_activity_eligible AND verdict = 'OK'", [str(events_path)]).fetchall()
        factor_users, factor_items = sorted({u for u, _ in pairs}), sorted({p for _, p in pairs})
        for name in ('bpr', 'als') + (('time_bpr', 'time_als') if context == 'temporal' else ()):
            path = tmp_path / f'{context}-{name}.npz'
            np.savez_compressed(path, user_factors=rng.normal(size=(len(factor_users), 4)),
                                item_factors=rng.normal(size=(len(factor_items), 4)),
                                users=np.array(factor_users), items=np.array(factor_items))
            factor_files[context, name] = path

    aliases = tmp_path / 'aliases.parquet'
    rows = [('u_hist', 'Hist_User'), ('u_few', 'Few_User'), ('u_cold', 'Cold_User'),
            ('u_hist', 'Dup'), ('u_few', 'dup'), ('u_outside', 'Outsider')]
    with duckdb.connect() as db:
        db.execute('CREATE TABLE aliases (user_id VARCHAR, handle VARCHAR)')
        db.executemany('INSERT INTO aliases VALUES (?, ?)', rows)
        db.execute(f"COPY aliases TO '{aliases.as_posix()}' (FORMAT PARQUET)")

    def ref(path):
        return dict(path=str(path), sha256=file_sha(Path(path)))

    def configs(directory, profiles, content, hybrid):
        base = project_root / 'configs/experiments' / directory
        return dict(profiles_config=ref(base / profiles), content_config=ref(base / content),
                    hybrid_config=ref(project_root / 'configs/experiments' / hybrid))

    factors = {context: {name: ref(path) for (owner, name), path in factor_files.items() if owner == context}
               for context in scoring_events}
    temporal_dir = 'cf1000/temporal/p08-baselines-v1'
    random_dir = 'cf1000/temporal/cf1000-four-methods-full-v1'
    config = dict(
        schema_version='0.1', bundle_id='demo-fixture', output_root=str(tmp_path / 'bundles'),
        handle_aliases=ref(aliases),
        contexts=dict(
            temporal=dict(label='Temporal', description='Bối cảnh Temporal tổng hợp.',
                scoring_view=ref(view.views['events'].parent / 'manifest.json'), cohort=ref(cohort), factors=factors['temporal'],
                **configs(temporal_dir, 'profiles.yaml', 'content.yaml',
                          'cf5000/temporal/cf5000-historical-v2-six-methods-v1/hybrid.yaml')),
            random_ac=dict(label='Random AC', description='Bối cảnh Random AC tổng hợp.',
                benchmark=ref(benchmark), full_history_view=ref(view.views['events'].parent / 'manifest.json'),
                factors=factors['random_ac'],
                **configs(random_dir, 'profiles.yaml', 'content.yaml', random_dir + '/hybrid.yaml'))))
    path = tmp_path / 'demo.yaml'
    path.write_text(yaml.safe_dump(config), encoding='utf-8')
    return path
