"""Synthetic fixtures only: random AC-pair holdout, never temporal Test."""
from collections import Counter
import json

import pytest

from pers.experiments.random_ac.preparation import partition_pairs, prepare_views, load_stage, load_labels


def test_partition_is_order_independent_and_per_user():
    pairs = [('u', f'10/{i}') for i in range(20)] + [('v', f'10/{i}') for i in range(3)]
    split = partition_pairs(pairs, 42)
    assert split == partition_pairs(reversed(pairs), 42)
    assert Counter(s for (u, p), s in split.items() if u == 'u') == {'train':14, 'validation':3, 'test':3}
    assert Counter(s for (u, p), s in split.items() if u == 'v') == {'train':1, 'validation':1, 'test':1}
    assert split != partition_pairs(pairs, 43)
    with pytest.raises(ValueError, match='duplicate'):
        partition_pairs([('u','p'),('u','p')], 42)


@pytest.mark.parametrize('n,expected', [(0,{}),(1,{'train':1}),(2,{'train':1,'test':1}),
    (3,{'train':1,'validation':1,'test':1}),(4,{'train':2,'validation':1,'test':1})])
def test_small_users(n, expected):
    assert Counter(partition_pairs([('u',str(i)) for i in range(n)],42).values()) == expected


@pytest.fixture
def random_case(make_as_of, tmp_path):
    from pers.recommendation.candidates import _read_view
    problems=[dict(problem_id=f'10/{i}',rating=1200+i*100,tags=['dp']) for i in range(8)]
    events=[('u',p['problem_id'],'OK','2024-08-01',True) for p in problems[:6]]
    events += [('u',p['problem_id'],'WRONG_ANSWER','2024-07-01',True) for p in problems[:6]]
    # Non-train AC is retained as solved; failed-only context stays in Train.
    events += [('u','10/6','OK','2024-08-01',False),('cold','10/7','WRONG_ANSWER','2024-08-01',True)]
    view=make_as_of(events,problems)
    dest=tmp_path/'random'
    prepare_views(view, view, ['u','cold','empty'], dest, 'fixture-random', 42)
    return dest, _read_view


def test_masking_candidates_labels_and_refit(random_case):
    dest,read=random_case
    manifest=json.loads((dest/'manifest.json').read_text())
    assert manifest['original_temporal_test_labels_loaded'] is False
    assignments=json.loads((dest/'assignments.json').read_text())
    for stage,held in [('validation',{'validation','test'}),('test',{'test'})]:
        view,users,candidates=load_stage(dest/'manifest.json',stage)
        retained={(e['user_id'],e['problem_id']) for e in read(view)['events']}
        excluded={(r['user_id'],r['problem_id']) for r in assignments if r['split'] in held}
        assert not retained & excluded
        assert ('cold','10/7') in retained
        assert '10/6' not in candidates[0].problem_ids
        labels=load_labels(dest/'manifest.json',stage,candidates)
        assert users == ('u','cold','empty')
        assert set(labels[0].problem_ids) == {r['problem_id'] for r in assignments if r['split']==stage}
        assert set(labels[0].problem_ids) <= set(candidates[0].problem_ids)
        assert not labels[1].problem_ids and not labels[2].problem_ids
        from pers.recommendation.candidates import load_as_of
        with pytest.raises(ValueError,match='as-of'):
            load_as_of(view.views['events'].parent/'manifest.json')


def test_tamper_and_immutable_output(random_case):
    dest,_=random_case
    (dest/'catalog.json').write_text('[]')
    with pytest.raises(ValueError,match='checksum'):
        load_stage(dest/'manifest.json','validation')


def test_random_candidate_identity_matches_existing_serialization(random_case, monkeypatch):
    import hashlib
    dest, _ = random_case
    original_dumps = json.dumps

    def reject_full_catalog_encoding(value, *args, **kwargs):
        assert not (isinstance(value, list) and len(value) == 3 and isinstance(value[2], tuple))
        return original_dumps(value, *args, **kwargs)

    monkeypatch.setattr(json, 'dumps', reject_full_catalog_encoding)
    for stage in ('validation', 'test'):
        view, _, candidates = load_stage(dest/'manifest.json', stage)
        for candidate in candidates:
            old_payload = original_dumps([view.view_id, candidate.user_id, candidate.problem_ids]).encode()
            assert candidate.candidate_set_id == hashlib.sha256(old_payload).hexdigest()


@pytest.mark.parametrize('stages',[None,['validation']])
def test_preparation_uses_frozen_pre_test_source(validation_run,tmp_path,project_root,stages):
    import yaml
    from pathlib import Path
    from pers.core.provenance import _digest
    from pers.experiments.random_ac.preparation import prepare_config
    _,_,case,frozen_dir=validation_run
    recipe=case[4]
    def ref(path):
        return dict(path=str(path),sha256=_digest(Path(path)))
    cfg=dict(schema_version='0.1',dataset_id='fixture-random',dataset_root=str(tmp_path/'random'),split_seed=42,
        frozen_manifest=ref(frozen_dir/'manifest.json'),history_manifest=recipe['test_as_of_manifest'],
        catalog_manifest=recipe['train_as_of_manifest'],cohort=ref(frozen_dir/'cohort.json'),
        experiments_config=ref(project_root/'configs/experiments/cf1000/temporal/cf1000-four-methods-full-v1/experiments.yaml'),
        output_root=str(tmp_path/'output'),run_id='fixture-random')
    if stages is not None:
        cfg['stages']=stages
    config=tmp_path/'random.yaml'
    config.write_text(yaml.safe_dump(cfg))
    path=prepare_config(config)
    manifest=json.loads(path.read_text())
    assert manifest['history_before']=='2025-07-01T00:00:00+00:00'
    assert manifest['provenance']['preparation_config']['sha256']==_digest(config)
    with pytest.raises(ValueError,match='already exists'):
        prepare_config(config)
    cfg['history_manifest']=recipe['train_as_of_manifest']
    config.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError,match='not pinned'):
        prepare_config(config)


def test_catalog_is_fixed_and_outside_catalog_context_retained(make_as_of,tmp_path):
    from pers.recommendation.candidates import _read_view
    catalog=make_as_of([], [dict(problem_id='10/A',rating=1200,tags=['dp'])],view_id='catalog')
    source=make_as_of([('u','10/A','OK','2024-08-01',True),('u','11/A','OK','2024-08-01',True)],
        [dict(problem_id=p,rating=1200,tags=['dp']) for p in ('10/A','11/A')],view_id='source')
    dest=tmp_path/'benchmark'
    prepare_views(source,catalog,['u'],dest,'fixture',42)
    assert json.loads((dest/'catalog.json').read_text())==['10/A']
    view,_,candidates=load_stage(dest/'manifest.json','validation')
    assert ('u','11/A') in {(e['user_id'],e['problem_id']) for e in _read_view(view)['events']}
    assert '11/A' not in candidates[0].problem_ids
