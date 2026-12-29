"""Local demo API over a synthetic bundle: contract, validation errors, offline guarantees and CLI wiring."""
import json
from pathlib import Path
import socket
import sys
from types import SimpleNamespace

import warnings

import httpx
import pytest

with warnings.catch_warnings():  # Starlette warns once, at import, that TestClient's httpx backend is deprecated
    warnings.filterwarnings('ignore', message='Using `httpx` with `starlette.testclient` is deprecated')
    from starlette.testclient import TestClient

from pers.cli import main
from pers.demo.api import create_app
from pers.demo.bundle import MODELS, BundleError, package_demo
from pers.demo.runtime import DemoRuntime

RESPONSE_KEYS = {'result_mode', 'context', 'model', 'data_as_of', 'fallback_flags', 'candidates_after_filter',
                 'proficiency_estimate', 'challenge_band', 'items', 'profile'}
PROFILE_KEYS = {'global_proficiency', 'counts', 'skills', 'skill_tags', 'topic_preferences', 'topic_other_share',
                'rating_distribution', 'estimator', 'flags'}
ITEM_KEYS = {'problem_id', 'name', 'tags', 'rating', 'url', 'score_source', 'reasons', 'gap', 'band_position', 'breakdown'}


@pytest.fixture
def bundle_dir(demo_sources):
    return package_demo(demo_sources).parent


@pytest.fixture
def client(bundle_dir):
    return TestClient(create_app(bundle_dir))


def _post(client, **body):
    body = {'context': 'temporal', 'model': 'hybrid', 'k': 5, **body}
    return client.post('/api/recommendations', json=body)


def test_demo_info_shape(client):
    response = client.get('/api/demo')
    assert response.status_code == 200
    info = response.json()
    assert info['bundle_id'] == 'demo-fixture'
    assert [c['id'] for c in info['contexts']] == ['temporal', 'random_ac']
    for context in info['contexts']:
        assert context['default_model'] == 'hybrid'
        offered = [m for m in MODELS if context['id'] == 'temporal' or not m.startswith('time_')]
        assert [m['id'] for m in context['models']] == offered
        assert context['data_as_of'].endswith('Z')
        assert context['samples']
        assert all(set(s) == {'sample_id', 'label', 'group'} for s in context['samples'])
    assert info['tags'] and info['rating_range']['min'] <= info['rating_range']['max']


def test_api_and_offline_ranking_match(client):
    runtime = client.app.state.runtime
    info = client.get('/api/demo').json()
    for context in ('temporal', 'random_ac'):
        sample = info['contexts'][['temporal', 'random_ac'].index(context)]['samples'][0]['sample_id']
        for model in [m['id'] for m in info['contexts'][['temporal', 'random_ac'].index(context)]['models']]:
            for filters in ({}, {'tags': ['dp'], 'rating_min': 900}):
                body = dict(context=context, model=model, k=4, **filters)
                expected = {
                    'sample': runtime.recommend(context, model, runtime.resolve(context, handle=None, sample_id=sample), 4, filters),
                    'handle': runtime.recommend(context, model, 'u_hist', 4, filters),
                    'generic': runtime.recommend(context, model, None, 4, filters)}
                responses = {
                    'sample': _post(client, sample_id=sample, **body),
                    'handle': _post(client, handle='hist_USER', **body),
                    'generic': _post(client, **body)}
                for name, response in responses.items():
                    assert response.status_code == 200, response.text
                    result = response.json()
                    assert [i['problem_id'] for i in result['items']] == [i.problem_id for i in expected[name].items]
                    assert result['result_mode'] == expected[name].result_mode
                    assert result['candidates_after_filter'] == expected[name].candidates_after_filter


def test_response_matches_frontend_contract(client):
    result = _post(client, handle='Hist_User').json()
    assert set(result) == RESPONSE_KEYS
    assert result['result_mode'] in ('personalized', 'fallback') and result['items']
    assert result['data_as_of'].endswith('Z') and result['challenge_band'].keys() == {'low', 'high'}
    assert isinstance(result['proficiency_estimate'], int)
    for item in result['items']:
        assert set(item) == ITEM_KEYS
        assert isinstance(item['tags'], list) and isinstance(item['reasons'], list)
    generic = _post(client).json()
    assert generic['result_mode'] == 'generic_fallback' and generic['challenge_band'] is None
    assert all(i['gap'] is None and i['band_position'] is None for i in generic['items'])


