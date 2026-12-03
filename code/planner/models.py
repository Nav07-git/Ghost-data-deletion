"""Official output vocabulary; no additional policy outcome/state model."""
from dataclasses import dataclass

OPERATIONS = {
    "FINDING": (
        ("REPORT_REMAINING_RECORD", "PRESENT"), ("REPORT_EXPOSED_PII", "PRESENT"),
        ("REPORT_ACTIVE_DATA_FLOW", "ACTIVE"), ("REPORT_RESTORE_RISK", "ACTIVE")),
    "REMEDIATION": (
        ("DISABLE_DATA_FLOW", "DISABLED"), ("BLOCK_RESTORE", "BLOCKED"),
        ("DELETE_RECORD", "ABSENT"), ("REDACT_RECORD", "REDACTED"), ("ANONYMIZE_RECORD", "ANONYMIZED")),
    "VERIFICATION": (
        ("VERIFY_RECORD_ABSENT", "ABSENT"), ("VERIFY_RECORD_PRESENT", "PRESENT"),
        ("VERIFY_RECORD_REDACTED", "REDACTED"), ("VERIFY_RECORD_ANONYMIZED", "ANONYMIZED"),
        ("VERIFY_DATA_FLOW_DISABLED", "DISABLED"), ("VERIFY_RESTORE_BLOCKED", "BLOCKED")),
}
PHASE_ORDER = ("FINDING", "REMEDIATION", "VERIFICATION")
FIELDS = ("step_no", "phase", "system_id", "resource_id", "operation", "state", "evidence_id")
OUTPUT_COLUMNS = ("case_id", "deletion_status", "steps_json")
VERIFY = {"DELETE": "VERIFY_RECORD_ABSENT", "RETAIN": "VERIFY_RECORD_PRESENT", "REDACT": "VERIFY_RECORD_REDACTED", "ANONYMIZE": "VERIFY_RECORD_ANONYMIZED", "DISABLE_DATA_FLOW": "VERIFY_DATA_FLOW_DISABLED", "BLOCK_RESTORE": "VERIFY_RESTORE_BLOCKED"}
REMEDIATE = {"DELETE": "DELETE_RECORD", "REDACT": "REDACT_RECORD", "ANONYMIZE": "ANONYMIZE_RECORD", "DISABLE_DATA_FLOW": "DISABLE_DATA_FLOW", "BLOCK_RESTORE": "BLOCK_RESTORE"}
FIND = {"DELETE": "REPORT_REMAINING_RECORD", "REDACT": "REPORT_EXPOSED_PII", "ANONYMIZE": "REPORT_EXPOSED_PII", "DISABLE_DATA_FLOW": "REPORT_ACTIVE_DATA_FLOW", "BLOCK_RESTORE": "REPORT_RESTORE_RISK"}


def step_key(step):
    phase = step["phase"]
    return (PHASE_ORDER.index(phase), [op for op, _ in OPERATIONS[phase]].index(step["operation"]), step["system_id"], step["resource_id"])


@dataclass(frozen=True)
class CasePlan:
    case_id: str
    deletion_status: str
    steps: tuple[dict, ...]
    review_reasons: tuple[str, ...] = ()
