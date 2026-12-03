"""Deterministic V2 prototype; no provider construction or reference-file reads."""
from dataclasses import dataclass, replace
from pathlib import Path
import csv
import json
import time
from ..evidence import EvidenceCatalog
from ..evidence.ocr import TesseractOCR
from ..evidence.common import parse_time
from ..identity import IdentityResolver
from ..intent import IntentClassifier
from ..policy import PolicyEngine
from ..policy.models import PolicyFinding
from ..temporal import TemporalReconstructor
from ..planner.models import OUTPUT_COLUMNS
from .graph import build_graph
from .obligations import obligations_for
from .planner import build_plan
from .validator import require_valid


@dataclass
class Result:
    evaluation: object
    obligations: tuple
    graph: object
    plan: object
    audit: dict
    latency_ms: float


def compile_evaluation(evaluation, valid_evidence_ids):
    start = time.perf_counter()
    obligations = obligations_for(evaluation)
    graph = build_graph(evaluation, obligations)
    plan = build_plan(evaluation, obligations)
    report = require_valid(evaluation, obligations, plan, valid_evidence_ids)
    return Result(evaluation, obligations, graph, plan, report, (time.perf_counter() - start) * 1000)


class V2Pipeline:
    def __init__(self, dataset, cache_dir):
        self.dataset = Path(dataset)
        self.classifier = IntentClassifier()  # Explicitly provider-free.
        resolver = IdentityResolver.from_csv(self.dataset / 'user_identities.csv', self.dataset / 'user_audit_log.csv')
        self.catalog = EvidenceCatalog.from_manifest(self.dataset / 'evidence_files.csv', self.dataset,
            identity_resolver=resolver, activity_path=self.dataset / 'system_activity.csv',
            ocr=TesseractOCR(cache_dir=Path(cache_dir) / 'evidence'))
        self.reconstructor = TemporalReconstructor(self.catalog)
        self.policy = PolicyEngine.from_csv(self.dataset / 'deletion_rules.csv')
        self.valid_evidence_ids = set()
        for filename, column in [('evidence_files.csv', 'file_id'), ('system_activity.csv', 'activity_id'), ('user_audit_log.csv', 'audit_id')]:
            with (self.dataset / filename).open(encoding='utf-8-sig', newline='') as stream:
                self.valid_evidence_ids.update(r[column] for r in csv.DictReader(stream))
        self.usage = dict(model_calls=0, input_tokens=0, output_tokens=0, tool_calls=0,
            reason='No independently verifiable, plan-changing LLM question established in this prototype')

    def predict(self, requests):
        if len({r['case_id'] for r in requests}) != len(requests):
            raise ValueError('Duplicate case IDs')
        results = []
        for request in sorted(requests, key=lambda r: r['case_id']):
            start = time.perf_counter()
            evaluation = self.policy.evaluate_request(request, self.reconstructor, classifier=self.classifier)
            failed = [r for r in self.catalog.results if r.evidence.captured_at <= parse_time(request['audit_at'])
                and (r.status in {'FAILED', 'UNSUPPORTED'} or not r.observations or not any(o.raw_content.strip() for o in r.observations))]
            if evaluation.intent.intent == 'DELETE' and failed:
                gap = PolicyFinding(evaluation.case_id, evaluation.reconstruction.identity.user_id if evaluation.reconstruction else None,
                    None, (), 'problem_statement.md#rules', None, 'INDETERMINATE', 'EXTRACTION_COVERAGE_LIMITED',
                    'Admissible sources could not be read: ' + ', '.join(r.evidence.file_id for r in failed))
                evaluation = replace(evaluation, findings=evaluation.findings + (gap,))
            result = compile_evaluation(evaluation, self.valid_evidence_ids)
            result.latency_ms = (time.perf_counter() - start) * 1000
            results.append(result)
        return results

    def write_output(self, path, results):
        path = Path(path)
        if path.resolve() == (Path(__file__).resolve().parents[2] / 'output.csv').resolve() or path.resolve().is_relative_to(self.dataset.resolve()):
            raise ValueError('V2 experiments cannot overwrite production or dataset output')
        path.parent.mkdir(parents=True, exist_ok=True)
        # Refuse existing artifacts; no silent experiment replacement.
        with path.open('x', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=OUTPUT_COLUMNS, lineterminator='\n')
            writer.writeheader()
            for result in sorted(results, key=lambda r: r.plan.case_id):
                require_valid(result.evaluation, result.obligations, result.plan, self.valid_evidence_ids)
                writer.writerow(dict(case_id=result.plan.case_id, deletion_status=result.plan.deletion_status,
                    steps_json=json.dumps(result.plan.steps, separators=(',', ':'))))
