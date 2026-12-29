"""Demo bundle packaging and loading on synthetic fixtures only (never real data or labels)."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import duckdb
import numpy as np
import pytest
import yaml

from pers.demo.bundle import BundleError, CONTEXTS, MODELS, handle_key, load_bundle, package_demo
from pers.recommendation.candidates import load_as_of


def test_package_writes_complete_manifest_and_loads(demo_sources):
    manifest_path = package_demo(demo_sources)
    bundle = load_bundle(manifest_path.parent)
    assert manifest_path.name == 'manifest.json'
    assert bundle.bundle_id == 'demo-fixture'
    assert set(bundle.contexts) == set(CONTEXTS) == {'temporal', 'random_ac'}
    assert MODELS == ('hybrid', 'bpr', 'time_bpr', 'als', 'time_als', 'content', 'popularity')
    cutoff = load_as_of(Path(yaml.safe_load(demo_sources.read_text(encoding='utf-8'))['contexts']['temporal']['scoring_view']['path'])).cutoff
    for context in CONTEXTS:
        info = bundle.manifest['contexts'][context]
        assert info['data_as_of'] == cutoff.isoformat() and info['seed'] == 0
        assert info['view_id'] and info['snapshot_id'] and info['candidate_rule'] and info['sample_rule']
    assert bundle.manifest['status'] == 'complete' and bundle.manifest['artifact_kind'] == 'prepared_demo_bundle'
    assert bundle.manifest['environment']['python']
    assert (bundle.manifest['contexts']['temporal']['band'], bundle.manifest['contexts']['random_ac']['band']) == (
        {'low': 0, 'high': 200}, {'low': 0, 'high': 400})
    temporal, random_ac = bundle.contexts['temporal'], bundle.contexts['random_ac']
    assert temporal.catalog_ids is None and temporal.profiles_config.name == 'profiles.yaml'
    assert set(temporal.users) == {'u_hist', 'u_few', 'u_cold'} and len(random_ac.catalog_ids) == 12
    assert set(temporal.factors) == {'bpr', 'als', 'time_bpr', 'time_als'}
    assert set(bundle.contexts['random_ac'].factors) == {'bpr', 'als'}
    assert temporal.view_manifest.name == 'manifest.json'
    assert 'random_ac/catalog.json' in bundle.manifest['outputs'] and 'temporal/catalog.json' not in bundle.manifest['outputs']
    benchmark = Path(yaml.safe_load(demo_sources.read_text(encoding='utf-8'))['contexts']['random_ac']['benchmark']['path'])
    pinned = json.loads(benchmark.read_text(encoding='utf-8'))['outputs']['catalog.json']
    assert bundle.manifest['outputs']['random_ac/catalog.json'] == pinned


def test_bundle_contains_no_label_files(demo_sources):
    directory = package_demo(demo_sources).parent
    names = [p.name.lower() for p in directory.rglob('*') if p.is_file()]
    assert names and not [n for n in names if 'label' in n or 'assignment' in n]


def test_tampered_bundle_is_rejected(demo_sources, tmp_path):
    directory = package_demo(demo_sources).parent
    load_bundle(directory)
    history = directory / 'temporal/history.parquet'
    original = history.read_bytes()
    history.write_bytes(original[:-9] + bytes([original[-9] ^ 1]) + original[-8:])
    with pytest.raises(BundleError, match='history.parquet'):
        load_bundle(directory)
    history.write_bytes(original)
    load_bundle(directory)
    (directory / 'temporal/users.json').unlink()
    with pytest.raises(BundleError, match='users.json'):
        load_bundle(directory)
    (directory / 'temporal/users.json').write_text('[]', encoding='utf-8')
    with pytest.raises(BundleError, match='users.json'):
        load_bundle(directory)


def test_unexpected_file_is_rejected(demo_sources):
    directory = package_demo(demo_sources).parent
    (directory / 'extra.txt').write_text('x', encoding='utf-8')
    with pytest.raises(BundleError, match='extra.txt'):
        load_bundle(directory)


def test_incomplete_bundle_is_rejected(demo_sources):
    directory = package_demo(demo_sources).parent
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    manifest['status'] = 'partial'
    (directory / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    with pytest.raises(BundleError, match='complete'):
        load_bundle(directory)
    (directory / 'manifest.json').unlink()
    with pytest.raises(BundleError, match='manifest.json'):
        load_bundle(directory)


def test_existing_bundle_directory_is_not_overwritten(demo_sources):
    manifest_path = package_demo(demo_sources)
    before = manifest_path.read_bytes()
    with pytest.raises(BundleError, match='already exists'):
        package_demo(demo_sources)
    assert manifest_path.read_bytes() == before


def test_failed_packaging_leaves_no_bundle(demo_sources, tmp_path):
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    config['contexts']['temporal']['factors']['bpr']['sha256'] = '0' * 64
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(BundleError, match='checksum'):
        package_demo(demo_sources)
    assert not (tmp_path / 'bundles/demo-fixture').exists()


def test_samples_follow_rule_and_hide_handles(demo_sources):
    bundle = load_bundle(package_demo(demo_sources).parent)
    for context in CONTEXTS:
        by_group = {s.group: s for s in bundle.contexts[context].samples}
        assert by_group['chưa có user factor'].user_id == 'u_cold'
        assert by_group['lịch sử nhiều'].user_id == 'u_hist' and by_group['lịch sử ít'].user_id == 'u_few'
        assert [s.sample_id for s in bundle.contexts[context].samples] == [f'{context}-a', f'{context}-b', f'{context}-c']
        assert [s.label for s in bundle.contexts[context].samples] == ['User mẫu A', 'User mẫu B', 'User mẫu C']
        assert bundle.manifest['contexts'][context]['sample_counts']['c'] == {'eligible': 1, 'selected': 1}
    text = ''.join((bundle.directory / name).read_text(encoding='utf-8').lower()
                   for name in ('handles.json', 'temporal/samples.json', 'random_ac/samples.json', 'manifest.json'))
    for handle in ('hist_user', 'few_user', 'cold_user', 'dup', 'outsider'):
        assert handle not in text
    assert bundle.handle_index[handle_key('hist_user')] == 'u_hist'
    assert bundle.handle_index[handle_key(' Few_User ')] == 'u_few'
    assert handle_key('Hist_User') == hashlib.sha256(b'hist_user').hexdigest()
    assert handle_key('outsider') not in bundle.handle_index


def test_sample_choice_is_deterministic_per_bundle_id(demo_sources):
    first = load_bundle(package_demo(demo_sources).parent).contexts['temporal'].samples
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    config['bundle_id'] = 'demo-fixture-2'
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    second = load_bundle(package_demo(demo_sources).parent).contexts['temporal'].samples
    assert [s.sample_id for s in first] == [s.sample_id for s in second]


def test_ambiguous_handle_key_is_excluded(demo_sources):
    bundle = load_bundle(package_demo(demo_sources).parent)
    assert handle_key('dup') not in bundle.handle_index
    assert bundle.manifest['ambiguous_handle_keys'] == 1


def test_random_history_comes_from_unmasked_view(demo_sources):
    bundle = load_bundle(package_demo(demo_sources).parent)
    full = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))['contexts']['random_ac']['full_history_view']['path']
    with duckdb.connect() as db:
        expected = set(db.execute("SELECT DISTINCT user_id, problem_id FROM read_parquet(?) WHERE verdict = 'OK' AND user_id = 'u_hist'",
                                  [str(Path(full).parent / 'events.parquet')]).fetchall())
        random_history = set(db.execute("SELECT user_id, problem_id FROM read_parquet(?) WHERE verdict = 'OK' AND user_id = 'u_hist'",
                                        [str(bundle.contexts['random_ac'].history)]).fetchall())
        masked = set(db.execute("SELECT DISTINCT user_id, problem_id FROM read_parquet(?) WHERE verdict = 'OK' AND user_id = 'u_hist'",
                                [str(bundle.contexts['random_ac'].view_manifest.parent / 'events.parquet')]).fetchall())
    assert len(expected) == 10 and expected == random_history and masked < expected


def test_history_keeps_only_accepted_and_skipped(demo_sources):
    bundle = load_bundle(package_demo(demo_sources).parent)
    with duckdb.connect() as db:
        verdicts = {v for (v,) in db.execute('SELECT DISTINCT verdict FROM read_parquet(?)',
                                             [str(bundle.contexts['temporal'].history)]).fetchall()}
        users = {u for (u,) in db.execute('SELECT DISTINCT user_id FROM read_parquet(?)',
                                          [str(bundle.contexts['temporal'].history)]).fetchall()}
    assert verdicts == {'OK', 'SKIPPED'} and users == {'u_hist', 'u_few'}


def test_band_mismatch_is_refused(demo_sources, tmp_path):
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    random_hybrid = config['contexts']['random_ac']['hybrid_config']
    config['contexts']['temporal']['hybrid_config'] = random_hybrid  # band 0/400 vs profiles 0/200
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(BundleError, match='band'):
        package_demo(demo_sources)
    assert not (tmp_path / 'bundles/demo-fixture').exists()


def test_bundle_module_never_loads_labels_or_network_clients():
    code = ('import sys, pers.demo.bundle\n'
            "assert 'pers.evaluation.labels' not in sys.modules\n"
            "assert 'httpx' not in sys.modules and 'pers.data.ingestion' not in sys.modules\n")
    result = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def _rewrite(directory, relative, text):
    """Replace a bundle file and keep the manifest checksum consistent, to reach deeper load checks."""
    (directory / relative).write_text(text, encoding='utf-8')
    manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
    manifest['outputs'][relative] = hashlib.sha256((directory / relative).read_bytes()).hexdigest()
    (directory / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')


def _repin(config, path):
    return dict(path=str(path), sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())


def test_full_history_view_must_be_the_pinned_history_view(demo_sources, make_as_of, tmp_path):
    other = make_as_of([('u_hist', '10/A', 'OK', '2024-08-01', True)],
                       [dict(problem_id='10/A', rating=800, tags=['dp'])], view_id='other-history')
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    config['contexts']['random_ac']['full_history_view'] = _repin(config, other.views['events'].parent / 'manifest.json')
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(BundleError, match='full_history_view.*pinned'):
        package_demo(demo_sources)
    assert not (tmp_path / 'bundles/demo-fixture').exists()


def test_samples_a_and_b_never_share_a_user(demo_sources):
    from pers.demo.bundle import _samples
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))['contexts']['temporal']
    view = load_as_of(Path(config['scoring_view']['path']))
    # One eligible CF user: ties make the A and B groups identical, yet one user never represents two groups.
    samples, counts = _samples('demo-fixture', 'temporal', view, ('u_hist', 'u_few', 'u_cold'), {'u_hist'},
                               Path(config['profiles_config']['path']))
    assert [s.user_id for s in samples if s.group == 'lịch sử nhiều'] == ['u_hist']
    assert not [s for s in samples if s.group == 'lịch sử ít']
    assert len({s.user_id for s in samples}) == len(samples)
    assert counts['b'] == {'eligible': 0, 'selected': 0}


def _write_factors(path, users, items):
    import numpy as np
    np.savez_compressed(path, user_factors=np.ones((len(users), 4)), item_factors=np.ones((len(items), 4)),
                        users=np.array(users), items=np.array(items))


@pytest.mark.parametrize('context', CONTEXTS)
@pytest.mark.parametrize('family', ('bpr', 'als'))
@pytest.mark.parametrize('wrong', ('users', 'items'))
def test_factors_must_belong_to_their_scoring_view(demo_sources, tmp_path, context, family, wrong):
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    spec = config['contexts'][context]['factors'][family]
    with np.load(spec['path']) as data:
        users, items = [str(u) for u in data['users']], [str(i) for i in data['items']]
    assert users == ['u_few', 'u_hist'] and len(items) >= 5
    swapped = tmp_path / 'swapped.npz'
    _write_factors(swapped, users[:-1] if wrong == 'users' else users, items if wrong == 'users' else items[:-1])
    config['contexts'][context]['factors'][family] = _repin(config, swapped)
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(BundleError, match=rf'{context}\.factors\.{family}.*scoring view'):
        package_demo(demo_sources)
    assert not (tmp_path / 'bundles/demo-fixture').exists()


def test_malformed_manifest_raises_bundle_error(demo_sources):
    directory = package_demo(demo_sources).parent
    original = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))

    def mutated(change):
        manifest = json.loads(json.dumps(original))
        change(manifest)
        (directory / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        with pytest.raises(BundleError):
            load_bundle(directory)

    mutated(lambda m: m.pop('bundle_id'))
    mutated(lambda m: m.update(contexts=[]))
    mutated(lambda m: m.update(outputs=[]))
    mutated(lambda m: m['contexts']['temporal'].update(label=5))
    mutated(lambda m: m['contexts'].pop('random_ac'))
    (directory / 'manifest.json').write_text(json.dumps(original), encoding='utf-8')
    load_bundle(directory)


def test_sample_user_outside_users_is_rejected(demo_sources):
    directory = package_demo(demo_sources).parent
    samples = json.loads((directory / 'temporal/samples.json').read_text(encoding='utf-8'))
    samples[0]['user_id'] = 'u_stranger'
    _rewrite(directory, 'temporal/samples.json', json.dumps(samples))
    with pytest.raises(BundleError, match='samples.json'):
        load_bundle(directory)


def test_users_json_must_be_a_list_of_strings_on_load(demo_sources):
    directory = package_demo(demo_sources).parent
    _rewrite(directory, 'random_ac/users.json', json.dumps({'u_hist': 1}))
    with pytest.raises(BundleError, match='users.json'):
        load_bundle(directory)


def test_label_named_output_is_rejected_on_load(demo_sources):
    directory = package_demo(demo_sources).parent
    _rewrite(directory, 'temporal/view/validation-labels.json', '{}')
    with pytest.raises(BundleError, match='label'):
        load_bundle(directory)


@pytest.mark.parametrize('user_ids', ['u_hist', {'u_hist': 1}, [], ['u_hist', ''], ['u_hist', 'u_hist']])
def test_bad_cohort_shape_is_rejected(demo_sources, tmp_path, user_ids):
    config = yaml.safe_load(demo_sources.read_text(encoding='utf-8'))
    cohort = Path(config['contexts']['temporal']['cohort']['path'])
    cohort.write_text(json.dumps(dict(schema_version='0.1', user_ids=user_ids)), encoding='utf-8')
    config['contexts']['temporal']['cohort'] = _repin(config, cohort)
    demo_sources.write_text(yaml.safe_dump(config), encoding='utf-8')
    with pytest.raises(BundleError, match='cohort'):
        package_demo(demo_sources)
    assert not (tmp_path / 'bundles/demo-fixture').exists()
