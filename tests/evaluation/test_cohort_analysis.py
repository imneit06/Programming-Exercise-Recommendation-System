"""Small synthetic publications only; no real cohort or experiment results."""
import copy
import hashlib
import json
import math
import statistics

import pytest
import yaml


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding='utf-8')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def publication(tmp_path):
    def ref(path):
        return dict(path=str(path), sha256=digest(path))
    original = tmp_path/'cohorts/original.json'
    full = tmp_path/'cohorts/full.json'
    for path, users in [(original, ['u1', 'u2']), (full, ['u1', 'u2', 'u3'])]:
        write(path, dict(schema_version='0.1', cohort_id=path.stem, user_ids=users,
                         selection_basis='all collected synthetic users; no label filter'))
    sources = []
    for name, runs in [('baselines', [('popularity', None), ('content', None)]),
                       ('bpr', [('bpr', 0), ('bpr', 1), ('bpr', 2)])]:
        directory = tmp_path/'sources'/name
        dual = {'solved': {}, 'attempted': {}}
        models = []
        for family, seed in runs:
            run = family if seed is None else f'{family}/seed-{seed}'
            reports = {}
            for truth in dual:
                rows = []
                for user in ['u1', 'u2', 'u3']:
                    positives = 2 if user == 'u3' else int(user == 'u1' or truth == 'attempted')
                    hit = user != 'u2' and not (family == 'bpr' and seed == 1 and user == 'u1')
                    rows.append(dict(user_id=user, candidate_set_id='c-'+user, list_length=1,
                        positives=positives, recall=int(hit)/positives if positives else None,
                        ndcg=(int(hit)/(1+1/math.log2(3)) if positives == 2 else float(hit)) if positives else None,
                        precision=.1*hit if positives else None, item_gaps=[['p1', 100.0]], valid_items=1,
                        missing_items=0, uncertain_items=0, band_ratio=1., candidates=10,
                        fallback_flags=[], score_sources=[family]))
                dual[truth][run] = rows
                labelled = [r for r in rows if r['positives']]
                reports[truth] = dict(k=10, challenge_band_low=0, challenge_band_high=200,
                    users_evaluated=3, ranking_users=len(labelled), users_without_labels=3-len(labelled),
                    macro_precision=statistics.mean(r['precision'] for r in labelled),
                    macro_recall=statistics.mean(r['recall'] for r in labelled),
                    macro_ndcg=statistics.mean(r['ndcg'] for r in labelled),
                    total_positives=sum(r['positives'] for r in rows), band_ratio_users=3,
                    users_with_na_ratio=0, macro_band_ratio=1., gap_mean=100.,
                    gap_quantiles={str(q): 100. for q in [.1, .25, .5, .75, .9]},
                    total_items=3, valid_items=3, missing_items=0, uncertain_items=0, short_lists=3)
            models.append(dict(model=family, seed=seed, run=run, reports=reports))
        write(directory/'dual_per_user.json', dual)
        manifest = dict(schema_version='0.1', stage='validation', test_labels_loaded=False,
            future_labels_used_by_trainers=False, k=10, seeds=[0, 1, 2], models=models,
            features=dict(context_id='fixture-context', freeze_id='fixture-5000', protocol_version='fixture-policy',
                snapshot_id='fixture-snapshot', view_id='fixture-view', cutoff='2025-05-01T00:00:00Z',
                observed_through='2026-01-01T00:00:00Z', policy_versions={'fixture': 'v1'}, users=3),
            configs={key: dict(path='fixture.yaml', sha256='a'*64) for key in ['profiles_config', 'content_config']},
            outputs={'dual_per_user.json': digest(directory/'dual_per_user.json')})
        write(directory/'manifest.json', manifest)
        sources.append(dict(name=name, manifest=ref(directory/'manifest.json')))
    config = tmp_path/'configs/cohorts.yaml'
    config.parent.mkdir()
    spec = dict(schema_version='0.1', run_id='fixture-cohorts', output_root='output/validation/fixture-analysis',
        freeze_id='fixture-5000', original_cohort=ref(original), full_cohort=ref(full),
        expected_users=dict(original=2, expansion=1, all=3), sources=sources)
    def save():
        config.write_text(yaml.safe_dump(spec), encoding='utf-8')
    def change(source, mutate, dual=False):
        path = tmp_path/'sources'/source/('dual_per_user.json' if dual else 'manifest.json')
        body = json.loads(path.read_text())
        mutate(body)
        write(path, body)
        mp = path.parent/'manifest.json'
        m = json.loads(mp.read_text())
        if dual:
            m['outputs'][path.name] = digest(path)
            write(mp, m)
        next(s for s in sources if s['name'] == source)['manifest'] = ref(mp)
        save()
    save()
    return dict(root=tmp_path, config=config, spec=spec, save=save, change=change)