def test_profile_is_whitelisted_and_only_for_known_users(client):
    result = _post(client, handle='Hist_User').json()
    profile = result['profile']
    assert set(profile) == PROFILE_KEYS
    assert profile['global_proficiency'] == result['proficiency_estimate']
    assert 'u_hist' not in json.dumps(profile) and 'hist_user' not in json.dumps(profile).lower()
    counts = profile['counts']
    assert counts['attempted'] - counts['accepted'] == counts['attempted_not_accepted'] >= 0
    assert _post(client).json()['profile'] is None
    assert _post(client, handle='nobody_here').json()['profile'] is None


def test_invalid_requests_are_422(client):
    valid = {'context': 'temporal', 'model': 'hybrid', 'k': 5}
    sample = client.get('/api/demo').json()['contexts'][0]['samples'][0]['sample_id']
    bad = [
        dict(k=0), dict(k=11), dict(k=2.5), dict(k='5'), dict(model='itemknn'), dict(context='other'), dict(handle='a b'),
        dict(handle='ab'), dict(handle='x' * 25), dict(handle='Hist_User', sample_id=sample), dict(sample_id='x' * 65),
        dict(rating_min=1200, rating_max=900), dict(rating_min=-1), dict(cutoff='2024-01-01'), dict(tags='dp'),
        dict(tags=['dp'] * 51)]
    for change in bad:
        response = client.post('/api/recommendations', json={**valid, **change})
        assert response.status_code == 422, change
        error = response.json()['error']
        assert error['code'] == 'invalid_request' and error['message'].startswith('Yêu cầu không hợp lệ'), change
    for content in (b'{', b'[]'):
        response = client.post('/api/recommendations', content=content, headers={'Content-Type': 'application/json'})
        assert response.status_code == 422
        assert response.json()['error'] == {'code': 'invalid_request',
                                            'message': 'Yêu cầu không hợp lệ: nội dung JSON không đúng định dạng.'}


def test_model_without_factors_in_context_is_422(client):
    response = _post(client, context='random_ac', model='time_bpr')
    assert response.status_code == 422 and response.json()['error']['code'] == 'invalid_request'


def test_sample_from_other_context_is_422(client):
    sample = client.get('/api/demo').json()['contexts'][0]['samples'][0]['sample_id']
    response = _post(client, context='random_ac', sample_id=sample)
    assert response.status_code == 422 and response.json()['error']['code'] == 'invalid_request'


def test_unknown_handle_returns_offline_domain_state(client):
    for handle in ('Nobody_Here', 'Outsider'):
        response = _post(client, handle=handle)
        assert response.status_code == 200
        result = response.json()
        assert result['result_mode'] == 'unavailable_offline' and result['items'] == []
        assert result['proficiency_estimate'] is None and result['challenge_band'] is None


def test_incompatible_bundle_is_503(bundle_dir):
    history = bundle_dir / 'temporal/history.parquet'
    data = history.read_bytes()
    history.write_bytes(data[:-9] + bytes([data[-9] ^ 1]) + data[-8:])
    client = TestClient(create_app(bundle_dir))
    for response in (client.get('/api/demo'), _post(client)):
        assert response.status_code == 503
        error = response.json()['error']
        assert error['code'] == 'bundle_unavailable' and error['message']
    assert TestClient(create_app(None)).get('/api/demo').status_code == 503


def test_info_failure_makes_bundle_unavailable(bundle_dir, monkeypatch):
    def broken(self):
        raise BundleError('no rated candidate problem in any context')

    monkeypatch.setattr(DemoRuntime, 'info', broken)
    client = TestClient(create_app(bundle_dir))
    assert client.app.state.runtime is None
    for response in (client.get('/api/demo'), _post(client)):
        assert response.status_code == 503 and response.json()['error']['code'] == 'bundle_unavailable'


def test_runtime_failures_keep_the_json_error_contract(client, monkeypatch):
    runtime = client.app.state.runtime

    def fail(error):
        def recommend(*args, **kwargs):
            raise error
        return recommend

    monkeypatch.setattr(runtime, 'recommend', fail(BundleError('bundle changed')))
    response = _post(client)
    assert response.status_code == 503
    assert response.json()['error']['code'] == 'bundle_unavailable' and 'bundle changed' in response.json()['error']['message']
    monkeypatch.setattr(runtime, 'recommend', fail(ValueError('boom')))
    response = _post(client)
    assert response.status_code == 500
    error = response.json()['error']
    assert error['code'] == 'internal_error' and error['message'].startswith('Lỗi nội bộ') and 'boom' not in error['message']


