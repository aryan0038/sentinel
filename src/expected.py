"""A-priori mapping: ATT&CK technique -> features that SHOULD explain an alert.

Written BEFORE any detector was trained or scored (5-9 Dec 2026, before running
src/experiment.py), from the technique's public description only. It must not be
edited after seeing explanation results; changes require a new, dated note in
README and the old mapping's numbers must be reported alongside.

A technique is omitted when I could not state expected features without looking
at the data (those events are excluded from the explanation check, not guessed).
"""

LOGIN_FAIL = ["failed", "act_login", "svc_signin", "failures_10m", "same_call_10m"]
DISCOVERY = ["act_read", "burst_5m", "same_call_10m", "distinct_calls_10m"]

EXPECTED: dict[str, list[str]] = {
    # credential access / brute force
    "T1110.001": LOGIN_FAIL,
    "T1110.003": LOGIN_FAIL,
    "T1621": LOGIN_FAIL,
    "T1078.004": ["act_login", "svc_signin"],
    # valid accounts / account manipulation (identity changes)
    "T1078": ["svc_iam", "act_write", "event_rarity", "act_login"],
    "T1098": ["svc_iam", "act_destructive", "act_write", "event_rarity"],
    "T1098.003": ["svc_iam", "act_write", "event_rarity"],
    # defence evasion
    "T1562.008": ["svc_logging", "act_destructive", "act_write"],
    "T1562.007": ["svc_ec2", "act_write"],
    # exfiltration / collection
    "T1537": ["svc_ec2", "act_write"],
    "T1530": ["svc_s3", "same_call_10m", "burst_5m", "act_read", "act_write"],
    "T1552": DISCOVERY,
    "T1555.006": DISCOVERY,
    # discovery
    "T1580": DISCOVERY,
    "T1526": DISCOVERY,
    "T1087.004": DISCOVERY,
    # impact
    "T1486": ["act_destructive", "act_write", "svc_kms", "svc_s3"],
    "T1485": ["act_destructive", "svc_s3"],
    "T1490": ["act_write", "svc_s3"],
    # behavioural spike: many server launches in one day
    "SPIKE-INSTANCES": ["svc_ec2", "act_write", "burst_5m", "same_call_10m"],
}

MIN_EVENTS = 5  # techniques with fewer alerted events are reported but not scored
