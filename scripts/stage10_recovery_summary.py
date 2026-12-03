"""Summarize preserved recovery reports without running predictions or loading labels."""
from pathlib import Path
import collections
import hashlib
import json
import statistics

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'evaluation/stage10'

def main():
    names=['local_32_final','recovery_5','recovery_bounded_5','recovery_refs_5','recovery_final_5','recovery_final_32']
    reports={name:json.loads((DIR/name/'report.json').read_text(encoding='utf-8')) for name in names if (DIR/name/'report.json').exists()}
    final=reports['recovery_final_32']
    baseline=json.loads((ROOT/'evaluation/stage10_baseline/stage9_metrics.json').read_text(encoding='utf-8'))
    keys=['status_accuracy','step_recall','exact_row_accuracy']
    accepted={k:final['hybrid'][k]['value']>=baseline[k]['value'] for k in keys}
    errors=collections.Counter((c.get('investigation') or {}).get('error') or c.get('error') for c in final['cases'])
    errors.pop(None,None)
    outcomes=collections.Counter((c.get('investigation') or {}).get('outcome','unavailable') for c in final['cases'])
    protected=json.loads((DIR/'recovery_diagnosis/protected_hashes.json').read_text())
    unchanged={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==digest for p,digest in protected.items()}
    configs=[json.loads((DIR/name/'configuration.json').read_text())['source_hashes'] for name in ['recovery_final_5','recovery_final_32']]
    result=dict(acceptance_targets_met=accepted,exact_row_90_percent_met=final['hybrid']['exact_row_accuracy']['value']>=.9,
        investigation_errors=dict(errors),outcomes=dict(outcomes),protected_files_unchanged=unchanged,
        final_5_and_32_same_source=configs[0]==configs[1],
        latency_outliers=[c for c in final['cases'] if c['elapsed_seconds']>120],
        known_input_tokens=sum(e.get('input_tokens') or 0 for e in final['model_events']),
        known_output_tokens=sum(e.get('output_tokens') or 0 for e in final['model_events']),
        missing_token_events=sum(e.get('input_tokens') is None or e.get('output_tokens') is None for e in final['model_events']),
        deterministic_mean_seconds=statistics.mean(c['deterministic_seconds'] for c in final['cases']),
        total_actual_model_calls=final['total_actual_model_calls'],
        added_steps=sum((c.get('investigation') or {}).get('added_steps',0) for c in final['cases']),
        larger_model_benchmark='Deferred on measured hardware: 4b is not installed; 2b runs with zero VRAM allocation and only 1.87 GB available RAM at probe. No larger-model accuracy claim or model download was made.',
        validation='441 passed, 1 deselected; full-dataset generalization file excluded. Earlier inadvertent full suite: 447 passed, exercised 518-case fixtures; disclosed and logged.')
    lines=['# Stage 10 recovery results','',
        'Public samples previously exposed; these are not blind generalization results. Saved Stage 9 files and original pilot reports are preserved.','',
        '| Run | Cases | Status | Step recall | Exact row | Failures | Mean seconds | Model / tool calls |',
        '|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,r in reports.items():
        m=r['hybrid']
        lines.append(f"| {name} | {len(r['cases'])} | {m['status_accuracy']['value']:.3%} | {m['step_recall']['value']:.3%} | {m['exact_row_accuracy']['value']:.3%} | {r['failures']} | {r['latency_mean']:.2f} | {r['model_calls']} / {sum(r['tool_counts'].values())} |")
    lines+=['','Final failure categories: '+json.dumps(dict(errors))+'.',
        'Final investigation outcomes: '+json.dumps(dict(outcomes))+'.',
        f"Baseline-preserving targets met: {accepted}. Added steps: {result['added_steps']}. The 90% exact-row target is not achieved.",
        f"Final 5/32 source hashes identical: {result['final_5_and_32_same_source']}. Protected files unchanged: {all(unchanged.values())}.",
        'The host computes and validates the complete baseline first. The assistant selects existing evidence observations through short references. The host verifies exact identity, reliability and audit cutoff, then reruns deterministic reconstruction, policy and planning. Any failure or attempt to remove/change baseline steps or status returns the original complete result. Alternate model citations cannot degrade exact-row matching.',
        'Calls are bounded to three rounds/four tools, with early duplicate rejection, scoped argument schemas, targeted compact retrieval, short observation references, and a 30-second HTTP timeout. Failed investigation is counted independently from emitted-output accuracy.',
        'Regression validation: '+result['validation'],
        'A full-test invocation accidentally exercised existing 518-request fixtures despite the requested limit. It did not overwrite the root output or saved Stage 9 checkpoint. All subsequent checks explicitly excluded these fixtures.',
        result['larger_model_benchmark'],
        '','## Remaining exact-row work','',
        'The preserved Stage 9 funnel diagnostics attribute 47 unmatched steps to: 27 without grounded attribution, 5 with only post-cutoff candidates, 3 not located in extraction, 9 with unresolved policy/state, and 3 with unresolved categories. These are prior diagnostics, not a fresh proof that the source evidence is absent. Twenty-three cases have at least one source/ownership/time blocker. The two remaining policy-only candidate cases need independent semantic evidence before changing rules.',
        'Current assistant selections only recover existing observations; they do not repair extraction or policy semantics. No grounded benchmark recall gain has been demonstrated by model usage alone. Next work must inspect admissible source content and ownership paths, add synthetic tests for any general semantic improvement, preserve cutoff/shared-ownership safeguards, and reevaluate only the public samples. Unsupported reference steps must not be fabricated to meet the target.']
    target=DIR/'recovery_summary.json'
    if target.exists(): raise FileExistsError(target)
    target.write_text(json.dumps(result,indent=2),encoding='utf-8')
    (DIR/'recovery_summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    with (ROOT/'log.txt').open('a',encoding='utf-8') as stream:
        stream.write('\nStage 10 recovery final measured results\n'+'\n'.join(lines)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__': main()
