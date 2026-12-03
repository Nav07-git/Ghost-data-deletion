"""Sample-only deterministic accuracy ledger. Never performs model inference."""
import argparse
from collections import Counter,defaultdict
from dataclasses import asdict
import csv
import hashlib
import json
from pathlib import Path
import time
from .stage9 import metrics,sig,FIELDS,funnel
from ..planner.pipeline import AuditPipeline,read_csv,hashes
from ..intent import IntentClassifier
from ..temporal.timeline import exclusion_reasons

ROOT=Path(__file__).resolve().parents[2]


def trace(evaluation,step,pipeline):
    stage,sources,reason=funnel(evaluation,step,pipeline.catalog,pipeline.catalog.resolver)
    reconstruction=evaluation.reconstruction
    observations=[]
    for i,o in enumerate(pipeline.catalog.observations):
        if o.source_system!=step['system_id'] or o.resource_id!=step['resource_id']: continue
        fact=pipeline.reconstructor.fact_by_id[o.observation_id]
        attribution=pipeline.catalog.index.attribute(i,pipeline.catalog.resolver,reconstruction.audit_at,
            support_admissible=lambda s:not exclusion_reasons(pipeline.reconstructor.fact_by_id[s.observation_id],reconstruction.audit_at)) if reconstruction else None
        observations.append(dict(observation_id=o.observation_id,evidence_id=o.evidence_id,path=o.source_path,location=o.location,
            parser=o.extraction_method,raw=o.raw_content,fields=o.fields,category=o.category,fact_kind=o.fact_kind,
            temporal=asdict(fact),exclusions=exclusion_reasons(fact,reconstruction.audit_at) if reconstruction else [],
            attribution=asdict(attribution) if attribution else None))
    findings=[dict(outcome=f.outcome,action=f.required_operation,reason=f.reason_code,rule_ids=f.rule_ids,evidence_ids=f.evidence_ids)
        for f in evaluation.findings if f.system_id==step['system_id'] and f.resource_id==step['resource_id']]
    return dict(step=step,first_gap=stage,reason=reason,observations=observations,policy_findings=findings,source_examples=sources)


def compare(plan,reference):
    expected=json.loads(reference['steps_json']); actual=list(plan.steps)
    ec,ac=Counter(map(sig,expected)),Counter(map(sig,actual))
    missing=list((ec-ac).elements()); extra=list((ac-ec).elements()); pairs=[]
    # Match independently of position. Prefer a shared resource before considering
    # one-field identifier errors. No partial pair receives exact-step credit.
    candidates=[]
    for e in missing:
        for a in extra:
            distance=sum(x!=y for x,y in zip(e,a))
            same_resource=e[2:4]==a[2:4]
            if distance==1 or (distance<=2 and same_resource):
                candidates.append((not same_resource,distance,e,a))
    for _,distance,e,a in sorted(candidates):
        if e in missing and a in extra:
            missing.remove(e); extra.remove(a)
            pairs.append(dict(expected=dict(zip(FIELDS,e)),actual=dict(zip(FIELDS,a)),wrong_fields=[k for k,x,y in zip(FIELDS,e,a) if x!=y]))
    semantic=lambda s:tuple(s[k] for k in FIELDS if k!='evidence_id')
    fields={key:[p for p in pairs if field in p['wrong_fields']] for key,field in [('wrong_operations','operation'),('wrong_phases','phase'),('wrong_system_ids','system_id'),('wrong_resource_ids','resource_id'),('wrong_states','state'),('wrong_evidence_ids','evidence_id')]}
    return dict(case_id=plan.case_id,predicted_status=plan.deletion_status,reference_status=reference['deletion_status'],
        exact_row_match=plan.deletion_status==reference['deletion_status'] and expected==actual,
        expected_step_count=len(expected),actual_step_count=len(actual),matching_steps=sum((ec&ac).values()),
        semantic_matching_steps=sum((Counter(map(semantic,expected))&Counter(map(semantic,actual))).values()),
        semantic_multiset_match=Counter(map(semantic,expected))==Counter(map(semantic,actual)),
        exact_sequence_match=expected==actual,wrong_ordering=ec==ac and expected!=actual,
        missing_steps=[dict(zip(FIELDS,x)) for x in missing],extra_steps=[dict(zip(FIELDS,x)) for x in extra],
        partial_pairs=pairs,**fields)


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('name'); args=parser.parse_args()
    target=ROOT/'evaluation/stage11'/args.name; target.mkdir(parents=True,exist_ok=False)
    protected=hashlib.sha256((ROOT/'output.csv').read_bytes()).hexdigest(); before=hashes(ROOT/'dataset')
    tick=time.perf_counter(); pipeline=AuditPipeline(ROOT/'dataset',ROOT/'.cache')
    pipeline.classifier=IntentClassifier(usage_tracker=pipeline.usage) # No provider/cache/inference.
    predictions=pipeline.predict(read_csv(ROOT/'dataset/sample_deletion_requests.csv'))
    pipeline.write_output(target/'predictions.csv',predictions)
    references=read_csv(ROOT/'dataset/sample_output.csv') # Evaluation only, AFTER predictions.
    by_id={r['case_id']:r for r in references}; measured,differences=metrics(predictions,references)
    ledger=[]; traces=[]; clusters=defaultdict(lambda:dict(cases=set(),steps=0))
    for ev,plan,_ in predictions:
        row=compare(plan,by_id[plan.case_id]); gaps=[]
        expected_missing=[dict(zip(FIELDS,x)) for x in (Counter(map(sig,json.loads(by_id[plan.case_id]['steps_json'])))-Counter(map(sig,plan.steps))).elements()]
        for step in expected_missing:
            item=trace(ev,step,pipeline); traces.append(dict(case_id=plan.case_id,**item)); gaps.append(item['first_gap'])
            clusters[item['first_gap']]['cases'].add(plan.case_id); clusters[item['first_gap']]['steps']+=1
        row['likely_source_component']=sorted(set(gaps))
        row['review_reasons']=plan.review_reasons
        row['actual_steps']=plan.steps
        row['expected_steps']=json.loads(by_id[plan.case_id]['steps_json'])
        ledger.append(row)
    (target/'ledger.json').write_text(json.dumps(ledger,default=str,indent=2),encoding='utf-8')
    (target/'traces.json').write_text(json.dumps(traces,default=str,indent=2),encoding='utf-8')
    with (target/'mismatch_ledger.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(ledger[0])); writer.writeheader()
        writer.writerows({k:json.dumps(v,default=str) if isinstance(v,(list,tuple,dict)) else v for k,v in row.items()} for row in ledger)
    report=dict(name=args.name,metrics=measured,clusters={k:dict(cases=sorted(v['cases']),rows=len(v['cases']),steps=v['steps']) for k,v in clusters.items()},
        elapsed_seconds=time.perf_counter()-tick,model_calls=pipeline.usage.summary()['model_calls'],
        output_unchanged=protected==hashlib.sha256((ROOT/'output.csv').read_bytes()).hexdigest(),dataset_unchanged=before==hashes(ROOT/'dataset'),
        source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'code').rglob('*.py')},
        schema_valid_rows=len(predictions),exposure='32 development-visible public samples; not blind validation.')
    (target/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    with (ROOT/'log.txt').open('a',encoding='utf-8') as f: f.write('\nStage 11 measured '+args.name+': '+json.dumps(report)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='source_hashes'},indent=2))

if __name__=='__main__': main()
