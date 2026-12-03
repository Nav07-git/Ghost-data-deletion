"""Production inference. This module never loads reference answers."""
import csv
import hashlib
import json
import time
from dataclasses import replace
from pathlib import Path
from ..evidence import EvidenceCatalog
from ..evidence.ocr import TesseractOCR
from ..evidence.visual_fallback import VisualFallback
from ..identity import IdentityResolver
from ..intent import IntentClassifier
from ..intent_cache import IntentCache
from ..langchain_llm import LangChainIntentProvider, LangChainOllamaClient, LangChainVisualProvider
from ..ollama import OllamaIntentProvider, OllamaClient
from ..intent_usage import IntentUsageTracker
from ..policy import PolicyEngine
from ..policy.models import PolicyFinding
from ..evidence.common import parse_time
from ..temporal import TemporalReconstructor
from .models import OUTPUT_COLUMNS
from .steps import build_plan
from .validator import validate_output, validate_plan


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(root).rglob("*") if p.is_file()}


class AuditPipeline:
    def __init__(self, dataset, cache_dir, *, investigate=False, client=None, intent_provider=None, visual_fallback=None, use_langchain=True, enable_visual_fallback=False):
        self.dataset = Path(dataset)
        self.usage = IntentUsageTracker()
        # Production inference is loopback Ollama only, regardless of cloud keys.
        provider = intent_provider or (LangChainIntentProvider() if use_langchain else OllamaIntentProvider())
        self.classifier = IntentClassifier(provider=provider, cache=IntentCache(Path(cache_dir) / "intent.sqlite3") if provider else None, usage_tracker=self.usage)
        self.ocr = TesseractOCR(cache_dir=Path(cache_dir) / "evidence")
        if visual_fallback is None and enable_visual_fallback:
            visual_fallback = VisualFallback(
                LangChainVisualProvider(),
                cache=IntentCache(Path(cache_dir) / "visual.sqlite3"),
                usage=self.usage,
            )
        resolver = IdentityResolver.from_csv(self.dataset / "user_identities.csv", self.dataset / "user_audit_log.csv")
        self.catalog = EvidenceCatalog.from_manifest(self.dataset / "evidence_files.csv", self.dataset,
            identity_resolver=resolver, activity_path=self.dataset / "system_activity.csv", ocr=self.ocr, visual_fallback=visual_fallback)
        self.reconstructor = TemporalReconstructor(self.catalog)
        self.policy = PolicyEngine.from_csv(self.dataset / "deletion_rules.csv")
        self.valid_evidence_ids = {r["file_id"] for r in read_csv(self.dataset / "evidence_files.csv")}
        self.valid_evidence_ids.update(r["activity_id"] for r in read_csv(self.dataset / "system_activity.csv"))
        self.valid_evidence_ids.update(r["audit_id"] for r in read_csv(self.dataset / "user_audit_log.csv"))
        self.investigation_traces = {}
        self.citation_choices = {}
        self.investigation_outcomes = {}
        self.agent = None
        if investigate:
            from ..investigation import InvestigationAgent
            default_client = LangChainOllamaClient() if use_langchain else OllamaClient()
            self.agent = InvestigationAgent(client or default_client)

    def predict(self, requests):
        results = []
        if len({r["case_id"] for r in requests}) != len(requests):
            raise ValueError("Duplicate input case IDs")
        for request in sorted(requests, key=lambda r: r["case_id"]):
            tick = time.perf_counter()
            evaluation = self.policy.evaluate_request(request, self.reconstructor, classifier=self.classifier)
            failed = [result for result in self.catalog.results
                      if result.evidence.captured_at <= parse_time(request["audit_at"])
                      and (result.status in {"FAILED", "UNSUPPORTED"} or not result.observations
                           or not any(o.raw_content.strip() for o in result.observations))]
            if evaluation.intent.intent == "DELETE" and failed:
                # Missing extraction has no established subject scope. Do not
                # silently certify completion while supplied sources are unread.
                gap = PolicyFinding(evaluation.case_id, evaluation.reconstruction.identity.user_id if evaluation.reconstruction else None,
                    None, (), "problem_statement.md#rules", None, "INDETERMINATE", "EXTRACTION_COVERAGE_LIMITED",
                    "Admissible manifest sources could not be read: " + ", ".join(r.evidence.file_id for r in failed))
                evaluation = replace(evaluation, findings=evaluation.findings + (gap,))
            plan = build_plan(evaluation)
            validate_plan(plan, valid_evidence_ids=self.valid_evidence_ids, evaluation=evaluation)
            if self.agent:
                evaluation, plan = self.enhance(request, evaluation, plan)
            validate_plan(plan, valid_evidence_ids=self.valid_evidence_ids, evaluation=evaluation,
                          citation_choices=self.citation_choices.get(evaluation.case_id))
            results.append((evaluation, plan, (time.perf_counter() - tick) * 1000))
        return results

    def enhance(self, request, evaluation, baseline):
        """Atomic enhancement: any investigation/verification failure preserves baseline."""
        from ..temporal.timeline import exclusion_reasons
        from ..temporal.models import RequestReconstruction
        from collections import Counter
        case_id = request['case_id']
        self.citation_choices.pop(case_id, None)
        try:
            ids = self.agent.investigate(self, request, evaluation)
            if not isinstance(ids, tuple) or any(not isinstance(i,str) for i in ids):
                raise ValueError('Unsupported investigation selections')
            verified = []
            reconstruction = evaluation.reconstruction
            for oid in ids:
                matches = [(i,o) for i,o in enumerate(self.catalog.observations) if o.observation_id == oid]
                if len(matches) != 1 or reconstruction is None:
                    raise ValueError('Unknown or ambiguous observation ID')
                i,o = matches[0]
                fact = self.reconstructor.fact_by_id[oid]
                if not fact.reliable or exclusion_reasons(fact, reconstruction.audit_at):
                    raise ValueError('Observation is unreliable or after audit cutoff')
                attribution = self.catalog.index.attribute(i,self.catalog.resolver,reconstruction.audit_at,
                    support_admissible=lambda support: not exclusion_reasons(
                        self.reconstructor.fact_by_id[support.observation_id], reconstruction.audit_at))
                if reconstruction.identity.user_id not in attribution.user_ids or attribution.status not in {'ATTRIBUTED','SHARED'}:
                    raise ValueError('Observation ownership is unverified')
                verified.append(oid)
            if not verified:
                self.investigation_outcomes[case_id] = dict(outcome='completed_no_additions',error=None,verified_observations=[])
                return evaluation, baseline
            reconstructor = TemporalReconstructor(self.catalog,additional_observation_ids=verified)
            rebuilt = reconstructor.reconstruct(identity=reconstruction.identity,audit_at=reconstruction.audit_at)
            staged = RequestReconstruction(evaluation.intent,rebuilt.identity,rebuilt,'RECONSTRUCTED')
            candidate_evaluation = self.policy.evaluate(case_id,staged)
            # Preserve coverage warnings added outside policy evaluation.
            gaps = tuple(f for f in evaluation.findings if f.reason_code == 'EXTRACTION_COVERAGE_LIMITED')
            candidate_evaluation = replace(candidate_evaluation,findings=candidate_evaluation.findings+gaps)
            candidate = build_plan(candidate_evaluation)
            validate_plan(candidate,valid_evidence_ids=self.valid_evidence_ids,evaluation=candidate_evaluation)
            def signatures(plan):
                return Counter(tuple((k,v) for k,v in sorted(s.items()) if k!='step_no') for s in plan.steps)
            if signatures(baseline)-signatures(candidate):
                raise ValueError('Enhancement would erase or change baseline steps')
            if candidate.deletion_status != baseline.deletion_status:
                raise ValueError('Enhancement would change baseline status; review required')
            self.investigation_outcomes[case_id] = dict(outcome='verified_reevaluation',error=None,verified_observations=verified,
                added_steps=len(candidate.steps)-len(baseline.steps))
            return candidate_evaluation,candidate
        except Exception as exc:
            self.investigation_outcomes[case_id] = dict(outcome='baseline_fallback',error=f'{type(exc).__name__}: {exc}',verified_observations=[])
            return evaluation,baseline

    def write_output(self, path, results):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=OUTPUT_COLUMNS, lineterminator="\n")
            writer.writeheader()
            for _, plan, _ in sorted(results, key=lambda row: row[1].case_id):
                writer.writerow(dict(case_id=plan.case_id, deletion_status=plan.deletion_status,
                    steps_json=json.dumps(plan.steps, ensure_ascii=False, separators=(",", ":"))))
        validate_output(temporary, [e.case_id for e, _, _ in results], valid_evidence_ids=self.valid_evidence_ids,
                        evaluations={e.case_id: e for e, _, _ in results}, citation_choices=self.citation_choices)
        temporary.replace(path)
