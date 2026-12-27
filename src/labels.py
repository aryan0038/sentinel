"""Event-level labels, de-duplication and leakage masking.

Why this exists
---------------
Splunk labels attacks per *folder*; many folders also hold ordinary background
calls, and several files are exact copies of each other. This module turns the
folder tags into event-level labels with explicit, auditable rules:

  attack      event is part of the simulated attack (rule below)
  normal      background activity in a file where the attack is a specific API
              call or time window (ASSUMED normal - see label_confidence)
  unlabelled  cannot be assigned honestly; excluded from training AND scoring

Every rule is listed in RULES so a reviewer can read exactly what was assumed.
"""
from __future__ import annotations

import hashlib
import re

import pandas as pd

ALL = None  # rule applies to every event in the file


def _is_acl_change(df):
    return df.event_name.str.contains("NetworkAcl") & ~df.event_name.str.startswith("Describe")


# (file substring, technique, which events are attack, what the rest are)
# `which` = ALL | set of event names | callable(df)->bool Series
# `rest`  = "normal" (assumed background) | "unlabelled"
RULES = [
    # --- curated small simulations: every event belongs to the attack ---------
    ("T1021.008_aws_ec2_multiple_ssh", "T1021.008", ALL, None),
    ("T1078.004_aws_login_sfa", "T1078.004", ALL, None),
    ("T1078_aws_create_policy_version", "T1078", ALL, None),
    ("T1078_aws_createloginprofile", "T1078", ALL, None),
    ("T1078_aws_setdefaultpolicyversion", "T1078", ALL, None),
    ("T1078_aws_updateloginprofile", "T1078", ALL, None),
    ("T1087.004_", "T1087.004", ALL, None),
    ("T1098.003_", "T1098.003", ALL, None),
    ("T1098_aws_iam_", "T1098", ALL, None),
    ("T1110.001_", "T1110.001", ALL, None),
    ("T1110.002_", "T1110.002", ALL, None),
    ("T1110.003_", "T1110.003", ALL, None),
    ("T1119_", "T1119", ALL, None),
    ("T1185_", "T1185", ALL, None),
    ("T1201_", "T1201", ALL, None),
    ("T1204.003_", "T1204.003", ALL, None),
    ("T1204_aws_updatelambda", "T1204", ALL, None),
    ("T1485_", "T1485", ALL, None),
    ("T1486_s3_file_encryption", "T1486", ALL, None),
    ("T1490_", "T1490", ALL, None),
    ("T1526_aws_security_scanner", "T1526", ALL, None),  # scanner = the attack
    ("T1530_aws_cloudwatch_logs", "T1530", ALL, None),
    ("T1530_aws_exfil_high", "T1530", ALL, None),
    ("T1530_aws_s3_public_bucket", "T1530", ALL, None),
    ("T1537_", "T1537", ALL, None),
    ("T1552_", "T1552", ALL, None),
    ("T1555.006_", "T1555.006", ALL, None),
    ("T1556.006_", "T1556.006", ALL, None),
    ("T1562.008_", "T1562.008", ALL, None),
    ("T1578.005_", "T1578.005", ALL, None),
    ("T1580_aws_bedrock", "T1580", ALL, None),
    ("T1580_aws_iam_assume_role_policy", "T1580", ALL, None),
    ("T1586.003_", "T1586.003", ALL, None),
    ("T1621_", "T1621", ALL, None),
    # --- mixed files: attack = specific calls, remainder = assumed background --
    ("T1078_aws_createaccesskey", "T1078", {"CreateAccessKey"}, "unlabelled"),
    ("T1486_aws_kms_key", "T1486",
     {"CreateKey", "PutKeyPolicy", "ScheduleKeyDeletion", "DisableKey", "CreateAlias"}, "normal"),
    ("T1562.007_aws_create_acl", "T1562.007", _is_acl_change, "normal"),
    ("T1562.007_aws_delete_acl", "T1562.007", _is_acl_change, "normal"),
    ("T1580_aws_iam_accessdenied", "T1580", lambda d: d.result == "failure", "unlabelled"),
    # --- ambiguous: cannot separate attack from background honestly ------------
    ("T1580_aws_iam_excessive_list", "T1580", set(), "unlabelled"),
]

SPIKE_DAY = pd.Timestamp("2020-11-20", tz="UTC").date()
SPIKE_TECHNIQUE = "SPIKE-INSTANCES"  # behavioural, not an ATT&CK ID


def _apply(df: pd.DataFrame, which, rest):
    if which is ALL:
        return pd.Series("attack", index=df.index)
    m = which(df) if callable(which) else df.event_name.isin(which)
    return pd.Series(["attack" if x else rest for x in m], index=df.index)


