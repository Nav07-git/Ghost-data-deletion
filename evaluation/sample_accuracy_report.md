# Canonical sample evaluation

Independent predictions were completed before loading the public reference. No reference IDs enter attribution or planning.

Exact step precision/recall compare multisets of (phase, system, resource, operation, state, evidence), excluding numbering. Exact rows also require status and the full numbered array. Sequence accuracy requires the complete ordered step sequence, not just sortedness. Field accuracy aligns ordinal positions and divides by the sum of max(expected, actual) lengths. Evidence accuracy on semantic matches excludes unmatched steps; it must be read alongside recall. No hidden-label evaluation accuracy is claimed.

```json
{
  "rows": 32,
  "correct_statuses": 29,
  "status_accuracy": 0.90625,
  "exact_rows": 4,
  "exact_row_accuracy": 0.125,
  "exact_step_arrays": 4,
  "expected_steps": 193,
  "predicted_steps": 139,
  "exact_matching_steps": 131,
  "micro_step_precision": 0.9424460431654677,
  "micro_step_recall": 0.6787564766839378,
  "field_accuracy": {
    "step_no": 0.711340206185567,
    "phase": 0.6288659793814433,
    "system_id": 0.4175257731958763,
    "resource_id": 0.4175257731958763,
    "operation": 0.44329896907216493,
    "state": 0.4690721649484536,
    "evidence_id": 0.6804123711340206
  },
  "matched_semantic_steps": 131,
  "correct_evidence_ids_on_semantic_matches": 131,
  "evidence_id_accuracy_on_semantic_matches": 1.0,
  "sequence_accuracy": 0.125,
  "operation_sequence_accuracy": 0.125,
  "expected_status_counts": {
    "COMPLETE": 10,
    "INCOMPLETE": 22
  },
  "actual_status_counts": {
    "COMPLETE": 7,
    "INCOMPLETE": 25
  },
  "mismatch_categories": {
    "positional_wrong_system_id": 113,
    "positional_wrong_resource_id": 113,
    "positional_wrong_operation": 108,
    "positional_wrong_state": 103,
    "positional_wrong_phase": 72,
    "positional_wrong_evidence_id": 62,
    "missing_exact_steps": 62,
    "positional_wrong_step_no": 56,
    "extra_exact_steps": 8,
    "wrong_status": 3
  }
}
```

## case_01

```json
{
  "case_id": "case_01",
  "expected_status": "COMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.0,
  "recall": 0.0,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_001",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_54"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "step_no": {
          "expected": 1,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_001",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_54",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "NO_SCOPED_RESOURCE_EVIDENCE"
  ]
}
```

## case_02

```json
{
  "case_id": "case_02",
  "expected_status": "COMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.0,
  "recall": 0.0,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_002",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_54"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "step_no": {
          "expected": 1,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_002",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_54",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "NO_SCOPED_RESOURCE_EVIDENCE"
  ]
}
```

## case_03

