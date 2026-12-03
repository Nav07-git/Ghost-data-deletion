"""Stage 9 evaluation only: exposed samples, stage funnel and checkpoints."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import pickle
import shutil
import time
from ..planner.pipeline import AuditPipeline, read_csv, hashes

FIELDS = ('phase', 'operation', 'system_id', 'resource_id', 'state', 'evidence_id')


def sig(step):
    return tuple(step[k] for k in FIELDS)


def ratio(n, d):
    return dict(numerator=n, denominator=d, value=n/d if d else None)


def split(references):
    # Preserve the handoff utility's exact reproducible 22/10 partition. ALL
    # labels were already read in earlier stages, so neither group is blind.
    check = set()
    for status in ('COMPLETE', 'INCOMPLETE', 'NOT_APPLICABLE'):
        group = sorted(r['case_id'] for r in references if r['deletion_status'] == status)
        check.update(c for i, c in enumerate(group) if i % 3 == 2)
    return {'tuning_exposed': sorted(r['case_id'] for r in references if r['case_id'] not in check),
            'previously_exposed_check': sorted(check)}


def metrics(predictions, references):
    by_id = {p.case_id: p for _, p, _ in predictions}
    totals = Counter()
    phase = defaultdict(Counter)
    classes = defaultdict(Counter)
    partial_fields = Counter()
    positional_fields = Counter()
    rows = []
    for ref in references:
        p = by_id[ref['case_id']]
        expected, actual = json.loads(ref['steps_json']), list(p.steps)
        ec, ac = Counter(map(sig, expected)), Counter(map(sig, actual))
        match = ec & ac
        em, am = list((ec-ac).elements()), list((ac-ec).elements())
        missing, extra = list(em), list(am)
        pairs = []
        # Partial matching is explicitly diagnostic, not precision credit.
        candidates = sorted((sum(x != y for x, y in zip(e, a)), e, a)
                            for e in em for a in am)
        for distance, e, a in candidates:
            if distance <= 2 and e in em and a in am:
                em.remove(e); am.remove(a)
                wrong = [f for f, x, y in zip(FIELDS, e, a) if x != y]
                pairs.append(dict(expected=dict(zip(FIELDS, e)), actual=dict(zip(FIELDS, a)), wrong_fields=wrong))
                partial_fields.update(wrong)
        exact = expected == actual and p.deletion_status == ref['deletion_status']
        for e, a in zip(expected, actual):
            positional_fields.update(f for f in FIELDS if e[f] == a[f])
        totals['field_positions'] += max(len(expected), len(actual))
        totals['duplicates'] += sum(max(0, count-1) for count in ac.values())
        totals['not_applicable_agreement'] += (p.deletion_status == 'NOT_APPLICABLE') == (ref['deletion_status'] == 'NOT_APPLICABLE')
        totals.update(rows=1, status=p.deletion_status == ref['deletion_status'], exact=exact,
                      expected=len(expected), predicted=len(actual), matched=sum(match.values()),
                      equal_multisets=ec == ac, conditional_order=(ec == ac and expected == actual),
                      exact_sequence=expected == actual)
        for state in ('COMPLETE', 'INCOMPLETE', 'NOT_APPLICABLE'):
            classes[state].update(expected=ref['deletion_status'] == state, predicted=p.deletion_status == state,
                                  correct=ref['deletion_status'] == p.deletion_status == state)
        for s in expected: phase[s['phase']]['expected'] += 1
        for s in actual: phase[s['phase']]['predicted'] += 1
        for s, n in match.items(): phase[s[0]]['matched'] += n
        # Conditional evidence accuracy: align five-field semantic keys with
        # multisets, including every citation mismatch in the denominator.
        es, ps = Counter(tuple(s[k] for k in FIELDS[:-1]) for s in expected), Counter(tuple(s[k] for k in FIELDS[:-1]) for s in actual)
        totals['semantic_without_evidence'] += sum((es & ps).values())
        rows.append(dict(case_id=p.case_id, expected_status=ref['deletion_status'], actual_status=p.deletion_status,
            exact=exact, missing=[dict(zip(FIELDS, s)) for s in missing], extra=[dict(zip(FIELDS, s)) for s in extra],
            partial_pairs=pairs, incorrect_field_count=sum(len(x['wrong_fields']) for x in pairs),
            wrong_order_only=ec == ac and expected != actual, review_reasons=p.review_reasons))
    n = totals['matched']; d = totals['expected'] + totals['predicted']
    return dict(status_accuracy=ratio(totals['status'], totals['rows']), exact_row_accuracy=ratio(totals['exact'], totals['rows']),
        step_precision=ratio(n, totals['predicted']), step_recall=ratio(n, totals['expected']), step_f1=ratio(2*n, d),
        exact_sequence_accuracy=ratio(totals['exact_sequence'], totals['rows']),
        conditional_order_accuracy=ratio(totals['conditional_order'], totals['equal_multisets']),
        evidence_accuracy_on_semantic_matches=ratio(n, totals['semantic_without_evidence']),
        field_accuracy_positional={f:ratio(positional_fields[f], totals['field_positions']) for f in FIELDS},
        not_applicable_one_vs_rest_accuracy=ratio(totals['not_applicable_agreement'],totals['rows']),
        duplicate_steps=totals['duplicates'],
        classes={s: dict(precision=ratio(c['correct'],c['predicted']), recall=ratio(c['correct'],c['expected'])) for s,c in classes.items()},
        phases={s: dict(precision=ratio(c['matched'],c['predicted']), recall=ratio(c['matched'],c['expected'])) for s,c in phase.items()},
        missing_steps=totals['expected']-n, extra_steps=totals['predicted']-n,
        partial_mismatch_fields=dict(partial_fields)), rows


def funnel(evaluation, expected, catalog, resolver):
    """Locate the earliest missing prerequisite, without using reference as proof."""
    reconstruction = evaluation.reconstruction
    candidates = [(i, o) for i, o in enumerate(catalog.observations)
                  if o.resource_id == expected['resource_id'] and o.source_system == expected['system_id']]
    candidates.sort(key=lambda pair: (pair[1].evidence_id != expected['evidence_id'], pair[1].fact_kind == 'OPERATION_CLAIM', pair[1].captured_at, pair[1].location))
    sources = [dict(evidence_id=o.evidence_id, path=o.source_path, location=o.location,
                    captured_at=o.captured_at.isoformat(), raw=o.raw_content[:800]) for _,o in candidates[:5]]
    if not candidates:
        return 'NOT_LOCATED_IN_EXTRACTION', sources, 'Review source coverage; never synthesize a resource from the reference.'
    if reconstruction is None:
        return 'INTENT_OR_IDENTITY', sources, 'No authorized, resolved subject reconstruction.'
    from ..temporal.timeline import project, exclusion_reasons
    admissible = [(i,o) for i,o in candidates if not exclusion_reasons(project(o), reconstruction.audit_at)]
    if not admissible:
        return 'POST_CUTOFF_ONLY', sources, 'Later observations cannot support this audit.'
    owned = [o for i,o in admissible if reconstruction.identity.user_id in catalog.index.attribute(i,resolver,reconstruction.audit_at,
             support_admissible=lambda source: not exclusion_reasons(project(source), reconstruction.audit_at)).user_ids]
    if not owned:
        return 'NO_GROUNDED_ATTRIBUTION', sources, 'Exact resource exists but no admissible subject ownership path is established.'
    resources = [r for r in reconstruction.resources if r.key.system_id == expected['system_id'] and r.key.resource_id == expected['resource_id']]
    if not resources:
        return 'ATTRIBUTED_NOT_RECONSTRUCTED', sources, 'Check extraction reliability and scoped temporal projection.'
    findings = [f for f in evaluation.findings if f.system_id == expected['system_id'] and f.resource_id == expected['resource_id']]
    if any(f.required_operation is None for f in findings):
        return 'POLICY_CATEGORY_UNRESOLVED', sources, 'Missing or conflicting category; no default treatment.'
    unresolved = [f.reason_code for f in findings if f.outcome == 'INDETERMINATE']
    if unresolved:
        return 'POLICY_OR_STATE_UNRESOLVED', sources, ', '.join(sorted(set(unresolved)))
    return 'PLANNER_OR_CANONICAL_CONVENTION', sources, 'Compare supported treatment/citation to canonical; do not override policy to match.'


def checkpoint(name, root=Path('.')):
    dataset, cache = root/'dataset', root/'.cache'
    target = cache/'stage9'
    target.mkdir(parents=True, exist_ok=True)
    before = hashes(dataset)
    tick = time.perf_counter()
    pipeline = AuditPipeline(dataset, cache)
    samples = pipeline.predict(read_csv(dataset/'sample_deletion_requests.csv'))
    full = pipeline.predict(read_csv(dataset/'deletion_requests.csv'))
    references = read_csv(dataset/'sample_output.csv')  # Evaluation only, after predictions.
    groups = split(references)
    measured = {group: metrics(samples, [r for r in references if r['case_id'] in ids])[0] for group,ids in groups.items()}
    measured['all_exposed_samples'], differences = metrics(samples, references)
    by_id = {e.case_id:e for e,_,_ in samples}
    for row in differences:
        row['missing_funnel'] = []
        for step in row['missing']:
            stage, sources, reason = funnel(by_id[row['case_id']], step, pipeline.catalog, pipeline.catalog.resolver)
            row['missing_funnel'].append(dict(step=step, earliest_stage=stage, source_examples=sources, reason=reason))
    report = dict(name=name, exposure='All 32 public samples previously exposed; no independent blind subset.',
        groups=groups, metrics=measured, differences=differences, elapsed_seconds=time.perf_counter()-tick,
        statuses=dict(Counter(p.deletion_status for _,p,_ in full)), usage=pipeline.usage.summary(),
        dataset_hashes_unchanged=before == hashes(dataset), dataset_hashes=before,
        unresolved_defaulted=[dict(case_id=p.case_id, reasons=p.review_reasons) for e,p,_ in full if p.deletion_status=='INCOMPLETE' and not any(f.outcome=='UNSATISFIED' for f in e.findings)])
    (target/f'{name}.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (target/f'{name}.pkl').write_bytes(pickle.dumps(dict(samples=samples, full=full)))
    print(json.dumps({k:v for k,v in report.items() if k in {'name','metrics','statuses','elapsed_seconds','dataset_hashes_unchanged'}},indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    args = parser.parse_args()
    if args.name == 'handoff':
        saved = Path('.cache/stage9/source_handoff')
        if saved.exists():
            raise ValueError('Handoff snapshot already exists; do not overwrite it')
        for name in ('code','tests','docs'):
            shutil.copytree(name,saved/name,ignore=shutil.ignore_patterns('__pycache__'))
        for name in ('README.md','log.txt','output.csv','requirements-evidence.txt'):
            shutil.copy2(name,saved/name)
    checkpoint(args.name)


if __name__ == '__main__':
    main()