def label_events(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["label"] = "unlabelled"
    df["attack_technique"] = None
    df["label_confidence"] = "n/a"

    for sub, tech, which, rest in RULES:
        idx = df.index[df.source_file.str.contains(re.escape(sub), regex=True)]
        if len(idx) == 0:
            continue
        sub_df = df.loc[idx]
        lab = _apply(sub_df, which, rest if rest else "attack")
        df.loc[idx, "label"] = lab
        att = lab.index[lab == "attack"]
        df.loc[att, "attack_technique"] = tech
        df.loc[att, "label_confidence"] = "curated" if which is ALL else "rule"
        norm = lab.index[lab == "normal"]
        df.loc[norm, "label_confidence"] = "assumed"

    # synthetic behavioural file: steady baseline days vs one spike day
    sb = df.source_file.str.contains("abnormally_high_cloud_instances")
    day = df.event_time.dt.date
    df.loc[sb & (day < SPIKE_DAY), ["label", "label_confidence"]] = ["normal", "assumed"]
    spike = sb & (day == SPIKE_DAY)
    df.loc[spike, ["label", "attack_technique", "label_confidence"]] = ["attack", SPIKE_TECHNIQUE, "rule"]

    # Invictus / Stratus: only events carrying the tool's own marker are attack
    inv = df.collection == "invictus"
    df.loc[inv & df.stratus_marker, ["label", "attack_technique", "label_confidence"]] = \
        ["attack", "STRATUS", "marker"]
    return df


_PRIORITY = {"attack": 0, "normal": 1, "unlabelled": 2}


def dedupe(df: pd.DataFrame) -> pd.DataFrame:
    """Drop events that are the same CloudTrail record copied into several files.

    Identity = CloudTrail `eventID`. It is only trusted where it is unique inside
    its own file: the synthetic spike file reuses a handful of IDs across thousands
    of different events, so rows whose ID repeats within a file (or is missing) are
    never treated as duplicates. Repeated identical calls in the same second are
    real behaviour, not duplicates.
    If copies disagree on the label, the strongest wins (attack > normal).
    """
    df = df.copy()
    has_id = df["event_id"].notna()
    repeats_in_file = df.duplicated(["source_file", "event_id"], keep=False)
    trusted = has_id & ~repeats_in_file
    df["_p"] = df.label.map(_PRIORITY)
    df["n_copies"] = 1
    t = df[trusted].sort_values("_p", kind="stable")
    t["n_copies"] = t.groupby("event_id")["_p"].transform("size")
    t = t.drop_duplicates("event_id", keep="first")
    out = pd.concat([df[~trusted], t]).drop(columns="_p")
    return out.sort_values("event_time", kind="stable").reset_index(drop=True)


# ----------------------------------------------------------------- masking --
def _h(x, n=8):
    return hashlib.sha1(str(x).encode()).hexdigest()[:n]


def ua_family(ua: str) -> str:
    """Coarse client family. Tool-specific strings (incl. the Stratus tag) are
    collapsed so the model cannot recognise the lab tooling."""
    u = (ua or "").lower()
    if "stratus-red-team" in u:
        return "sdk"
    if "aws-cli" in u:
        return "cli"
    if "boto" in u or "aws-sdk" in u or "go-http" in u or "python-requests" in u:
        return "sdk"
    if "mozilla" in u or "console.amazonaws" in u:
        return "browser"
    if "aws-internal" in u or "amazonaws.com" in u or u.startswith("["):
        return "aws-service"
    return "other"


def mask(df: pd.DataFrame) -> pd.DataFrame:
    """Model-facing view: environment-identifying fields removed or pseudonymised."""
    out = df.copy()
    out["user_key"] = out["user"].map(_h)
    out["ua_family"] = out["user_agent"].map(ua_family)
    out["ip_net"] = out["source_ip"].astype(str).str.replace(r"(\d+\.\d+\.\d+)\.\d+$", r"\1.0", regex=True)
    drop = ["user", "account_id", "user_agent", "arn", "principal_id", "access_key_id",
            "source_file", "stratus_marker", "source_ip"]
    return out.drop(columns=drop)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    src = pd.read_parquet("data/interim/events.parquet")
    lab = dedupe(label_events(src))
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    lab.to_parquet("data/processed/events_labelled.parquet", index=False)
    mask(lab).to_parquet("data/processed/events_masked.parquet", index=False)
    print(f"{len(src):,} parsed -> {len(lab):,} after de-duplication")
    print(lab.label.value_counts().to_string())
    sys.exit(0)
