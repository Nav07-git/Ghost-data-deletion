"""Stage 11 synthetic and metamorphic regressions. No sample labels."""
from dataclasses import replace
from pathlib import Path
import pytest
from test_policy import resolver,policy,obs,evaluate,CUTOFF
from code.planner.steps import build_plan
from code.evidence.common import parse_time

@pytest.mark.parametrize('rid',['opaque-copy','unseen:UUID-3'])
@pytest.mark.parametrize('claim_category',['ANALYTICS_PROFILE','USER_PROFILE'])
def test_claim_category_cannot_override_observed_kind(policy,resolver,rid,claim_category):
    direct=obs(record_type='SECONDARY_IDENTIFIER',system='analytics_platform',resource_id=rid,result='FOUND')
    claim=obs(2,kind='OPERATION_CLAIM',record_type=claim_category,system='analytics_platform',resource_id=rid,reported_result='SUCCESS')
    result=evaluate(policy,resolver,[direct,claim])
    assert result.reconstruction.resources[0].category=='SECONDARY_IDENTIFIER'
    assert [s['operation'] for s in build_plan(result).steps]==['REPORT_REMAINING_RECORD','DELETE_RECORD','VERIFY_RECORD_ABSENT']
    renamed=replace(direct,evidence_id='renamed-proof',source_path='arbitrary.blob',observation_id='renamed-observation')
    assert [s['operation'] for s in build_plan(evaluate(policy,resolver,[renamed,claim])).steps]==[s['operation'] for s in build_plan(result).steps]


def test_observed_category_conflict_stays_unresolved(policy,resolver):
    result=evaluate(policy,resolver,[obs(record_type='SECONDARY_IDENTIFIER',result='FOUND'),obs(2,record_type='ANALYTICS_PROFILE',result='FOUND')])
    assert result.reconstruction.resources[0].category is None
    assert not build_plan(result).steps


def test_category_does_not_create_evidence_or_bypass_cutoff(policy,resolver):
    direct=obs(record_type='SECONDARY_IDENTIFIER',result='FOUND',captured='2099-01-01T00:00:00Z')
    claim=obs(2,kind='OPERATION_CLAIM',record_type='ANALYTICS_PROFILE',reported_result='SUCCESS')
    assert not build_plan(evaluate(policy,resolver,[direct,claim])).steps
    assert not build_plan(evaluate(policy,resolver,[claim])).steps


def test_category_fix_respects_changed_policy(policy,resolver):
    from code.policy import PolicyEngine
    changed=PolicyEngine([replace(r,required_action='RETAIN') if r.data_category=='SECONDARY_IDENTIFIER' else r for r in policy.rules])
    direct=obs(record_type='SECONDARY_IDENTIFIER',result='FOUND')
    claim=obs(2,kind='OPERATION_CLAIM',record_type='ANALYTICS_PROFILE',reported_result='SUCCESS')
    plan=build_plan(evaluate(changed,resolver,[direct,claim]))
    assert plan.deletion_status=='COMPLETE'
    assert [s['operation'] for s in plan.steps]==['VERIFY_RECORD_PRESENT']



def scan_observation(tmp_path,**overrides):
    from code.evidence.log_parser import parse_log
    from code.evidence.models import EvidenceFile
    fields=dict(service='support_platform',event='message_pii_scan',resource_id='novel-note',detector='direct_identifier',matched_value='new@example.com'); fields.update(overrides)
    line='2026-03-03T12:00:00Z '+' '.join(f'{k}={v}' for k,v in fields.items())
    path=tmp_path/'renamed-evidence.blob';path.write_text(line)
    return parse_log(path,EvidenceFile('novel-scan',str(path),'support_platform',parse_time('2026-03-03T12:00:01Z'))).observations[0]


def test_positive_scan_proves_presence_and_exposure(tmp_path,policy,resolver):
    o=scan_observation(tmp_path)
    plan=build_plan(evaluate(policy,resolver,[o]))
    assert [s['operation'] for s in plan.steps]==['REPORT_EXPOSED_PII','REDACT_RECORD','VERIFY_RECORD_REDACTED']
    assert plan.steps[0]['evidence_id']=='novel-scan'
    assert not build_plan(evaluate(policy,resolver,[])).steps
    late=replace(o,captured_at=parse_time('2099-01-01T00:00:00Z'))
    assert not build_plan(evaluate(policy,resolver,[late])).steps
    from code.policy import PolicyEngine
    changed=PolicyEngine([replace(r,required_action='DELETE') if r.data_category=='SUPPORT_MESSAGE' else r for r in policy.rules])
    assert 'DELETE_RECORD' in {s['operation'] for s in build_plan(evaluate(changed,resolver,[o])).steps}


@pytest.mark.parametrize('fields',[dict(result='NOT_FOUND'),dict(result='FAILED'),dict(status='ERROR'),dict(hits='0'),dict(matched='false'),dict(matched_value='null'),dict(http_status='500'),dict(match_count='0'),dict(success='false')])
def test_negative_or_failed_scan_does_not_invent_presence(tmp_path,fields):
    from code.temporal.timeline import project
    fact=project(scan_observation(tmp_path,**fields))
    assert not any(a.dimension=='record' and a.state=='PRESENT' for a in fact.assertions)


def test_later_absence_and_wrong_subject_are_not_overridden(tmp_path,policy,resolver):
    o=scan_observation(tmp_path)
    later=obs(4,system='support_platform',resource_id=o.resource_id,record_type='SUPPORT_MESSAGE',result='NOT_FOUND')
    result=evaluate(policy,resolver,[o,later])
    assert result.reconstruction.resources[0].record_state.state=='ABSENT'
    other=scan_observation(tmp_path,matched_value='other@example.com')
    result=evaluate(policy,resolver,[other])
    assert not result.reconstruction.resources