def test_unexpected_failure_is_logged_with_traceback(client, monkeypatch, caplog):
    def fail(*args, **kwargs):
        raise ValueError('boom-in-runtime')

    monkeypatch.setattr(client.app.state.runtime, 'recommend', fail)
    with caplog.at_level('ERROR', logger='pers.demo.api'):
        assert _post(client).status_code == 500
    records = [r for r in caplog.records if r.name == 'pers.demo.api' and r.exc_info]
    assert records and records[0].exc_info[0] is ValueError and 'boom-in-runtime' in str(records[0].exc_info[1])


def test_requests_never_call_network_or_train(client, monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError('forbidden during a request')

    send = httpx.Client.send
    monkeypatch.setattr(httpx.Client, 'send', lambda self, *a, **k: send(self, *a, **k) if isinstance(self, TestClient) else refuse())
    monkeypatch.setattr(socket, 'create_connection', refuse)
    for target in ('pers.models.bpr.train_bpr', 'pers.models.als.train_als', 'pers.demo.runtime.train_content',
                   'pers.demo.runtime.train_hybrid', 'pers.demo.runtime.train_popularity',
                   'implicit.cpu.bpr.BayesianPersonalizedRanking.fit', 'implicit.cpu.als.AlternatingLeastSquares.fit'):
        monkeypatch.setattr(target, refuse)
    for model in MODELS:
        assert _post(client, model=model, handle='Hist_User').status_code == 200
        assert _post(client, model=model, handle='Cold_User').status_code == 200


def test_static_mount_does_not_shadow_api(bundle_dir, tmp_path):
    static = tmp_path / 'dist'
    static.mkdir()
    (static / 'index.html').write_text('<html><body>demo-ui</body></html>', encoding='utf-8')
    client = TestClient(create_app(bundle_dir, static))
    page = client.get('/')
    assert page.status_code == 200 and 'demo-ui' in page.text
    assert client.get('/api/demo').json()['bundle_id'] == 'demo-fixture'
    assert _post(client).status_code == 200


def test_cli_package_demo_prints_manifest(demo_sources, capsys):
    assert main(['package-demo', '--config', str(demo_sources)]) == 0
    manifest = Path(capsys.readouterr().out.strip().split(': ', 1)[1])
    assert manifest.name == 'manifest.json' and json.loads(manifest.read_text(encoding='utf-8'))['status'] == 'complete'


def test_cli_rejects_archived_config(tmp_path):
    config = tmp_path / 'configs/archive/demo.yaml'
    config.parent.mkdir(parents=True)
    config.write_text('{}', encoding='utf-8')
    with pytest.raises(SystemExit) as stopped:
        main(['package-demo', '--config', str(config)])
    assert stopped.value.code == 2


def test_cli_serve_demo_rejects_bad_static_and_port(tmp_path, monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, 'uvicorn', SimpleNamespace(run=lambda *a, **k: pytest.fail('must not serve')))
    monkeypatch.setattr('pers.demo.api.create_app', lambda *a, **k: pytest.fail('must not build the app'))
    for extra, text in ((['--static', str(tmp_path / 'missing')], '--static'), (['--port', '0'], '--port'),
                        (['--port', '65536'], '--port'), (['--port', '-1'], '--port')):
        with pytest.raises(SystemExit) as stopped:
            main(['serve-demo', '--bundle', str(tmp_path), *extra])
        assert stopped.value.code == 2 and text in capsys.readouterr().err


def test_cli_serve_demo_binds_localhost(tmp_path, monkeypatch):
    calls, built = {}, {}

    def fake_run(app, **kwargs):
        calls.update(app=app, **kwargs)

    def fake_create(bundle, static=None):
        built.update(bundle=bundle, static=static)
        return SimpleNamespace(state=SimpleNamespace(bundle_error=None))

    monkeypatch.setitem(sys.modules, 'uvicorn', SimpleNamespace(run=fake_run))
    monkeypatch.setattr('pers.demo.api.create_app', fake_create)
    static = tmp_path / 'dist'
    static.mkdir()
    assert main(['serve-demo', '--bundle', str(tmp_path), '--static', str(static), '--port', '8123']) == 0
    assert calls['host'] == '127.0.0.1' and calls['port'] == 8123
    assert built == dict(bundle=tmp_path, static=static)
    assert main(['serve-demo', '--bundle', str(tmp_path)]) == 0
    assert calls['port'] == 8000
