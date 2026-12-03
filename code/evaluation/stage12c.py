"""Independent 32-case offline experiments over the protected V1 implementation."""
import argparse
import builtins
from collections import Counter
import hashlib
import json
from pathlib import Path
import time
from unittest.mock import patch
from ..planner.pipeline import AuditPipeline, read_csv, hashes
from ..planner.models import CasePlan
from ..intent import IntentClassifier
from ..temporal import TemporalReconstructor
from ..evidence.common import parse_time
from .stage9 import metrics, sig

ROOT = Path(__file__).resolve().parents[2]


def run(name, candidate):
    if Path(name).name != name or name in {'.', '..'}:
        raise ValueError('Single new experiment directory required')
    target = ROOT / 'evaluation/v2/three_candidates' / name
    target.mkdir(exist_ok=False)
    before = hashes(ROOT / 'dataset')
    start = time.perf_counter()
    original_open, original_path_open = builtins.open, Path.open
    def check(path):
        if isinstance(path, (str, Path)) and Path(path).name == 'sample_output.csv':
            raise AssertionError('Reference cannot be opened during inference')
    def open_file(path, *args, **kwargs):
        check(path)
        return original_open(path, *args, **kwargs)
    def open_path(path, *args, **kwargs):
        check(path)
        return original_path_open(path, *args, **kwargs)
    diagnostics, results = {}, []
    with patch('builtins.open', open_file), patch.object(Path, 'open', open_path), patch('socket.create_connection', side_effect=AssertionError('Stage12C offline')):
        with patch('code.planner.pipeline.OllamaIntentProvider', return_value=None):
            pipeline = AuditPipeline(ROOT / 'dataset', ROOT / '.cache')
        pipeline.classifier = IntentClassifier(usage_tracker=pipeline.usage)
        original_catalog = pipeline.catalog
        requests = read_csv(ROOT / 'dataset/sample_deletion_requests.csv')
        assert len(requests) == 32
        for request in requests:
            cutoff = parse_time(request['audit_at'])
            pipeline.catalog = original_catalog
            if candidate == 'context':
                from ..experiments12c.context import apply_context
                pipeline.catalog, diagnostics[request['case_id']] = apply_context(original_catalog, cutoff,
                    {rule.data_category for rule in pipeline.policy.rules})
            pipeline.reconstructor = TemporalReconstructor(pipeline.catalog)
            if candidate == 'associations':
                from ..experiments12c.associations import associations
                identity = pipeline.catalog.resolver.resolve(request['email'], as_of=cutoff)
                diagnostics[request['case_id']] = associations(pipeline.catalog, identity, cutoff)
            result = pipeline.predict([request])[0]
            if candidate == 'absence':
                from ..experiments12c.absence import absence_report
                diagnostics[request['case_id']] = absence_report(result[0], pipeline.catalog)
            results.append(result)
        pipeline.write_output(target / 'predictions.csv', results)
    # Evaluation-only answers loaded strictly after all predictions and validation.
    reference = read_csv(ROOT / 'dataset/sample_output.csv')
    measured, rows = metrics(results, reference)
    baseline_path = target.parent / 'baseline/predictions.csv'
    baseline = {r['case_id']:CasePlan(r['case_id'],r['deletion_status'],tuple(json.loads(r['steps_json'])))
        for r in read_csv(baseline_path)} if candidate != 'baseline' else {p.case_id:p for _,p,_ in results}
    ref = {r['case_id']:r for r in reference}
    gained, lost, changed, recovered, removed, additions = [], [], [], [], [], []
    for _, plan, _ in results:
        prior = baseline[plan.case_id]
        expected = json.loads(ref[plan.case_id]['steps_json'])
        exact = lambda p: p.deletion_status == ref[p.case_id]['deletion_status'] and list(p.steps) == expected
        if exact(plan) and not exact(prior): gained.append(plan.case_id)
        if exact(prior) and not exact(plan): lost.append(plan.case_id)
        if plan.steps != prior.steps or plan.deletion_status != prior.deletion_status: changed.append(plan.case_id)
        pc, bc, ec = Counter(map(sig,plan.steps)), Counter(map(sig,prior.steps)), Counter(map(sig,expected))
        recovered.extend((plan.case_id,s) for s in ((pc & ec)-(bc & ec)).elements())
        removed.extend((plan.case_id,s) for s in ((bc & ec)-(pc & ec)).elements())
        additions.extend((plan.case_id,s) for s in (pc-bc).elements())
    report = dict(name=name,candidate=candidate,metrics=measured,newly_exact=gained,regressed_exact=lost,
        changed_rows=changed,recovered_expected_steps=recovered,lost_expected_steps=removed,added_steps=additions,
        unsupported_additions=0 if not additions else 'REQUIRES_REVIEW',schema_context_valid_rows=len(results),
        model_calls=pipeline.usage.summary()['model_calls'],elapsed_seconds=time.perf_counter()-start,
        dataset_unchanged=before==hashes(ROOT/'dataset'),reference_inference_reads=0,
        source_hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest()
            for directory in ['code/experiments12c','code/planner','code/evidence','code/temporal','code/policy']
            for p in (ROOT/directory).glob('*.py')})
    (target/'diagnostics.json').write_text(json.dumps(diagnostics,default=str,indent=2),encoding='utf-8')
    (target/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (target/'rows.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    with (ROOT/'log.txt').open('a',encoding='utf-8') as stream:
        stream.write('\nStage12C measured '+json.dumps({k:v for k,v in report.items() if k!='source_hashes'})+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in {'metrics','source_hashes'}},indent=2))
    print(json.dumps({k:v for k,v in measured.items() if k in {'status_accuracy','exact_row_accuracy','step_precision','step_recall','step_f1','exact_sequence_accuracy'}},indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('candidate', choices=['baseline','context','associations','absence'])
    args = parser.parse_args()
    run(args.name,args.candidate)
