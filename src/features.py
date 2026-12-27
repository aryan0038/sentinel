"""Explainable event features.

Design rules (see README "Honest limits"):
  * Only masked, behaviour-level information goes into the model matrix: no
    account IDs, ARNs, raw user agents, file names, raw IPs or timestamps.
  * History is limited to short look-back windows inside one (source, user)
    session. The public datasets are stitched from different environments, so
    long per-user baselines ("this user never did X") would only measure how
    large a session file is, not how unusual the behaviour is.
  * Every feature has a plain-English phrase used in alert reasons.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

READ_PREFIX = ("List", "Describe", "Get", "BatchGet", "Lookup", "Search", "Head", "View")
DESTRUCT_PREFIX = ("Delete", "Stop", "Disable", "Terminate", "Deactivate", "Remove", "Revoke",
                   "Schedule", "Detach", "Cancel", "Disassociate", "Deregister")
WRITE_PREFIX = ("Create", "Put", "Modify", "Update", "Attach", "Authorize", "Set", "Run", "Start",
                "Enable", "Import", "Register", "Add", "Associate", "Replace", "Copy", "Share",
                "Reset", "Change", "Upload", "Send")
LOGGING_SOURCES = ("cloudtrail", "guardduty", "config", "logs", "wafv2", "waf", "securityhub")
SOURCES = ["iam", "s3", "ec2", "kms", "sts", "signin"]

FEATURES = [
    "failed", "read_only_call",
    "client_cli", "client_sdk", "client_browser", "client_aws_service", "client_other",
    "id_iam_user", "id_assumed_role", "id_root", "id_service", "id_other",
    "svc_iam", "svc_s3", "svc_ec2", "svc_kms", "svc_sts", "svc_signin", "svc_logging", "svc_other",
    "act_read", "act_write", "act_destructive", "act_login",
    "event_rarity", "burst_5m", "same_call_10m", "failures_10m", "distinct_calls_10m",
]

# Plain-English reason fragments for each feature (used by the app).
PHRASES = {
    "failed": "the call failed or was denied",
    "read_only_call": "it only reads data (no changes)",
    "client_cli": "it came from the AWS command line",
    "client_sdk": "it came from a script or SDK",
    "client_browser": "it came from a web browser",
    "client_aws_service": "it came from an AWS service",
    "client_other": "it came from an unrecognised client",
    "id_iam_user": "it was made by an IAM user",
    "id_assumed_role": "it was made through an assumed role",
    "id_root": "it was made by the root account",
    "id_service": "it was made by an AWS service",
    "id_other": "it was made by an unusual identity type",
    "svc_iam": "it targets identity and access (IAM)",
    "svc_s3": "it targets storage (S3)",
    "svc_ec2": "it targets servers and networking (EC2)",
    "svc_kms": "it targets encryption keys (KMS)",
    "svc_sts": "it targets temporary credentials (STS)",
    "svc_signin": "it is a sign-in event",
    "svc_logging": "it touches logging or security services",
    "svc_other": "it targets a less common service",
    "act_read": "it reads or lists information",
    "act_write": "it creates or changes something",
    "act_destructive": "it deletes, stops or disables something",
    "act_login": "it is a console login",
    "event_rarity": "this action is rare in normal activity",
    "burst_5m": "the same user made many calls in 5 minutes",
    "same_call_10m": "the same call was repeated many times in 10 minutes",
    "failures_10m": "there were many failures from this user in 10 minutes",
    "distinct_calls_10m": "the user tried many different calls in 10 minutes",
}


def _prefix(name: str, prefixes) -> bool:
    return isinstance(name, str) and name.startswith(prefixes)


def _ua_family(ua: str) -> str:
    from .labels import ua_family
    return ua_family(ua)


def _roll(df: pd.DataFrame, keys: list[str], value: pd.Series, window: str, how: str) -> pd.Series:
    """Look-back window statistic per group; df must be sorted by time."""
    s = pd.Series(value.to_numpy(dtype=float), index=pd.DatetimeIndex(df["event_time"]))
    out = np.empty(len(df), dtype=float)
    for _, idx in df.groupby(keys, sort=False).indices.items():
        g = s.iloc[idx]
        r = g.rolling(window)
        out[idx] = (r.sum() if how == "sum" else r.apply(lambda a: len(np.unique(a)), raw=True)).to_numpy()
    return pd.Series(out, index=df.index)


def base_features(lab: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (sorted event frame, feature frame without event_rarity)."""
    df = lab.sort_values("event_time", kind="stable").reset_index(drop=True)
    name = df["event_name"].fillna("")
    src = df["event_source"].fillna("").str.replace(".amazonaws.com", "", regex=False)
    fam = df["user_agent"].map(_ua_family)
    ut = df["user_type"].fillna("")

    f = pd.DataFrame(index=df.index)
    f["failed"] = (df["result"] == "failure").astype(float)
    f["read_only_call"] = df["read_only"].map(lambda v: 1.0 if v is True else 0.0)
    for k in ["cli", "sdk", "browser", "aws_service", "other"]:
        f[f"client_{k}"] = (fam == k.replace("_", "-")).astype(float)
    f["id_iam_user"] = (ut == "IAMUser").astype(float)
    f["id_assumed_role"] = (ut == "AssumedRole").astype(float)
    f["id_root"] = (ut == "Root").astype(float)
    f["id_service"] = ut.isin(["AWSService", "AWSAccount"]).astype(float)
    f["id_other"] = (~ut.isin(["IAMUser", "AssumedRole", "Root", "AWSService", "AWSAccount"])).astype(float)
    for s in SOURCES:
        f[f"svc_{s}"] = (src == s).astype(float)
    f["svc_logging"] = src.isin(LOGGING_SOURCES).astype(float)
    f["svc_other"] = (1 - f[[f"svc_{s}" for s in SOURCES] + ["svc_logging"]].sum(axis=1)).clip(lower=0)
    login = name == "ConsoleLogin"
    f["act_login"] = login.astype(float)
    f["act_read"] = name.map(lambda n: _prefix(n, READ_PREFIX)).astype(float)
    f["act_destructive"] = name.map(lambda n: _prefix(n, DESTRUCT_PREFIX)).astype(float)
    f["act_write"] = (name.map(lambda n: _prefix(n, WRITE_PREFIX)) & ~login).astype(float)

    ones = pd.Series(1.0, index=df.index)
    sess = ["source_file", "user"]
    f["burst_5m"] = np.log1p(_roll(df, sess, ones, "5min", "sum"))
    f["same_call_10m"] = np.log1p(_roll(df, sess + ["event_name"], ones, "10min", "sum"))
    f["failures_10m"] = np.log1p(_roll(df, sess, f["failed"], "10min", "sum"))
    codes = pd.Series(pd.factorize(name)[0], index=df.index)
    f["distinct_calls_10m"] = np.log1p(_roll(df, sess, codes, "10min", "nunique"))
    return df, f


def rarity_table(train_names: pd.Series) -> tuple[dict, int]:
    counts = train_names.value_counts().to_dict()
    return counts, int(len(train_names))


def add_rarity(f: pd.DataFrame, names: pd.Series, counts: dict, n: int, vocab: int = 200) -> pd.DataFrame:
    """-log of the smoothed frequency of the call in *training normal* activity."""
    out = f.copy()
    p = names.map(lambda x: (counts.get(x, 0) + 1) / (n + vocab))
    out["event_rarity"] = -np.log(p.astype(float))
    return out[FEATURES]
