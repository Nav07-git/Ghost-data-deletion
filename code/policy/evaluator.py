"""Minimal evidence-backed policy obligations over Stage 5 timelines."""
from __future__ import annotations

import re

from ..evidence.common import EMAIL, USER, PHONE, parse_time
from ..identity import RESOLVED, normalize_identifier
from ..intent import DELETE
from ..temporal.timeline import exclusion_reasons, resource_fields
from .loader import load_rules, validate_rules
from .models import PolicyEvaluation, PolicyFinding

SPEC = "problem_statement.md#rules; AGENTS.md#6.5"
DIRECT = {"name", "full_name", "display_name", "requester_name", "email", "customer_email", "owner_email", "requester_email", "recipient_email", "phone", "customer_phone", "owner_phone", "requester_phone", "email_hash", "customer_email_hash", "subject_email_hash"}
STABLE = {"user_id", "customer_reference", "subject_reference", "owner_user_id", "subject_ref", "customer_ref"}
REMOVED = {"", "[redacted]"}


def populated(value):
    return value is not None and (not isinstance(value, str) or value.strip().casefold() not in REMOVED)


def payload(event):
    """Stored record content, excluding lookup selectors/relationship envelopes."""
    observation = event.attributed.observation
    if not event.fact.reliable or event.attributed.status not in {"ATTRIBUTED", "SHARED"}:
        return None
    if event.fact.evidence_type != "DIRECT_SNAPSHOT":
        return None
    fields = observation.fields
    for name in ("record", "document", "profile"):
        child = fields.get(name)
        if isinstance(child, dict) and child.get("resource_id", observation.resource_id) == observation.resource_id:
            return child
    # Native lookup/ledger envelopes describe a result, not the stored row.
    material = {key for key in fields if key in DIRECT or key in {"message_text", "message_excerpt", "metrics", "account_status", "audience_cohort", "event_code", "retention_until", "retention_reason", "order_reference"}}
    if material or observation.source_format == "sql":
        return fields
    return None