```json
{
  "case_id": "case_03",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.6666666666666666,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9406",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_94"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_9406",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_94",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_04

```json
{
  "case_id": "case_04",
  "expected_status": "COMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.0,
  "recall": 0.0,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_004",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_54"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_901",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_56"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "step_no": {
          "expected": 1,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_004",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_54",
          "actual": null
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "step_no": {
          "expected": 2,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_901",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_56",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "NO_SCOPED_RESOURCE_EVIDENCE"
  ]
}
```

## case_05

```json
{
  "case_id": "case_05",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": true,
  "precision": 1.0,
  "recall": 1.0,
  "missing_steps": [],
  "extra_steps": [],
  "positional_differences": [],
  "wrong_order": false,
  "review_reasons": []
}
```

## case_06

```json
{
  "case_id": "case_06",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.75,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_006",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 3,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "account_006",
          "actual": "search_001"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "step_no": {
          "expected": 4,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_001",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_07

```json
{
  "case_id": "case_07",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.0,
  "recall": 0.0,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_001",
      "operation": "REPORT_REMAINING_RECORD",
      "state": "PRESENT",
      "evidence_id": "evidence_58"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_001",
      "operation": "DELETE_RECORD",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_007",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_001",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "step_no": {
          "expected": 1,
          "actual": null
        },
        "phase": {
          "expected": "FINDING",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_001",
          "actual": null
        },
        "operation": {
          "expected": "REPORT_REMAINING_RECORD",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_58",
          "actual": null
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "step_no": {
          "expected": 2,
          "actual": null
        },
        "phase": {
          "expected": "REMEDIATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_001",
          "actual": null
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_007",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "step_no": {
          "expected": 4,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_001",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "SHARED_CONTEXT_NOT_ESTABLISHED",
    "UNMATCHED_OR_CONFLICTING_CATEGORY",
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_08

```json
{
  "case_id": "case_08",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.75,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_008",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 3,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "export_service"
        },
        "resource_id": {
          "expected": "account_008",
          "actual": "export_001"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "step_no": {
          "expected": 4,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "export_service",
          "actual": null
        },
        "resource_id": {
          "expected": "export_001",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_09

```json
{
  "case_id": "case_09",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.75,
  "recall": 0.6,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_3960",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_4902",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "backup_service",
      "resource_id": "backup_4978",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "positional_differences": [
    {
      "position": 3,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "account_3960",
          "actual": "backup_4978"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "audit_record_4902",
          "actual": "backup_4978"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RESTORE_BLOCKED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "BLOCKED"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "step_no": {
          "expected": 5,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "backup_service",
          "actual": null
        },
        "resource_id": {
          "expected": "backup_4978",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RESTORE_BLOCKED",
          "actual": null
        },
        "state": {
          "expected": "BLOCKED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_10

```json
{
  "case_id": "case_10",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.0,
  "recall": 0.0,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_002",
      "operation": "REPORT_REMAINING_RECORD",
      "state": "PRESENT",
      "evidence_id": "evidence_61"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_002",
      "operation": "DELETE_RECORD",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_010",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_002",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "step_no": {
          "expected": 1,
          "actual": null
        },
        "phase": {
          "expected": "FINDING",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_002",
          "actual": null
        },
        "operation": {
          "expected": "REPORT_REMAINING_RECORD",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_61",
          "actual": null
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "step_no": {
          "expected": 2,
          "actual": null
        },
        "phase": {
          "expected": "REMEDIATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_002",
          "actual": null
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_010",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "step_no": {
          "expected": 4,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_002",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "SHARED_CONTEXT_NOT_ESTABLISHED"
  ]
}
```

## case_11

```json
{
  "case_id": "case_11",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.5714285714285714,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "analytics_platform",
      "resource_id": "analytics_2034",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_03"
    },
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_864",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_03"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_864",
      "operation": "REDACT_RECORD",
      "state": "REDACTED",
      "evidence_id": ""
    },
    {
      "phase": "REMEDIATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_2034",
      "operation": "ANONYMIZE_RECORD",
      "state": "ANONYMIZED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_864",
      "operation": "VERIFY_RECORD_REDACTED",
      "state": "REDACTED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_2034",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 2,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_2034",
          "actual": "data_flow_9522"
        },
        "operation": {
          "expected": "REPORT_EXPOSED_PII",
          "actual": "REPORT_ACTIVE_DATA_FLOW"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ACTIVE"
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "support_864",
          "actual": "data_flow_9522"
        },
        "operation": {
          "expected": "REPORT_EXPOSED_PII",
          "actual": "DISABLE_DATA_FLOW"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "DISABLED"
        },
        "evidence_id": {
          "expected": "evidence_03",
          "actual": ""
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "integration_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "data_flow_9522",
          "actual": "search_052"
        },
        "operation": {
          "expected": "REPORT_ACTIVE_DATA_FLOW",
          "actual": "DELETE_RECORD"
        },
        "state": {
          "expected": "ACTIVE",
          "actual": "ABSENT"
        },
        "evidence_id": {
          "expected": "evidence_03",
          "actual": ""
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "integration_service",
          "actual": "account_service"
        },
        "resource_id": {
          "expected": "data_flow_9522",
          "actual": "account_4248"
        },
        "operation": {
          "expected": "DISABLE_DATA_FLOW",
          "actual": "VERIFY_RECORD_ABSENT"
        },
        "state": {
          "expected": "DISABLED",
          "actual": "ABSENT"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "VERIFY_RECORD_ABSENT"
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "support_864",
          "actual": "audit_record_9394"
        },
        "operation": {
          "expected": "REDACT_RECORD",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "REDACTED",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_2034",
          "actual": "data_flow_9522"
        },
        "operation": {
          "expected": "ANONYMIZE_RECORD",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 9,
      "differences": {
        "step_no": {
          "expected": 9,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_4248",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 10,
      "differences": {
        "step_no": {
          "expected": 10,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_052",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 11,
      "differences": {
        "step_no": {
          "expected": 11,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_9394",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 12,
      "differences": {
        "step_no": {
          "expected": 12,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_864",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 13,
      "differences": {
        "step_no": {
          "expected": 13,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_2034",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 14,
      "differences": {
        "step_no": {
          "expected": 14,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "integration_service",
          "actual": null
        },
        "resource_id": {
          "expected": "data_flow_9522",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": null
        },
        "state": {
          "expected": "DISABLED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "FIELD_EVIDENCE_MISSING",
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "SHARED_CONTEXT_NOT_ESTABLISHED"
  ]
}
```

## case_12

```json
{
  "case_id": "case_12",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.4,
  "recall": 0.4,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "REPORT_REMAINING_RECORD",
      "state": "PRESENT",
      "evidence_id": "evidence_01"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "DELETE_RECORD",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [
    {
      "phase": "FINDING",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_01"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "ANONYMIZE_RECORD",
      "state": "ANONYMIZED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_9914",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": ""
    }
  ],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "operation": {
          "expected": "REPORT_REMAINING_RECORD",
          "actual": "REPORT_EXPOSED_PII"
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "ANONYMIZE_RECORD"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "ANONYMIZED"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "analytics_9914",
          "actual": "audit_record_2945"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "analytics_platform"
        },
        "resource_id": {
          "expected": "audit_record_2945",
          "actual": "analytics_9914"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_ANONYMIZED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ANONYMIZED"
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_13

```json
{
  "case_id": "case_13",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.625,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_4218",
      "operation": "REPORT_REMAINING_RECORD",
      "state": "PRESENT",
      "evidence_id": "evidence_03"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_4218",
      "operation": "DELETE_RECORD",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_4218",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 2,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "support_4218",
          "actual": "search_1308"
        },
        "operation": {
          "expected": "REPORT_REMAINING_RECORD",
          "actual": "DELETE_RECORD"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ABSENT"
        },
        "evidence_id": {
          "expected": "evidence_03",
          "actual": ""
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "search_service",
          "actual": "account_service"
        },
        "resource_id": {
          "expected": "search_1308",
          "actual": "account_9335"
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "VERIFY_RECORD_ABSENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "support_4218",
          "actual": "search_1308"
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "VERIFY_RECORD_ABSENT"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_9335",
          "actual": "audit_record_4816"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": 6,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_1308",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_4218",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_4816",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "UNMATCHED_OR_CONFLICTING_CATEGORY"
  ]
}
```

## case_14

```json
{
  "case_id": "case_14",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": true,
  "precision": 1.0,
  "recall": 1.0,
  "missing_steps": [],
  "extra_steps": [],
  "positional_differences": [],
  "wrong_order": false,
  "review_reasons": [
    "RECORD_UNKNOWN",
    "RETENTION_PERIOD_NOT_ESTABLISHED"
  ]
}
```

## case_15

```json
{
  "case_id": "case_15",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": true,
  "precision": 1.0,
  "recall": 1.0,
  "missing_steps": [],
  "extra_steps": [],
  "positional_differences": [],
  "wrong_order": false,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED"
  ]
}
```

## case_16

```json
{
  "case_id": "case_16",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": true,
  "precision": 1.0,
  "recall": 1.0,
  "missing_steps": [],
  "extra_steps": [],
  "positional_differences": [],
  "wrong_order": false,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED"
  ]
}
```

## case_17

```json
{
  "case_id": "case_17",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 0.8333333333333334,
  "recall": 1.0,
  "missing_steps": [],
  "extra_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_6523",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "positional_differences": [
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "account_service"
        },
        "resource_id": {
          "expected": "audit_record_1797",
          "actual": "account_6523"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_ABSENT"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ABSENT"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "backup_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "backup_3245",
          "actual": "audit_record_1797"
        },
        "operation": {
          "expected": "VERIFY_RESTORE_BLOCKED",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "BLOCKED",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": null,
          "actual": 6
        },
        "phase": {
          "expected": null,
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": null,
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": null,
          "actual": "backup_3245"
        },
        "operation": {
          "expected": null,
          "actual": "VERIFY_RESTORE_BLOCKED"
        },
        "state": {
          "expected": null,
          "actual": "BLOCKED"
        },
        "evidence_id": {
          "expected": null,
          "actual": ""
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RECORD_STATE_UNRESOLVED",
    "RECORD_UNKNOWN",
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_18

```json
{
  "case_id": "case_18",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.42857142857142855,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "analytics_platform",
      "resource_id": "analytics_037",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_94"
    },
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_5569",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_94"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_5569",
      "operation": "REDACT_RECORD",
      "state": "REDACTED",
      "evidence_id": ""
    },
    {
      "phase": "REMEDIATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_037",
      "operation": "ANONYMIZE_RECORD",
      "state": "ANONYMIZED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_5521",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_6645",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_5569",
      "operation": "VERIFY_RECORD_REDACTED",
      "state": "REDACTED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_037",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 2,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_037",
          "actual": "data_flow_4890"
        },
        "operation": {
          "expected": "REPORT_EXPOSED_PII",
          "actual": "REPORT_ACTIVE_DATA_FLOW"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ACTIVE"
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "support_5569",
          "actual": "data_flow_4890"
        },
        "operation": {
          "expected": "REPORT_EXPOSED_PII",
          "actual": "DISABLE_DATA_FLOW"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "DISABLED"
        },
        "evidence_id": {
          "expected": "evidence_94",
          "actual": ""
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "integration_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "data_flow_4890",
          "actual": "search_4013"
        },
        "operation": {
          "expected": "REPORT_ACTIVE_DATA_FLOW",
          "actual": "DELETE_RECORD"
        },
        "state": {
          "expected": "ACTIVE",
          "actual": "ABSENT"
        },
        "evidence_id": {
          "expected": "evidence_94",
          "actual": ""
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "integration_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "data_flow_4890",
          "actual": "search_4013"
        },
        "operation": {
          "expected": "DISABLE_DATA_FLOW",
          "actual": "VERIFY_RECORD_ABSENT"
        },
        "state": {
          "expected": "DISABLED",
          "actual": "ABSENT"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "search_service",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "search_4013",
          "actual": "data_flow_4890"
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "REMEDIATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_5569",
          "actual": null
        },
        "operation": {
          "expected": "REDACT_RECORD",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "REMEDIATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_037",
          "actual": null
        },
        "operation": {
          "expected": "ANONYMIZE_RECORD",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 9,
      "differences": {
        "step_no": {
          "expected": 9,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "account_service",
          "actual": null
        },
        "resource_id": {
          "expected": "account_5521",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 10,
      "differences": {
        "step_no": {
          "expected": 10,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_4013",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 11,
      "differences": {
        "step_no": {
          "expected": 11,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_6645",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 12,
      "differences": {
        "step_no": {
          "expected": 12,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_5569",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 13,
      "differences": {
        "step_no": {
          "expected": 13,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_037",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 14,
      "differences": {
        "step_no": {
          "expected": 14,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "integration_service",
          "actual": null
        },
        "resource_id": {
          "expected": "data_flow_4890",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": null
        },
        "state": {
          "expected": "DISABLED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RECORD_STATE_UNRESOLVED",
    "SHARED_CONTEXT_NOT_ESTABLISHED"
  ]
}
```

## case_19

```json
{
  "case_id": "case_19",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.625,
  "missing_steps": [
    {
      "phase": "FINDING",
      "system_id": "support_platform",
      "resource_id": "support_9553",
      "operation": "REPORT_EXPOSED_PII",
      "state": "PRESENT",
      "evidence_id": "evidence_01"
    },
    {
      "phase": "REMEDIATION",
      "system_id": "support_platform",
      "resource_id": "support_9553",
      "operation": "REDACT_RECORD",
      "state": "REDACTED",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "support_platform",
      "resource_id": "support_9553",
      "operation": "VERIFY_RECORD_REDACTED",
      "state": "REDACTED",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 2,
      "differences": {
        "phase": {
          "expected": "FINDING",
          "actual": "REMEDIATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "support_9553",
          "actual": "search_6083"
        },
        "operation": {
          "expected": "REPORT_EXPOSED_PII",
          "actual": "DELETE_RECORD"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ABSENT"
        },
        "evidence_id": {
          "expected": "evidence_01",
          "actual": ""
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "search_service",
          "actual": "account_service"
        },
        "resource_id": {
          "expected": "search_6083",
          "actual": "account_9102"
        },
        "operation": {
          "expected": "DELETE_RECORD",
          "actual": "VERIFY_RECORD_ABSENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "phase": {
          "expected": "REMEDIATION",
          "actual": "VERIFICATION"
        },
        "system_id": {
          "expected": "support_platform",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "support_9553",
          "actual": "search_6083"
        },
        "operation": {
          "expected": "REDACT_RECORD",
          "actual": "VERIFY_RECORD_ABSENT"
        },
        "state": {
          "expected": "REDACTED",
          "actual": "ABSENT"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_9102",
          "actual": "audit_record_6793"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": 6,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_6083",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_6793",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "support_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "support_9553",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED",
    "SHARED_CONTEXT_NOT_ESTABLISHED"
  ]
}
```

## case_20

```json
{
  "case_id": "case_20",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.75,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_5037",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_5569",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "account_5037",
          "actual": "search_4262"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "system_id": {
          "expected": "search_service",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "search_4262",
          "actual": "data_flow_1770"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_5569",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "integration_service",
          "actual": null
        },
        "resource_id": {
          "expected": "data_flow_1770",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": null
        },
        "state": {
          "expected": "DISABLED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_21

```json
{
  "case_id": "case_21",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.3333333333333333,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_6440",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_92"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_5335",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_92"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_6440",
          "actual": "audit_record_3737"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "step_no": {
          "expected": 2,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_3737",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_5335",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_22

```json
{
  "case_id": "case_22",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.875,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_4990",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "account_4990",
          "actual": "search_8911"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "system_id": {
          "expected": "search_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "search_8911",
          "actual": "audit_record_3482"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "analytics_platform"
        },
        "resource_id": {
          "expected": "audit_record_3482",
          "actual": "analytics_4440"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_ANONYMIZED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ANONYMIZED"
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_4440",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED"
  ]
}
```

## case_23

```json
{
  "case_id": "case_23",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.75,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_410",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_4128",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "export_service"
        },
        "resource_id": {
          "expected": "account_410",
          "actual": "export_7364"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "system_id": {
          "expected": "export_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "export_7364",
          "actual": "search_898"
        }
      }
    },
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "search_service",
          "actual": null
        },
        "resource_id": {
          "expected": "search_898",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": null
        },
        "state": {
          "expected": "ABSENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 8,
      "differences": {
        "step_no": {
          "expected": 8,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_4128",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_24

```json
{
  "case_id": "case_24",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.8571428571428571,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_7095",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 7,
      "differences": {
        "step_no": {
          "expected": 7,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_7095",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_25

```json
{
  "case_id": "case_25",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.3333333333333333,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_3136",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_92"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_1895",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_92"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_3136",
          "actual": "audit_record_451"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "step_no": {
          "expected": 2,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "security_service",
          "actual": null
        },
        "resource_id": {
          "expected": "audit_record_451",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": null
        },
        "state": {
          "expected": "PRESENT",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_1895",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_26

```json
{
  "case_id": "case_26",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 0.8,
  "recall": 0.6666666666666666,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_5684",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_92"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_4566",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_92"
    }
  ],
  "extra_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "backup_service",
      "resource_id": "backup_3120",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": "evidence_92"
    }
  ],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "account_5684",
          "actual": "backup_3120"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_4566",
          "actual": "data_flow_6244"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "integration_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "data_flow_6244",
          "actual": "backup_3120"
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": "VERIFY_RESTORE_BLOCKED"
        },
        "state": {
          "expected": "DISABLED",
          "actual": "BLOCKED"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": 6,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "backup_service",
          "actual": null
        },
        "resource_id": {
          "expected": "backup_3120",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RESTORE_BLOCKED",
          "actual": null
        },
        "state": {
          "expected": "BLOCKED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_27

```json
{
  "case_id": "case_27",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 0.8,
  "recall": 0.6666666666666666,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_3866",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_92"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_4574",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_92"
    }
  ],
  "extra_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "backup_service",
      "resource_id": "backup_5970",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": "evidence_92"
    }
  ],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "account_3866",
          "actual": "backup_5970"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_4574",
          "actual": "data_flow_2295"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "integration_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "data_flow_2295",
          "actual": "backup_5970"
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": "VERIFY_RESTORE_BLOCKED"
        },
        "state": {
          "expected": "DISABLED",
          "actual": "BLOCKED"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": 6,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "backup_service",
          "actual": null
        },
        "resource_id": {
          "expected": "backup_5970",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RESTORE_BLOCKED",
          "actual": null
        },
        "state": {
          "expected": "BLOCKED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_28

```json
{
  "case_id": "case_28",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 0.8,
  "recall": 0.6666666666666666,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_5482",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_92"
    },
    {
      "phase": "VERIFICATION",
      "system_id": "analytics_platform",
      "resource_id": "analytics_6077",
      "operation": "VERIFY_RECORD_ANONYMIZED",
      "state": "ANONYMIZED",
      "evidence_id": "evidence_92"
    }
  ],
  "extra_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "backup_service",
      "resource_id": "backup_838",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": "evidence_92"
    }
  ],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "account_5482",
          "actual": "backup_838"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "analytics_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "analytics_6077",
          "actual": "data_flow_2337"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "system_id": {
          "expected": "integration_service",
          "actual": "backup_service"
        },
        "resource_id": {
          "expected": "data_flow_2337",
          "actual": "backup_838"
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": "VERIFY_RESTORE_BLOCKED"
        },
        "state": {
          "expected": "DISABLED",
          "actual": "BLOCKED"
        }
      }
    },
    {
      "position": 6,
      "differences": {
        "step_no": {
          "expected": 6,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "backup_service",
          "actual": null
        },
        "resource_id": {
          "expected": "backup_838",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RESTORE_BLOCKED",
          "actual": null
        },
        "state": {
          "expected": "BLOCKED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_92",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_29

```json
{
  "case_id": "case_29",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.8571428571428571,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_7012",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_3954",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 9,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "account_7012",
          "actual": "search_1993"
        }
      }
    },
    {
      "position": 10,
      "differences": {
        "system_id": {
          "expected": "search_service",
          "actual": "support_platform"
        },
        "resource_id": {
          "expected": "search_1993",
          "actual": "support_5281"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_REDACTED"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "REDACTED"
        }
      }
    },
    {
      "position": 11,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "analytics_platform"
        },
        "resource_id": {
          "expected": "audit_record_3954",
          "actual": "analytics_5208"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_ANONYMIZED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ANONYMIZED"
        }
      }
    },
    {
      "position": 12,
      "differences": {
        "system_id": {
          "expected": "support_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "support_5281",
          "actual": "data_flow_3827"
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "REDACTED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 13,
      "differences": {
        "step_no": {
          "expected": 13,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_5208",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 14,
      "differences": {
        "step_no": {
          "expected": 14,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "integration_service",
          "actual": null
        },
        "resource_id": {
          "expected": "data_flow_3827",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": null
        },
        "state": {
          "expected": "DISABLED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "UNSCOPED_SUBJECT_DOCUMENT_REQUIRES_REVIEW"
  ]
}
```

## case_30

```json
{
  "case_id": "case_30",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.8571428571428571,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_4163",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    },
    {
      "phase": "VERIFICATION",
      "system_id": "security_service",
      "resource_id": "audit_record_1707",
      "operation": "VERIFY_RECORD_PRESENT",
      "state": "PRESENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 9,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "search_service"
        },
        "resource_id": {
          "expected": "account_4163",
          "actual": "search_9359"
        }
      }
    },
    {
      "position": 10,
      "differences": {
        "system_id": {
          "expected": "search_service",
          "actual": "support_platform"
        },
        "resource_id": {
          "expected": "search_9359",
          "actual": "support_6477"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_REDACTED"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "REDACTED"
        }
      }
    },
    {
      "position": 11,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "analytics_platform"
        },
        "resource_id": {
          "expected": "audit_record_1707",
          "actual": "analytics_3697"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_ANONYMIZED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "ANONYMIZED"
        }
      }
    },
    {
      "position": 12,
      "differences": {
        "system_id": {
          "expected": "support_platform",
          "actual": "integration_service"
        },
        "resource_id": {
          "expected": "support_6477",
          "actual": "data_flow_8524"
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": "VERIFY_DATA_FLOW_DISABLED"
        },
        "state": {
          "expected": "REDACTED",
          "actual": "DISABLED"
        }
      }
    },
    {
      "position": 13,
      "differences": {
        "step_no": {
          "expected": 13,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "analytics_platform",
          "actual": null
        },
        "resource_id": {
          "expected": "analytics_3697",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_ANONYMIZED",
          "actual": null
        },
        "state": {
          "expected": "ANONYMIZED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    },
    {
      "position": 14,
      "differences": {
        "step_no": {
          "expected": 14,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "integration_service",
          "actual": null
        },
        "resource_id": {
          "expected": "data_flow_8524",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_DATA_FLOW_DISABLED",
          "actual": null
        },
        "state": {
          "expected": "DISABLED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_31

```json
{
  "case_id": "case_31",
  "expected_status": "COMPLETE",
  "actual_status": "COMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.6666666666666666,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_4857",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": "evidence_51"
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 1,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_4857",
          "actual": "audit_record_6909"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 2,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "identity_service"
        },
        "resource_id": {
          "expected": "audit_record_6909",
          "actual": "tombstone_440"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_REDACTED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "REDACTED"
        }
      }
    },
    {
      "position": 3,
      "differences": {
        "step_no": {
          "expected": 3,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "identity_service",
          "actual": null
        },
        "resource_id": {
          "expected": "tombstone_440",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "evidence_51",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": []
}
```

## case_32

```json
{
  "case_id": "case_32",
  "expected_status": "INCOMPLETE",
  "actual_status": "INCOMPLETE",
  "exact_steps": false,
  "precision": 1.0,
  "recall": 0.8,
  "missing_steps": [
    {
      "phase": "VERIFICATION",
      "system_id": "account_service",
      "resource_id": "account_8858",
      "operation": "VERIFY_RECORD_ABSENT",
      "state": "ABSENT",
      "evidence_id": ""
    }
  ],
  "extra_steps": [],
  "positional_differences": [
    {
      "position": 3,
      "differences": {
        "system_id": {
          "expected": "account_service",
          "actual": "security_service"
        },
        "resource_id": {
          "expected": "account_8858",
          "actual": "audit_record_7068"
        },
        "operation": {
          "expected": "VERIFY_RECORD_ABSENT",
          "actual": "VERIFY_RECORD_PRESENT"
        },
        "state": {
          "expected": "ABSENT",
          "actual": "PRESENT"
        }
      }
    },
    {
      "position": 4,
      "differences": {
        "system_id": {
          "expected": "security_service",
          "actual": "identity_service"
        },
        "resource_id": {
          "expected": "audit_record_7068",
          "actual": "tombstone_9178"
        },
        "operation": {
          "expected": "VERIFY_RECORD_PRESENT",
          "actual": "VERIFY_RECORD_REDACTED"
        },
        "state": {
          "expected": "PRESENT",
          "actual": "REDACTED"
        }
      }
    },
    {
      "position": 5,
      "differences": {
        "step_no": {
          "expected": 5,
          "actual": null
        },
        "phase": {
          "expected": "VERIFICATION",
          "actual": null
        },
        "system_id": {
          "expected": "identity_service",
          "actual": null
        },
        "resource_id": {
          "expected": "tombstone_9178",
          "actual": null
        },
        "operation": {
          "expected": "VERIFY_RECORD_REDACTED",
          "actual": null
        },
        "state": {
          "expected": "REDACTED",
          "actual": null
        },
        "evidence_id": {
          "expected": "",
          "actual": null
        }
      }
    }
  ],
  "wrong_order": true,
  "review_reasons": [
    "RETENTION_PERIOD_NOT_ESTABLISHED"
  ]
}
```
