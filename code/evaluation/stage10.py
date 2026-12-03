"""Small local-only evaluations. Never invokes the 518-request production path."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import threading
import time
from ..ollama import OllamaClient
from ..planner.pipeline import AuditPipeline, read_csv, hashes
from ..planner.models import CasePlan
from .stage9 import metrics


class MemoryMonitor:
    """Sample process RSS, excluding GPU allocations (reported separately by Ollama)."""
    def __init__(self):
        self.peak = Counter()
        self.stop = threading.Event()
        self.error = None

    def sample(self):
        try:
            import psutil
            own = psutil.Process().memory_info().rss
            ollama = 0
            for p in psutil.process_iter(["name", "memory_info"]):
                try:
                    if "llama" in (p.info["name"] or "").lower():
                        ollama += p.info["memory_info"].rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            self.peak["python_rss_bytes"] = max(self.peak["python_rss_bytes"], own)
            self.peak["ollama_process_rss_bytes"] = max(self.peak["ollama_process_rss_bytes"], ollama)
        except ImportError:
            self.error = "psutil unavailable; process RSS not measured"

    def run(self):
        while not self.stop.is_set():
            self.sample()
            self.stop.wait(0.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, choices=[5, 32], required=True)
    parser.add_argument("--name", default=None)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    target = root/"evaluation/stage10"/(args.name or f"local_{args.limit}")
    target.mkdir(parents=True, exist_ok=False)
    dataset = root/"dataset"
    before = hashes(dataset)
    baseline_hash = hashlib.sha256((root/"output.csv").read_bytes()).hexdigest()
    source_hashes = {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/"code").rglob("*.py")}
    from ..investigation import ASSISTANT_SYSTEM as SYSTEM, ASSISTANT_TOOLS as TOOLS
    (target/"configuration.json").write_text(json.dumps(dict(source_hashes=source_hashes,system_prompt=SYSTEM,tools=TOOLS),indent=2),encoding="utf-8")
    client = OllamaClient()
    client.event_sink = lambda events: (target/"model_progress.json").write_text(json.dumps(events,indent=2),encoding="utf-8")
    verification = client.verify()
    requests = sorted(read_csv(dataset/"sample_deletion_requests.csv"), key=lambda r:r["case_id"])[:args.limit]
    # Predictions are fully completed before the separate evaluator reads labels.
    pipeline = AuditPipeline(dataset, root/".cache", investigate=True, client=client)
    pipeline.investigation_trace_sink = lambda traces: (target/"traces.json").write_text(json.dumps(traces,default=str,indent=2),encoding="utf-8")
    deterministic = AuditPipeline(dataset, root/".cache")
    monitor = MemoryMonitor()
    thread = threading.Thread(target=monitor.run, daemon=True)
    thread.start()
    tick = time.perf_counter()
    hybrid, baseline, cases = [], [], []
    for request in requests:
        base = deterministic.predict([request])[0]
        baseline.append(base)
        started = time.perf_counter()
        first = len(client.events)
        error = None
        try:
            result = pipeline.predict([request])[0]
        except Exception as exc:
            # Unexpected pipeline error: preserve the independently computed baseline and record failure.
            error = f"{type(exc).__name__}: {exc}"
            result = base
        hybrid.append(result)
        row = dict(case_id=request["case_id"], elapsed_seconds=time.perf_counter()-started,
            deterministic_seconds=base[2]/1000,
            model_calls=len(client.events)-first, tool_calls=len(pipeline.investigation_traces.get(request["case_id"],[])),
            error=error, investigation=pipeline.investigation_outcomes.get(request["case_id"]), status=result[1].deletion_status)
        cases.append(row)
        (target/"progress.json").write_text(json.dumps(cases,indent=2),encoding="utf-8")
        (target/"traces.json").write_text(json.dumps(pipeline.investigation_traces,default=str,indent=2),encoding="utf-8")
        print(json.dumps(row), flush=True)
    monitor.stop.set()
    thread.join(timeout=2)
    refs = [r for r in read_csv(dataset/"sample_output.csv") if r["case_id"] in {r["case_id"] for r in requests}]
    bm, _ = metrics(baseline,refs)
    hm, differences = metrics(hybrid,refs)
    # Score the actual emitted result, including complete baseline fallbacks.
    failed = {r["case_id"] for r in cases if r["error"] or (r.get("investigation") or {}).get("error")}
    pipeline.write_output(target/"predictions.csv",hybrid)
    (target/"attempts.json").write_text(json.dumps([dict(case_id=p.case_id,accepted=True, investigation_failed=p.case_id in failed,
        deletion_status=p.deletion_status,steps=p.steps) for _,p,_ in hybrid],indent=2),encoding="utf-8")
    deterministic.write_output(target/"deterministic.csv",baseline)
    latencies = [c["elapsed_seconds"] for c in cases]
    events = client.events
    token_sum = lambda k: sum(e[k] for e in events) if all(e[k] is not None for e in events) else None
    history_path = root/"evaluation/stage10_baseline/stage9_metrics.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else None
    report = dict(verification=verification, historical_stage9_32=history, case_selection="First N sample request IDs lexicographically, selected without labels",
        exposure="All 32 samples were previously exposed; these are not blind generalization results.",
        hybrid=hm, deterministic_current=bm, differences=differences, cases=cases,
        elapsed_seconds=time.perf_counter()-tick, latency_mean=statistics.mean(latencies), latency_median=statistics.median(latencies),
        latency_max=max(latencies), memory=dict(monitor.peak), memory_error=monitor.error,
        memory_scope="Sampled process RSS; Ollama sum includes server/runners. GPU VRAM excluded; api/ps reports model allocation.",
        ollama_ps=client.request("/api/ps"), model_calls=len(events), input_tokens=token_sum("input_tokens"),
        output_tokens=token_sum("output_tokens"), provider_inference_cost_usd=0,
        cost_scope="No paid inference; electricity and hardware costs not estimated", model_events=events,
        intent_usage=pipeline.usage.summary(), deterministic_intent_usage=deterministic.usage.summary(),
        total_actual_model_calls=len(events)+pipeline.usage.summary()['model_calls']+deterministic.usage.summary()['model_calls'],
        tool_counts=dict(Counter(t["tool"] for trace in pipeline.investigation_traces.values() for t in trace)),
        failures=len(failed), failure_rate=len(failed)/len(cases), baseline_preserved_cases=sum(p.steps==b.steps and p.deletion_status==b.deletion_status for (_,p,_),(_,b,_) in zip(hybrid,baseline)), output_baseline_unchanged=baseline_hash==hashlib.sha256((root/"output.csv").read_bytes()).hexdigest(),
        dataset_unchanged=before==hashes(dataset))
    (target/"report.json").write_text(json.dumps(report,default=str,indent=2),encoding="utf-8")
    keys=["status_accuracy","step_precision","step_recall","exact_row_accuracy","exact_sequence_accuracy"]
    lines=["# Stage 10 measured local evaluation", "", report["exposure"], "", f"Cases: {len(cases)}; investigation failures (baseline preserved): {len(failed)}.", "",
        "| Metric | Current deterministic | Local hybrid |", "|---|---:|---:|"]
    fmt=lambda m: "unavailable" if m["value"] is None else f'{m["value"]:.3%} ({m["numerator"]}/{m["denominator"]})'
    lines += [f"| {k} | {fmt(bm[k])} | {fmt(hm[k])} |" for k in keys]
    if history:
        lines += ["", "Historical Stage 9 public sample baseline (32 cases):", "",
            "| Metric | Stage 9 saved checkpoint |", "|---|---:|"]
        lines += [f"| {k} | {fmt(history[k])} |" for k in keys]
    lines += ["",f"Latency mean/median/max: {report['latency_mean']:.2f}/{report['latency_median']:.2f}/{report['latency_max']:.2f} seconds.",
        f"Model calls: {len(events)}; read-only tool calls including finish attempts: {sum(report['tool_counts'].values())}.",
        f"Input/output tokens: {report['input_tokens']}/{report['output_tokens']}. Paid inference cost: $0.",
        f"Sampled peak RSS bytes: {report['memory']}. GPU allocations are recorded in report.json api/ps, not included in RSS.",
        f"Root baseline unchanged: {report['output_baseline_unchanged']}; dataset unchanged: {report['dataset_unchanged']}.",
        "", "The assistant selects existing evidence observations. Verified selections rerun deterministic policy and planning. Investigation failure preserves the complete baseline; failures remain reported. No unsupported accuracy claim is made."]
    (target/"report.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("\n".join(lines),flush=True)


if __name__ == "__main__":
    main()