def flatten(value, prefix=""):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from flatten(child, prefix + "." + key if prefix else key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from flatten(child, f"{prefix}[{index}]")
    else:
        yield prefix, value


def exposed_paths(content, identity, *, anonymize=False, subject_only=False):
    aliases = {(alias.alias_type, alias.normalized_value) for alias in identity.aliases}
    names = {alias.normalized_value for alias in identity.aliases if alias.alias_type == "name"}
    result = set()
    bound_subject = any(content.get(key) == identity.user_id for key in STABLE)
    for path, value in flatten(content):
        if not populated(value) or not isinstance(value, str):
            continue
        key = path.rsplit(".", 1)[-1].split("[", 1)[0]
        direct = key in DIRECT or (anonymize and key in STABLE)
        matched = any((kind, normalize_identifier(kind, match.group())) in aliases for kind, pattern in (("email", EMAIL), ("phone", PHONE)) for match in pattern.finditer(value))
        matched |= any(match.group() == identity.user_id for match in USER.finditer(value)) and anonymize
        matched |= ("email_hash", normalize_identifier("email_hash", value)) in aliases
        normalized = normalize_identifier("name", value)
        matched |= any(re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", normalized) for name in names if name)
        if subject_only:
            if matched or (bound_subject and key in {"name", "full_name", "display_name", "email", "phone", "requester_name", "requester_email", "requester_phone", "customer_email", "customer_phone", "recipient_email"}):
                result.add(path)
        elif direct or EMAIL.search(value) or PHONE.search(value) or matched or (anonymize and USER.search(value)):
            result.add(path)
    return tuple(sorted(result))


class _ResourceEvidence:
    """One per-resource field pass reused by its condition and treatment checks."""
    def __init__(self, resource):
        self.resource = resource
        self.events = tuple(event for event in resource.events if event.fact.reliable and event.attributed.status in {"ATTRIBUTED", "SHARED"}
                            and event.fact.evidence_type not in {"OPERATION_CLAIM", "TRACE_CONTEXT", "INFERRED_RELATIONSHIP"})
        self.payloads = tuple((event, content) for event in self.events if (content := payload(event)) is not None)
        self.fields = {}
        for event in self.events:
            for _, row in resource_fields(event.attributed.observation):
                for name, value in row.items():
                    if isinstance(value, (dict, list)):
                        continue
                    previous = self.fields.get(name, [])
                    if not previous or event.fact.order_at > previous[0][0].fact.order_at:
                        self.fields[name] = [(event, value)]
                    elif event.fact.order_at == previous[0][0].fact.order_at:
                        previous.append((event, value))

    def values(self, names):
        return [(event, value) for name in names for event, value in self.fields.get(name, [])]

    def support(self, dimension):
        ids = set(self.resource.dimensions[dimension].support_observation_ids)
        return tuple(event for event in self.resource.events if event.observation_id in ids)

    def latest_payloads(self):
        if not self.payloads:
            return ()
        latest = max(event.fact.order_at for event, _ in self.payloads)
        return tuple((event, content) for event, content in self.payloads if event.fact.order_at == latest)


class PolicyEngine:
    def __init__(self, rules, *, policy_source="dataset/deletion_rules.csv"):
        self.rules = validate_rules(tuple(rules))
        self.by_category = {rule.data_category: rule for rule in self.rules}
        self.policy_source = str(policy_source)

    @classmethod
    def from_csv(cls, path):
        return cls(load_rules(path), policy_source=path)

    def evaluate_request(self, request, reconstructor, *, classifier=None):
        return self.evaluate(request["case_id"], reconstructor.reconstruct_request(request, classifier=classifier))

    def evaluate(self, case_id, staged):
        if staged.intent.intent != DELETE:
            return PolicyEvaluation(case_id, staged.intent, None, ())
        result = staged.reconstruction
        if result is None or result.identity.status != RESOLVED:
            finding = PolicyFinding(case_id, None, None, (), SPEC, None, "INDETERMINATE", "IDENTITY_UNRESOLVED", "Deletion authorized but stable identity is unresolved.")
            return PolicyEvaluation(case_id, staged.intent, result, (finding,))
        findings = []
        for resource in result.resources:
            if resource.subject_user_id != result.identity.user_id:
                raise ValueError("Temporal resource subject differs from request identity")
            if any(exclusion_reasons(event.fact, result.audit_at) for event in resource.events):
                raise ValueError("Post-cutoff event in reconstructed resource")
            findings.extend(self._resource(case_id, result, resource))
        if not result.resources:
            findings.append(PolicyFinding(case_id, result.identity.user_id, None, (), SPEC, None, "INDETERMINATE", "NO_SCOPED_RESOURCE_EVIDENCE", "No admissible owned resource state; missing evidence is not deletion proof.", uncertainties=result.uncertainties))
        findings.sort(key=lambda finding: (finding.system_id or "", finding.resource_id or "", finding.resource.key.replica if finding.resource else "", finding.resource.key.environment if finding.resource else "", finding.required_operation or "", finding.rule_ids, finding.reason_code))
        return PolicyEvaluation(case_id, staged.intent, result, tuple(findings))

    def _resource(self, case_id, result, resource):
        context = _ResourceEvidence(resource)
        rule = self.by_category.get(resource.category)
        rules = (rule,) if rule else ()

        def finding(operation, outcome, code, explanation, events=(), exposed=(), source=None):
            ordered = {event.observation_id: event for event in events}
            return PolicyFinding(case_id, result.identity.user_id, resource, rules, source or self.policy_source, operation,
                outcome, code, explanation, tuple(sorted(ordered.values(), key=lambda event: (event.fact.order_at, event.fact.source_order))),
                tuple(exposed), resource.uncertainties + tuple(conflict.explanation for conflict in resource.conflicts))

        def dimension(operation, name, good, bad):
            state = resource.dimensions[name].state
            outcome = "SATISFIED" if state in good else "UNSATISFIED" if state in bad else "INDETERMINATE"
            code = f"{name.upper()}_{state}"
            proof = context.support(name)
            if outcome != "INDETERMINATE" and not proof:
                outcome, code = "INDETERMINATE", "STATE_PROOF_MISSING"
            if outcome == "INDETERMINATE" and resource.attribution_status == "AMBIGUOUS":
                code = "ATTRIBUTION_UNRESOLVED"
            return finding(operation, outcome, code, f"Required {operation}; supported {name} dimension is {state}.", proof, source=SPEC if not rule else None)

        if resource.category == "DATA_FLOW":
            return [dimension("DISABLE_DATA_FLOW", "flow", {"DISABLED"}, {"ACTIVE"})]
        if rule is None:
            return [finding(None, "INDETERMINATE", "UNMATCHED_OR_CONFLICTING_CATEGORY", "No unique applicable category rule; no default DELETE policy.", source=SPEC)]
        action = rule.required_action
        condition, condition_events, condition_code = self._condition(rule, context, result)
        if condition is not True:
            base = finding(action, "INDETERMINATE", condition_code, "Rule condition is unsupported or does not apply; no alternative treatment is defined.", condition_events)
        elif action == "DELETE":
            base = dimension(action, "record", {"ABSENT"}, {"PRESENT"})
        elif action == "RETAIN":
            base = dimension(action, "record", {"PRESENT"}, {"ABSENT"})
        else:
            base = self._transformation(action, context, result, finding)
        # Retain the condition proof as well as the selected actual state proof.
        if condition_events:
            from dataclasses import replace
            union = {event.observation_id: event for event in base.evidence + tuple(condition_events)}
            base = replace(base, evidence=tuple(sorted(union.values(), key=lambda event: (event.fact.order_at, event.fact.source_order))))
        output = [base]
        if resource.category == "BACKUP_ARCHIVE" and resource.record_state.state != "ABSENT":
            # Separate archive existence from the independently required control.
            restore = dimension("BLOCK_RESTORE", "restore", {"BLOCKED"}, {"ENABLED"})
            from dataclasses import replace
            output.append(replace(restore, rule_source=self.policy_source + "; " + SPEC))
        return output

    def _condition(self, rule, context, result):
        if rule.condition.strip().casefold() == "always":
            return True, (), "UNCONDITIONAL_RULE"
        category = rule.data_category
        if category == "ACCOUNT_TOMBSTONE":
            statuses = context.values(("account_status",))
            if any(value != "DELETED" for _, value in statuses):
                return None, tuple(event for event, _ in statuses), "DELETED_ACCOUNT_CONDITION_CONFLICT"
            return True, tuple(event for event, _ in statuses), "DELETED_ACCOUNT_REFERENCE"
        if category in {"USER_PROFILE", "SECONDARY_IDENTIFIER", "SEARCH_INDEX_ENTRY", "CACHE_ENTRY", "USER_EXPORT", "MARKETING_PROFILE", "ANALYTICS_PROFILE", "PRODUCT_TELEMETRY", "EMAIL_DELIVERY_LOG"}:
            # Identifier-treatment conditions are evaluated against actual fields,
            # including already-treated records, rather than matched only on PII.
            return True, (), "CATEGORY_MATCH"
        if category == "SUPPORT_ATTACHMENT":
            owners = context.values(("sole_owner_user_id", "owner_user_id", "uploaded_by"))
            exclusive = context.values(("subject_owned_only", "exclusive_owner"))
            from ..temporal.timeline import boolean
            if any(boolean(value) is False for _, value in exclusive) or context.resource.attribution_status == "SHARED":
                return False, tuple(event for event, _ in owners + exclusive), "ATTACHMENT_NOT_EXCLUSIVELY_OWNED"
            if any(boolean(value) is True for _, value in exclusive):
                return True, tuple(event for event, _ in exclusive), "EXCLUSIVE_OWNERSHIP"
            # Uploadership alone proves identity, not exclusive content ownership.
            uploaded = context.values(("uploaded_by",))
            if uploaded:
                return None, tuple(event for event, _ in owners), "EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED"
            if context.resource.attribution_status == "ATTRIBUTED":
                events = tuple(event for event, _ in exclusive or owners) or tuple(context.events)
                return True, events, "EXCLUSIVE_OWNERSHIP"
            return None, tuple(event for event, _ in owners), "EXCLUSIVE_OWNERSHIP_NOT_ESTABLISHED"
        if category == "SUPPORT_MESSAGE":
            proof = []
            for event, content in context.payloads:
                participants = content.get("participants") or content.get("subject_user_ids") or []
                shared = isinstance(participants, list) and len({str(participant) for participant in participants}) > 1
                if shared or event.attributed.status == "SHARED" or any(populated(content.get(key)) for key in ("order_id", "order_reference", "agent_id", "agent_name")) or content.get("shared_context") is True:
                    proof.append(event)
                text = str(content.get("message_text") or content.get("message_excerpt") or "")
                if re.search(r"\bORD-\d+\b|\bThe affected order includes:", text):
                    proof.append(event)
                # A concrete customer/support interaction or order context is
                # evidence; a bare account/contact keyword or owner selector is not.
                if re.search(r"\border\s+(?:update|query|detail)\b|\bdelivery\s+query\b|\bcustomer\s+contacted\s+support\b", text, re.IGNORECASE):
                    proof.append(event)
            for event in context.events:
                efields = event.attributed.observation.fields
                if any(populated(efields.get(k)) for k in ("matched_value", "order_id", "order_reference", "agent_id")):
                    proof.append(event)
                elif efields.get("event") in {"message_pii_scan", "support_ticket_read_completed", "support_ticket_read_started"}:
                    proof.append(event)
                elif efields.get("result") == "IDENTIFIABLE":
                    proof.append(event)
            seen = set()
            ordered = []
            for e in proof:
                k = getattr(e, "observation_id", id(e))
                if k not in seen:
                    seen.add(k)
                    ordered.append(e)
            return (True if ordered else None), tuple(ordered), "SHARED_CONTEXT_NOT_ESTABLISHED"

        if category in {"SECURITY_AUDIT_LOG", "LEGAL_HOLD_RECORD"}:
            names = ("retention_until", "retained_until")
            values = context.values(names)
            dates = [(event, parse_time(value)) for event, value in values]
            if not dates or any(value is None for _, value in dates):
                return None, tuple(event for event, _ in values), "RETENTION_PERIOD_NOT_ESTABLISHED"
            active = {result.audit_at <= value for _, value in dates}
            if len(active) != 1:
                return None, tuple(event for event, _ in dates), "RETENTION_CONFLICT"
            if category == "LEGAL_HOLD_RECORD":
                # A supplied legal-hold record with an explicit reason and future
                # retained-until is evidence of an active hold, not a generic exemption.
                reasons = context.values(("retention_reason",))
                flags = context.values(("legal_hold_active", "hold_active"))
                from ..temporal.timeline import boolean
                if flags and any(boolean(value) is not True for _, value in flags):
                    return None, tuple(event for event, _ in dates + flags), "LEGAL_HOLD_INACTIVE_OR_CONFLICTING"
                if not any(populated(value) for _, value in reasons):
                    return None, tuple(event for event, _ in dates), "LEGAL_HOLD_NOT_ESTABLISHED"
                return next(iter(active)), tuple(event for event, _ in dates + reasons), "LEGAL_HOLD_INACTIVE_OR_EXPIRED"
            return next(iter(active)), tuple(event for event, _ in dates), "RETENTION_EXPIRED_NO_ALTERNATIVE"
        if category == "BACKUP_ARCHIVE":
            state = context.resource.restore_state.state
            return (True if state in {"ENABLED", "BLOCKED"} else None), context.support("restore"), "RESTORE_CONTROL_CAPABILITY_UNKNOWN"
        return None, (), "CONDITION_NOT_IMPLEMENTED"

    def _transformation(self, action, context, result, finding):
        resource = context.resource
        state = resource.record_state.state
        if state != "PRESENT":
            return finding(action, "UNSATISFIED" if state == "ABSENT" else "INDETERMINATE", "REQUIRED_RECORD_ABSENT" if state == "ABSENT" else "RECORD_STATE_UNRESOLVED", "The required field treatment does not authorize deleting the required record.", context.support("record"))
        scans = []
        for event in context.support("record"):
            fields = event.attributed.observation.fields
            if fields.get("detector") == "direct_identifier" and populated(fields.get("matched_value")):
                scans.append(event)
            if fields.get("result") == "IDENTIFIABLE":
                scans.append(event)
            if populated(fields.get("requester_email")) or populated(fields.get("requester_phone")):
                scans.append(event)
            if action == "ANONYMIZE" and fields.get("event") in {"contact_lookup_completed", "profile_lookup_completed"}:
                selectors = [fields.get(name) for name in ("lookup_key", "correlation_key", "lookup_value")]
                aliases = {(alias.alias_type, alias.normalized_value) for alias in result.identity.aliases if alias.alias_type in {"email", "email_hash", "phone"}}
                if any(isinstance(value, str) and any((kind, normalize_identifier(kind, value)) in aliases for kind in ("email", "email_hash", "phone")) for value in selectors):
                    scans.append(event)
        if scans:
            return finding(action, "UNSATISFIED", "IDENTIFIER_SCAN_OR_LOOKUP_HIT", "An actual direct-identifier scan or successful exact contact lookup establishes residual identifiability.", scans)
        candidates = context.latest_payloads()
        if not candidates:
            return finding(action, "INDETERMINATE", "FIELD_EVIDENCE_MISSING", "A status label or lookup alone cannot verify field-level treatment.", context.support("record"))
        latest = candidates[0][0].fact.order_at
        treatment = resource.treatment_state
        if treatment.observed_at and treatment.observed_at > latest:
            return finding(action, "INDETERMINATE", "TREATMENT_LABEL_WITHOUT_CURRENT_FIELDS", "A newer treatment label supersedes confidence in older fields, but does not prove removal.", context.support("treatment"))
        subject_only = resource.category in {"SUPPORT_MESSAGE", "EMAIL_DELIVERY_LOG"}
        readings = [(event, content, exposed_paths(content, result.identity, anonymize=action == "ANONYMIZE", subject_only=subject_only)) for event, content in candidates]
        exposures = {paths for _, _, paths in readings}
        if len(exposures) > 1 or treatment.state == "CONFLICTED":
            return finding(action, "INDETERMINATE", "FIELD_EVIDENCE_CONFLICT", "Equally current field observations disagree; no precedence is invented.", [event for event, _, _ in readings])
        paths = next(iter(exposures))
        if paths:
            return finding(action, "UNSATISFIED", "DIRECT_IDENTIFIERS_REMAIN", "Required identifiers remain in the actual record payload.", [event for event, _, _ in readings], paths)
        invalid_types = []
        def inspect_types(value, prefix=""):
            if isinstance(value, dict):
                for key, child in value.items():
                    path = prefix + "." + key if prefix else key
                    if key in DIRECT | (STABLE if action == "ANONYMIZE" else set()) and child is not None and not isinstance(child, str):
                        invalid_types.append(path)
                    inspect_types(child, path)
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    inspect_types(child, f"{prefix}[{index}]")
        for _, content, _ in readings:
            inspect_types(content)
        if invalid_types:
            return finding(action, "INDETERMINATE", "IDENTIFIER_FIELD_TYPE_UNSUPPORTED", "Unexpected identifier field types cannot certify removal.", [event for event, _, _ in readings])
        if resource.category == "ACCOUNT_TOMBSTONE":
            required = {"name", "email", "phone", "email_hash"}
            covered = all(required <= content.keys() and any(content.get(key) == result.identity.user_id for key in STABLE) for _, content, _ in readings)
        elif action == "ANONYMIZE":
            required = {"email", "phone", "email_hash"}
            covered = all(required <= content.keys() and any(key in content for key in STABLE) for _, content, _ in readings)
        elif resource.category == "SUPPORT_MESSAGE":
            covered = all(any(key in content for key in ("message_text", "message_excerpt")) for _, content, _ in readings)
        else:
            covered = all(any(key in content for key in ("email", "recipient_email")) for _, content, _ in readings)
        return finding(action, "SATISFIED" if covered else "INDETERMINATE", "REQUIRED_FIELDS_REMOVED" if covered else "FIELD_COVERAGE_INSUFFICIENT",
            "Supplied field coverage establishes removal of the modeled identifiers." if covered else "Missing fields are not silently treated as null or proof of removal.", [event for event, _, _ in readings])