def test_cohort_analysis_conditional_macro_replays_sources_and_preserves_inputs(publication):
    from pers.experiments.analysis.cohorts import run_analysis
    f = publication
    before = {p: digest(p) for p in f['root'].rglob('*') if p.is_file()}
    output = run_analysis(f['config'])
    summary = json.loads((output.parent/'summary.json').read_text())
    records = summary['trials']
    def trial(group, truth='solved', model='popularity', seed=None):
        return next(r['metrics'] for r in records if (r['group'], r['relevance'], r['model'], r['seed']) ==
                    (group, truth, model, seed))
    assert trial('original')['users_evaluated'] == 2
    assert trial('original')['ranking_users'] == 1
    assert trial('original')['users_without_labels'] == 1
    assert trial('original')['macro_recall'] == 1.
    assert trial('expansion')['macro_recall'] == .5
    assert trial('all')['macro_recall'] == .75  # labelled-user weighting, not total-user weighting
    assert trial('all')['macro_hit_rate'] == 1
    assert trial('all')['macro_mrr'] is None  # legacy has no first-hit position
    assert trial('original', 'attempted')['macro_recall'] == .5
    row = next(r for r in summary['aggregates'] if (r['group'], r['relevance'], r['model']) == ('original', 'solved', 'bpr'))
    assert row['metrics']['macro_recall']['mean'] == pytest.approx(2/3)
    assert row['metrics']['macro_recall']['std'] == pytest.approx(statistics.stdev([1, 0, 1]))
    assert all(digest(p) == h for p, h in before.items())
    manifest = json.loads(output.read_text())
    assert manifest['test_labels_loaded'] is False and manifest['models_fitted'] is False
    for name, expected in manifest['outputs'].items():
        assert digest(output.parent/name) == expected
    text = (output.parent/'report.md').read_text(encoding='utf-8')
    assert 'Solved' in text and 'Attempted' in text and 'Precision@10' in text
    assert 'Hit Rate@10' in text and 'MRR@10' in text
    with pytest.raises(ValueError, match='already exists'):
        run_analysis(f['config'])


@pytest.mark.parametrize('kind', ['duplicate', 'missing', 'replay', 'context', 'truth_cohort', 'test'])
def test_cohort_analysis_rejects_invalid_sources(publication, kind):
    from pers.experiments.analysis.cohorts import run_analysis
    f = publication
    if kind == 'duplicate':
        f['change']('baselines', lambda x: x['solved']['popularity'].append(copy.deepcopy(x['solved']['popularity'][0])), dual=True)
    elif kind == 'missing':
        f['change']('baselines', lambda x: x['solved']['popularity'].pop(), dual=True)
    elif kind == 'replay':
        f['change']('baselines', lambda x: x['models'][0]['reports']['solved'].update(macro_ndcg=.999))
    elif kind == 'context':
        f['change']('bpr', lambda x: x['features'].update(context_id='other'))
    elif kind == 'truth_cohort':
        f['change']('baselines', lambda x: x['attempted']['popularity'][0].update(candidate_set_id='other'), dual=True)
    else:
        f['change']('bpr', lambda x: x.update(test_labels_loaded=True))
    with pytest.raises(ValueError):
        run_analysis(f['config'])
    assert not list((f['root']/'output').rglob('manifest.json'))


def test_original_cohort_must_be_a_subset(publication):
    from pers.experiments.analysis.cohorts import run_analysis
    f = publication
    p = f['root']/'cohorts/original.json'
    row = json.loads(p.read_text()); row['user_ids'] = ['u1', 'outsider']; write(p, row)
    f['spec']['original_cohort']['sha256'] = digest(p); f['save']()
    with pytest.raises(ValueError, match='subset'):
        run_analysis(f['config'])


def test_group_without_labels_stays_in_coverage_and_has_na_ranking(publication):
    from pers.experiments.analysis.cohorts import run_analysis
    f = publication
    for name in ['baselines', 'bpr']:
        def unlabel(dual):
            for rows in dual['solved'].values():
                next(r for r in rows if r['user_id'] == 'u3').update(positives=0, recall=None, ndcg=None, precision=None)
        f['change'](name, unlabel, dual=True)
        dual = json.loads((f['root']/'sources'/name/'dual_per_user.json').read_text())
        def report(body):
            for model in body['models']:
                u1 = dual['solved'][model['run']][0]
                model['reports']['solved'].update(total_positives=1, ranking_users=1, users_without_labels=2,
                    macro_recall=u1['recall'], macro_ndcg=u1['ndcg'], macro_precision=u1['precision'])
        f['change'](name, report)
    output = run_analysis(f['config'])
    summary = json.loads((output.parent/'summary.json').read_text())
    for row in summary['trials']:
        if row['group'] == 'expansion' and row['relevance'] == 'solved':
            assert row['metrics']['users_evaluated'] == 1
            assert row['metrics']['ranking_users'] == 0
            assert row['metrics']['macro_recall'] is None
            assert row['metrics']['macro_precision'] is None
            assert row['metrics']['macro_band_ratio'] == 1.


def test_changed_input_before_publication_leaves_no_complete_manifest(publication, monkeypatch):
    import pers.experiments.analysis.cohorts as module
    f = publication
    original = module._report
    def change(summary):
        f['config'].write_text(f['config'].read_text()+'\n# changed during fixture run\n')
        return original(summary)
    monkeypatch.setattr(module, '_report', change)
    with pytest.raises(ValueError, match='changed before publication'):
        module.run_analysis(f['config'])
    assert not list((f['root']/'output').rglob('manifest.json'))


def test_payload_checksum_mismatch_is_rejected(publication):
    from pers.experiments.analysis.cohorts import run_analysis
    f = publication
    path = f['root']/'sources/baselines/dual_per_user.json'
    path.write_text(path.read_text()+' ')
    with pytest.raises(ValueError, match='checksum mismatch'):
        run_analysis(f['config'])


def test_cohort_accepts_new_first_hit_fields_and_preserves_legacy_sources(publication):
    from pers.experiments.analysis.cohorts import run_analysis
    f=publication
    for source in ('baselines','bpr'):
        def supplement(payload):
            for runs in payload.values():
                for records in runs.values():
                    for record in records:
                        record['hit']=int(record['recall']>0) if record['positives'] else None
                        record['reciprocal_rank']=float(record['hit']) if record['positives'] else None
        f['change'](source,supplement,dual=True)
    output=run_analysis(f['config'])
    summary=json.loads((output.parent/'summary.json').read_text())
    rows=[r for r in summary['trials'] if r['group']=='all' and r['model']=='popularity']
    assert all(r['metrics']['macro_mrr']==r['metrics']['macro_hit_rate'] for r in rows)
