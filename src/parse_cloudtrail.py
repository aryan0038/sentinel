"""Parse raw CloudTrail logs into one row per event.

Handles three layouts found in the public datasets:
  * JSON Lines (one event per line)        - Splunk Attack Data
  * {"Records": [...]} wrapper files       - native CloudTrail delivery (Invictus)
  * a top-level JSON array of events

Output columns are deliberately split into
  * model-facing fields (time, user, action, ip, region, result)
  * provenance fields (collection, source_file, technique_id, label_scope)
  * leakage-prone fields (account_id, user_agent, arn) kept separately so the
    feature step can mask them. See LEAKAGE_FIELDS.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd

# Word-boundary guards: Invictus filenames contain timestamps like 20230710T1145Z
# that must not be read as ATT&CK technique IDs.
TECHNIQUE_RE = re.compile(r"(?<![0-9A-Za-z])(T\d{4}(?:\.\d{3})?)(?![0-9A-Za-z])")

# Fields that identify the lab environment rather than the behaviour.
# The feature pipeline must drop or mask these before training (see proposal).
LEAKAGE_FIELDS = ["account_id", "user_agent", "arn", "principal_id", "access_key_id"]

COLUMNS = [
    "event_id", "event_time", "user", "user_type", "event_source", "event_name", "region",
    "source_ip", "result", "error_code", "read_only",
    "account_id", "user_agent", "arn", "principal_id", "access_key_id",
    "collection", "source_file", "technique_id", "label_scope", "stratus_marker",
]


def iter_events_from_text(text: str):
    """Yield raw event dicts from CloudTrail text in any supported layout."""
    text = text.strip()
    if not text:
        return
    if text[0] == "{":
        # Either a single {"Records": [...]} document or JSON Lines.
        try:
            doc = json.loads(text)
            if isinstance(doc, dict) and "Records" in doc:
                yield from doc["Records"]
                return
            if isinstance(doc, dict):
                yield doc
                return
        except json.JSONDecodeError:
            pass
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                yield obj
    elif text[0] == "[":
        yield from json.loads(text)


def _iter_events(path: Path):
    """Yield raw event dicts from a file."""
    yield from iter_events_from_text(path.read_text(encoding="utf-8", errors="replace"))


def _user_name(ident: dict) -> str:
    if not isinstance(ident, dict):
        return "unknown"
    if ident.get("userName"):
        return ident["userName"]
    arn = ident.get("arn") or ""
    if arn:
        return arn.rsplit("/", 1)[-1]
    return ident.get("principalId") or ident.get("type") or "unknown"


def _result(ev: dict) -> str:
    if ev.get("errorCode") or ev.get("errorMessage"):
        return "failure"
    resp = ev.get("responseElements")
    if isinstance(resp, dict) and str(resp.get("ConsoleLogin", "")).lower() == "failure":
        return "failure"
    return "success"


def parse_event(ev: dict, meta: dict) -> dict:
    ident = ev.get("userIdentity") or {}
    ua = ev.get("userAgent") or ""
    return {
        "event_id": ev.get("eventID"),
        "event_time": ev.get("eventTime"),
        "user": _user_name(ident),
        "user_type": ident.get("type"),
        "event_source": ev.get("eventSource"),
        "event_name": ev.get("eventName"),
        "region": ev.get("awsRegion"),
        "source_ip": ev.get("sourceIPAddress"),
        "result": _result(ev),
        "error_code": ev.get("errorCode"),
        "read_only": ev.get("readOnly"),
        "account_id": ident.get("accountId") or ev.get("recipientAccountId"),
        "user_agent": ua,
        "arn": ident.get("arn"),
        "principal_id": ident.get("principalId"),
        "access_key_id": ident.get("accessKeyId"),
        "stratus_marker": "stratus-red-team" in ua.lower()
        or "stratus-red-team" in (ident.get("arn") or "").lower(),
        **meta,
    }


def parse_path(path: Path, collection: str, root: Path) -> list[dict]:
    rel = str(path.relative_to(root))
    m = TECHNIQUE_RE.search(rel)
    meta = {
        "collection": collection,
        "source_file": rel,
        "technique_id": m.group(1) if m else None,
        # 'dataset' = label comes from the folder, not from the individual event.
        # Such files also contain background events, so treat as weak labels.
        "label_scope": "dataset",
    }
    return [parse_event(ev, meta) for ev in _iter_events(path)]


def build(raw: Path) -> pd.DataFrame:
    rows: list[dict] = []
    for p in sorted((raw / "splunk").glob("*.json")):
        rows += parse_path(p, "splunk", raw)
    for p in sorted((raw / "invictus" / "CloudTrail").glob("*.json")):
        rows += parse_path(p, "invictus", raw)
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["event_time"] = pd.to_datetime(df["event_time"], utc=True, errors="coerce", format="ISO8601")
    df = df.dropna(subset=["event_time"]).sort_values("event_time").reset_index(drop=True)
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw", type=Path)
    ap.add_argument("--out", default="data/interim/events.parquet", type=Path)
    args = ap.parse_args()
    df = build(args.raw)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(args.out, index=False)
    print(f"wrote {len(df):,} events -> {args.out}")


def parse_text(text: str, name: str = "upload") -> pd.DataFrame:
    """Parse uploaded CloudTrail text into the same table the experiments use."""
    meta = {"collection": "upload", "source_file": name, "technique_id": None, "label_scope": "none"}
    rows = [parse_event(ev, meta) for ev in iter_events_from_text(text) if isinstance(ev, dict)]
    df = pd.DataFrame(rows, columns=COLUMNS)
    df["event_time"] = pd.to_datetime(df["event_time"], utc=True, errors="coerce", format="ISO8601")
    return df.dropna(subset=["event_time"]).sort_values("event_time", kind="stable").reset_index(drop=True)
