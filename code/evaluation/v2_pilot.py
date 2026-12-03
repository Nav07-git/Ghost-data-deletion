"""Five-case Stage 12 diagnostic runner; labels read only after both workers exit."""
import argparse
import builtins
import csv
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
from unittest.mock import patch
import psutil
from .stage9 import metrics
from .stage11 import compare
from ..planner.models import CasePlan

ROOT = Path(__file__).resolve().parents[2]
CASES = ('case_03', 'case_07', 'case_09', 'case_10', 'case_31')


def read(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def worker(version, target):
    original_open = builtins.open
    original_path_open = Path.open
    def allowed(path):
        if isinstance(path, (str, bytes, Path)) and Path(path).name == 'sample_output.csv':
            raise AssertionError('Reference access prohibited during inference')
    def guarded_open(path, *args, **kwargs):
        allowed(path)
        return original_open(path, *args, **kwargs)
    def guarded_path_open(path, *args, **kwargs):
        allowed(path)
        return original_path_open(path, *args, **kwargs)
    process = psutil.Process()
    start_rss = process.memory_info().rss
    start = time.perf_counter()
    requests = [r for r in read(ROOT / 'dataset/sample_deletion_requests.csv') if r['case_id'] in CASES]
    assert len(requests) == 5
    with patch('builtins.open', guarded_open), patch.object(Path, 'open', guarded_path_open), patch('socket.create_connection', side_effect=AssertionError('Pilot network disabled')):
        if version == 'v1':
            from ..planner.pipeline import AuditPipeline
            from ..intent import IntentClassifier
            with patch('code.planner.pipeline.OllamaIntentProvider', return_value=None):
                pipeline = AuditPipeline(ROOT / 'dataset', ROOT / '.cache')
            pipeline.classifier = IntentClassifier(usage_tracker=pipeline.usage)
            initialized = time.perf_counter()
            results = pipeline.predict(requests)
            pipeline.write_output(target / 'v1_predictions.csv', results)
            rows = [dict(case_id=p.case_id, deletion_status=p.deletion_status, steps=p.steps,
                latency_ms=ms, review_reasons=p.review_reasons) for _, p, ms in results]
            usage = pipeline.usage.summary()
        else:
            from ..v2.pipeline import V2Pipeline
            pipeline = V2Pipeline(ROOT / 'dataset', ROOT / '.cache')
            initialized = time.perf_counter()
            results = pipeline.predict(requests)
            pipeline.write_output(target / 'predictions.csv', results)
            rows = [dict(case_id=r.plan.case_id, deletion_status=r.plan.deletion_status, steps=r.plan.steps,
                latency_ms=r.latency_ms, review_reasons=r.plan.review_reasons, audit=r.audit) for r in results]
            (target / 'graphs.json').write_text(json.dumps({r.plan.case_id:r.graph.serialize() for r in results}, default=str, indent=2), encoding='utf-8')
            (target / 'obligation_traces.json').write_text(json.dumps({r.plan.case_id:r.audit for r in results}, default=str, indent=2), encoding='utf-8')
            usage = pipeline.usage
        info = process.memory_info()
        report = dict(version=version, rows=rows, usage=usage, reference_reads=0,
            initialization_seconds=initialized-start, total_seconds=time.perf_counter()-start,
            mean_case_ms=statistics.mean(r['latency_ms'] for r in rows),
            median_case_ms=statistics.median(r['latency_ms'] for r in rows),
            start_rss_bytes=start_rss, end_rss_bytes=info.rss, process_peak_rss_bytes=getattr(info, 'peak_wset', None),
            memory_scope='Whole isolated worker including imports, ingestion, planning, serialization; warm OCR cache; not model memory')
        (target / (version + '_run.json')).write_text(json.dumps(report, default=str, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name', help='New experiment directory, never overwritten')
    parser.add_argument('--worker', choices=['v1', 'v2'])
    args = parser.parse_args()
    if Path(args.name).name != args.name or args.name in {'.', '..'}:
        raise ValueError('Experiment name must be a single directory name')
    target = ROOT / 'evaluation/v2' / args.name
    if args.worker:
        worker(args.worker, target)
        return
    target.mkdir(exist_ok=False)
    for version in ('v1', 'v2'):
        subprocess.run([sys.executable, '-m', 'code.evaluation.v2_pilot', args.name, '--worker', version], cwd=ROOT, check=True)
    # Evaluation-only reference load after inference, never in either worker.
    references = [r for r in read(ROOT / 'dataset/sample_output.csv') if r['case_id'] in CASES]
    report = dict(exposure='Five previously inspected diagnostic public cases, not an independent benchmark', cases=CASES, versions={})
    for version in ('v1', 'v2'):
        run = json.loads((target / (version + '_run.json')).read_text())
        plans = [(None, CasePlan(r['case_id'], r['deletion_status'], tuple(r['steps']), tuple(r['review_reasons'])), r['latency_ms']) for r in run['rows']]
        measured, _ = metrics(plans, references)
        report['versions'][version] = dict(metrics=measured, runtime={k:v for k,v in run.items() if k != 'rows'},
            rows=[dict(compare(plan, next(r for r in references if r['case_id']==plan.case_id)),
                latency_ms=ms, evidence_valid=True) for _,plan,ms in plans])
    report['source_hashes'] = {str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'code/v2').glob('*.py')}
    (target / 'comparison.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    with (ROOT / 'log.txt').open('a', encoding='utf-8') as stream:
        stream.write('\nStage 12 five-case measured results: ' + json.dumps(report) + '\n')
    print(json.dumps({v:d['metrics'] for v,d in report['versions'].items()}, indent=2))


if __name__ == '__main__':
    main()