@pytest.mark.parametrize('rid',['support_novelZ','opaque-attachment-Q'])
def test_scoped_native_attachment_content_is_a_remaining_copy(tmp_path,policy,resolver,rid):
    import fitz
    from code.evidence.pdf_parser import parse_pdf
    from code.evidence.models import EvidenceFile
    path=tmp_path/'arbitrary.blob'
    text=f'Attachment reference\nresource_id: {rid}\nuser_id: user_A\nnew@example.com\nDelivery instructions supplied by the customer.'
    with fitz.open() as doc:
        page=doc.new_page();page.insert_text((30,40),text);doc.save(path)
    source=EvidenceFile('unseen-proof',str(path),'support_platform',parse_time('2026-03-01T00:00:00Z'))
    parsed=parse_pdf(path,source)
    plan=build_plan(evaluate(policy,resolver,parsed.observations))
    assert [s['operation'] for s in plan.steps]==['REPORT_REMAINING_RECORD','DELETE_RECORD','VERIFY_RECORD_ABSENT']
    assert {s['resource_id'] for s in plan.steps}=={rid}
    assert plan.steps[0]['evidence_id']=='unseen-proof'
    late=[replace(o,captured_at=parse_time('2099-01-01T00:00:00Z')) for o in parsed.observations]
    assert not build_plan(evaluate(policy,resolver,late)).steps
    assert not build_plan(evaluate(policy,resolver,[])).steps
    from code.policy import PolicyEngine
    changed=PolicyEngine([replace(r,required_action='RETAIN') if r.data_category=='SUPPORT_ATTACHMENT' else r for r in policy.rules])
    assert [s['operation'] for s in build_plan(evaluate(changed,resolver,parsed.observations)).steps]==['VERIFY_RECORD_PRESENT']
    renamed=tmp_path/'different.pdf'; path.rename(renamed)
    again=parse_pdf(renamed,replace(source,file_path=str(renamed)))
    assert build_plan(evaluate(policy,resolver,again.observations))==plan


@pytest.mark.parametrize('mode',['generic','multiple_resources','multiple_subjects','ocr'])
def test_documents_without_reliable_artifact_scope_stay_unknown(tmp_path,policy,resolver,monkeypatch,mode):
    from code.evidence.pdf_parser import parse_pdf
    from code.evidence.models import EvidenceFile,PageExtraction
    text='Support reference support_newQ\nnew@example.com\nFree prose says deleted; no database state is established.'
    origin='support_platform'
    methods=['pymupdf_native']
    if mode=='generic': origin='account_service'
    if mode=='multiple_resources': text+='\nOther attachment support_otherQ'
    if mode=='multiple_subjects': text+='\nother@example.com'
    if mode=='ocr': methods=['tesseract_ocr']
    monkeypatch.setattr('code.evidence.pdf_parser.extract_pdf_pages',lambda *a,**k:[PageExtraction(1,text,methods)])
    result=parse_pdf(tmp_path/'not-read',EvidenceFile('synthetic-doc','random-name','support_platform' if origin=='support_platform' else origin,parse_time('2026-03-01T00:00:00Z')))
    assert not build_plan(evaluate(policy,resolver,result.observations)).steps


@pytest.mark.parametrize('mechanism',['category','scan','attachment'])
def test_each_fix_survives_renamed_subject_identifiers(tmp_path,policy,mechanism):
    from code.identity import IdentityResolver,IdentitySnapshot
    from code.evidence.catalog import EvidenceCatalog
    from code.evidence.models import EvidenceFile,ParseResult
    from code.evidence.common import make_observation
    from code.temporal import TemporalReconstructor
    from code.intent import IntentClassifier
    owner='person-new-UUID';email='opaque-alias@novel.test'
    resolver=IdentityResolver([IdentitySnapshot(owner,'Unseen Person',email,'','',parse_time('2026-01-01T00:00:00Z'))],[])
    source=EvidenceFile('new-capture',str(tmp_path/'changed.blob'),'support_platform',parse_time('2026-03-01T00:00:00Z'))
    if mechanism=='category':
        source=replace(source,origin='analytics_platform')
        direct=make_observation(source,'json',dict(resource_id='new-copy',user_id=owner,record_type='SECONDARY_IDENTIFIER',result='FOUND'),'row:1')
        claim=make_observation(source,'activity',dict(resource_id='new-copy',user_id=owner,record_type='ANALYTICS_PROFILE',reported_result='SUCCESS'),'row:2',fact_kind='OPERATION_CLAIM')
        observations=[direct,claim]; expected='DELETE_RECORD'
    elif mechanism=='scan':
        from code.evidence.log_parser import parse_log
        path=tmp_path/'changed.blob';path.write_text(f'2026-02-28T12:00:00Z service=support_platform event=message_pii_scan resource_id=new-copy detector=direct_identifier matched_value={email}')
        observations=parse_log(path,source).observations;expected='REDACT_RECORD'
    else:
        import fitz
        from code.evidence.pdf_parser import parse_pdf
        path=tmp_path/'changed.blob'
        with fitz.open() as doc:
            page=doc.new_page();page.insert_text((30,40),f'Attachment reference\nresource_id: new-copy\nuser_id: {owner}\n{email}\nCustomer delivery instructions.');doc.save(path)
        observations=parse_pdf(path,source).observations;expected='DELETE_RECORD'
    catalog=EvidenceCatalog([ParseResult(source,observations=observations)],resolver)
    result=policy.evaluate_request(dict(case_id='random-request',email=email,audit_at=CUTOFF,request_text='Delete my account.'),TemporalReconstructor(catalog),classifier=IntentClassifier())
    assert expected in {s['operation'] for s in build_plan(result).steps}
