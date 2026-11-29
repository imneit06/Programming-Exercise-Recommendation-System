"""Build an unapproved multi-source G2 review packet; never approve or freeze data."""
import argparse
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import yaml

from pers.core.config import ProtocolConfig
from pers.core.contracts import SnapshotManifest, utc_datetime
from pers.core.paths import config_root, record_path
from pers.data.datasets import _exact_keys, _json, _path
from pers.core.provenance import _digest
from pers.data.sources import read_normalized_sources
from pers.evaluation.labels import _label_reader
from pers.evaluation.prepared import verify_prepared, prepared_user
from pers.recommendation.candidates import build_candidate_sets, load_as_of
from pers.core.provenance import _environment


ROLES=('normalized_manifest','train_as_of_manifest','test_as_of_manifest','validation_manifest',
       'validation_config','base_protocol','base_study_policy')


def prepare_candidate(config_path):
    path=Path(config_path).resolve();root=config_root(path)
    pins={path:_digest(path)}
    def add_pins(items):
        for file,h in items.items():
            file=Path(file).resolve()
            if file in pins and pins[file]!=h:raise ValueError('candidate input digest conflict')
            pins[file]=h
    config=yaml.safe_load(path.read_text(encoding='utf-8'))
    _exact_keys(config,('schema_version','packet_id','freeze_id','expected_users','output_root',*ROLES),'G2 candidate')
    if config['schema_version']!='0.1' or type(config['expected_users']) is not int or config['expected_users']<1:
        raise ValueError('invalid candidate schema/cohort size')
    for name in ('packet_id','freeze_id'):
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]*',config[name]):raise ValueError('invalid '+name)
    output=(_path(root,config['output_root'])/config['packet_id']).resolve()
    if not output.is_relative_to(root) or output.exists():raise ValueError('candidate output must be new and inside workspace')
    refs={}
    for role in ROLES:
        ref=config[role];_exact_keys(ref,('path','sha256'),role)
        file=_path(root,ref['path'])
        if _digest(file)!=ref['sha256']:raise ValueError('candidate input checksum mismatch: '+role)
        pins[file]=ref['sha256'];refs[role]=file
    code_root=Path(__file__).resolve().parents[3]
    code={p:_digest(p) for p in (code_root/'src').rglob('*.py')}
    add_pins({code_root/'uv.lock':_digest(code_root/'uv.lock')})
    environment=_environment(root)
    base=ProtocolConfig.from_path(refs['base_protocol'])
    base.require_main_experiment_ready()  # validate the existing reference values, not approval of the new dataset
    train=load_as_of(refs['train_as_of_manifest'],include_events=False)
    test=load_as_of(refs['test_as_of_manifest'],include_events=False)
    if (train.cutoff!=base.cutoffs['t_train'] or test.cutoff!=base.cutoffs['t_test']
            or train.snapshot_id!=test.snapshot_id or train.observed_through!=test.observed_through
            or train.observed_through<base.cutoffs['t_end']):
        raise ValueError('candidate cutoff/snapshot/boundary mismatch')
    verified=read_normalized_sources(refs['normalized_manifest'],root=root,observed_through=train.observed_through)
    verified.require_complete_history_at_boundary(train.observed_through)
    add_pins(verified.inputs)
    if pins[refs['normalized_manifest']]!=config['normalized_manifest']['sha256']:
        raise ValueError('candidate normalized manifest changed during load')
    users=sorted(verified.complete)
    if len(users)!=config['expected_users']:raise ValueError('candidate raw cohort size differs')
    for role in ('train_as_of_manifest','test_as_of_manifest'):
        file=refs[role];body=json.loads(file.read_text(encoding='utf-8'))
        if body['input_manifest_sha256']!=config['normalized_manifest']['sha256']:
            raise ValueError('candidate view parent differs')
        add_pins({file.parent/name:h for name,h in body['outputs'].items()})
    validation=json.loads(refs['validation_manifest'].read_text(encoding='utf-8'))
    if validation['config']!=yaml.safe_load(refs['validation_config'].read_text(encoding='utf-8')):
        raise ValueError('candidate Validation config differs')
    validation_inputs={_path(root,p):h for p,h in validation['inputs'].items()}
    for role,key in [('normalized_manifest','normalized_manifest'),('train_as_of_manifest','as_of_manifest')]:
        if (_path(root,validation['config'][key])!=refs[role]
                or validation_inputs.get(refs[role])!=config[role]['sha256']):
            raise ValueError('candidate Validation parent binding differs')
    checked={}
    report=verify_prepared(refs['validation_manifest'],validation,users,train,base.cutoffs['t_test'],checked)
    add_pins({Path(p):h for p,h in checked.items()})
    snapshot=SnapshotManifest.from_dict(verified.publication['contract'])
    rebuilt=0
    with _label_reader(snapshot,train.cutoff,base.cutoffs['t_test'],refs['validation_config']) as (view,complete,build):
        if set(complete)!=set(users):raise ValueError('candidate rebuild cohort differs')
        add_pins(build.sources.inputs)
        for candidate in build_candidate_sets(view,users):
            old,solved,attempted=prepared_user(refs['validation_manifest'].parent,candidate.user_id,train,base.cutoffs['t_test'])
            if candidate!=old or build(candidate)!=solved:
                raise ValueError('candidate/Solved rebuild differs: '+candidate.user_id)
            new=build(candidate,relevance='attempted')
            if (tuple(new['problem_ids'])!=attempted.problem_ids
                    or tuple(new['sensitivity_problem_ids'])!=attempted.sensitivity_problem_ids):
                raise ValueError('Attempted rebuild differs: '+candidate.user_id)
            rebuilt+=1
            if rebuilt%100==0:print(f'G2 consistency rebuild: {rebuilt}/{len(users)} users; no Test labels.',flush=True)
    thresholds=dict(base.thresholds)
    comparisons=dict(coverage=report['candidate_coverage']>=thresholds['coverage_min'],
        candidates=min(report['candidate_counts_per_user'].values())>=thresholds['candidates_per_user_min'],
        solved_users=report['users_with_labels']>=thresholds['users_min'],
        solved_pairs=report['positive_pairs']>=thresholds['practice_labels_min'])
    cohort=dict(schema_version='0.1',cohort_id=config['freeze_id'],user_ids=users,
        selection_basis='All verified raw users across every parent; no future label eligibility filter.')
    study=copy.deepcopy(json.loads(refs['base_study_policy'].read_text(encoding='utf-8')))
    study['policy_id']=config['freeze_id']+'-study'
    study['rules']['cohort']=f'All {len(users)} collected users; no-label users retained; no future label filter.'
    study['rules']['attempted_evaluation']='Reviewed attempted-practice-evaluator-v1, supplementary to Solved; training remains Accepted-only.'
    study['rules']['precision']='Reviewed hits/10 including short/empty lists, macro labelled cohort; NDCG remains selection criterion.'
    study['rules']['validation_consistency_audit']=dict(users_rebuilt=rebuilt,
        basis='Rebuild from pinned observations/cutoff view, compared with exported files; same reviewed domain functions, not independent implementation.',
        inputs={role:config[role] for role in ROLES[:4]},test_labels_loaded=False)
    protocol=yaml.safe_load(refs['base_protocol'].read_text(encoding='utf-8'))
    protocol.update(protocol_version=config['freeze_id'],state='draft',
        g2_review_reference=record_path(output/'g2-review.json',root))
    protocol['gate'].update(status='REVIEW_REQUIRED',review_reference=record_path(output/'gate-review.json',root))
    # No source/raw directory may become the review destination.
    protected=[p.parent for p in (*verified.source_manifests,*verified.raw_manifests,refs['validation_manifest'],refs['train_as_of_manifest'],refs['test_as_of_manifest'])]
    if any(output==p or output.is_relative_to(p) or p.is_relative_to(output) for p in protected):
        raise ValueError('candidate output overlaps inputs')
    output.mkdir(parents=True)
    def write(name,body,yaml_format=False):
        (output/name).write_text(yaml.safe_dump(body,sort_keys=False) if yaml_format else _json(body)+'\n',encoding='utf-8')
    write('cohort.json',cohort);write('study-policy.json',study);write('protocol.yaml',protocol,True)
    recipe=dict(schema_version='0.1',freeze_id=config['freeze_id'],output_root='data/frozen',
        **{role:config[role] for role in ROLES[:4]},
        cohort=dict(path=record_path(output/'cohort.json',root),sha256=_digest(output/'cohort.json')),
        study_policy=dict(path=record_path(output/'study-policy.json',root),sha256=_digest(output/'study-policy.json')))
    write('freeze-inputs.yaml',recipe,True)
    proposal=dict(status='REVIEW_REQUIRED',users=len(users),thresholds_proposed_for_this_dataset=thresholds,
        quantitative_conditions=comparisons,all_quantitative_conditions_met=all(comparisons.values()),
        validation_rebuild_users=rebuilt,solved=report['solved'],attempted=report['attempted'],
        candidate_coverage=report['candidate_coverage'],min_candidates=min(report['candidate_counts_per_user'].values()),
        test_labels_loaded=False,approval_records_created=False,
        limitations=report['limitations']+['Consistency replay shares domain functions; no independent implementation claim.'])
    write('proposal.json',proposal)
    text=['# Gói review G2 bộ đa nguồn','',
        f"Trạng thái REVIEW_REQUIRED, {len(users)} users. Chưa duyệt, chưa freeze, chưa train hoặc mở Test.",
        'Candidates/Solved/Attempted đã được tái dựng từ input ghim và đối chiếu export cho toàn cohort.',
        'Audit này dùng lại domain functions đã kiểm chứng; không phải triển khai độc lập ground truth.',
        'Ngưỡng trong protocol là đề xuất giữ giá trị cũ, cần review lại phạm vi dataset mới.',
        'Chi tiết số liệu/ngưỡng: proposal.json; giới hạn/policy: study-policy.json.',
        'Sau review thực tế mới tạo BẢN SAO reviewed của protocol/freeze-inputs tại configs/, khóa bản sao và ghi review records bound SHA ở vị trí mới.',
        'Giữ packet draft này bất biến; không sửa protocol.yaml đã công bố hoặc ghi approval vào packet này.',
        'Không copy approval của bộ 1.000 hoặc tự sửa PENDING thành PASS để chạy.','']
    (output/'review.md').write_bytes(('\n'.join(text)).encode('utf-8'))
    for file,h in {**pins,**code}.items():
        if _digest(file)!=h:raise ValueError('candidate input/source changed during rebuild')
    write('manifest.json',dict(status='complete',artifact_kind='g2_review_candidate',research_gate='REVIEW_REQUIRED',
        created_at=datetime.now(timezone.utc).isoformat(),test_labels_loaded=False,approval_records_created=False,
        environment=environment,
        inputs={record_path(p,root):h for p,h in pins.items()},source_checksums={record_path(p,code_root):h for p,h in code.items()},
        outputs={p.name:_digest(p) for p in output.iterdir() if p.is_file()}))
    return output/'manifest.json'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',required=True,type=Path)
    print(prepare_candidate(parser.parse_args().config))


if __name__=='__main__':main()
