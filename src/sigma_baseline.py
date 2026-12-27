"""Minimal Sigma evaluator for the Invictus AWS rule set.

Runs a rule only if every field it uses exists in our parsed table; the rest are
reported as unsupported (never silently dropped). Rule files are untrusted data,
so conditions are parsed by a small recursive parser, not eval().
"""
from __future__ import annotations

import fnmatch
import re
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

FIELD_MAP = {
    "eventSource": "event_source",
    "eventName": "event_name",
    "userIdentity.type": "user_type",
    "type": "user_type",          # used by aws_enum_buckets as a bare field
    "errorCode": "error_code",
}


def _field_match(series: pd.Series, mod: str | None, values) -> np.ndarray:
    vals = values if isinstance(values, list) else [values]
    s = series.fillna("").astype(str)
    out = np.zeros(len(s), dtype=bool)
    for v in vals:
        v = "" if v is None else str(v)
        if mod == "contains":
            out |= s.str.contains(re.escape(v), case=False, regex=True).to_numpy()
        elif mod == "startswith":
            out |= s.str.lower().str.startswith(v.lower()).to_numpy()
        elif mod == "endswith":
            out |= s.str.lower().str.endswith(v.lower()).to_numpy()
        elif "*" in v or "?" in v:
            pat = re.compile(fnmatch.translate(v), re.I)
            out |= s.map(lambda x: bool(pat.match(x))).to_numpy()
        else:
            out |= (s.str.lower() == v.lower()).to_numpy()
    return out


def _selection_fields(sel) -> set[str]:
    items = sel if isinstance(sel, list) else [sel]
    fields = set()
    for it in items:
        if isinstance(it, dict):
            fields |= {k.split("|")[0] for k in it}
    return fields


def _eval_selection(df: pd.DataFrame, sel) -> np.ndarray:
    items = sel if isinstance(sel, list) else [sel]
    result = np.zeros(len(df), dtype=bool)
    for it in items:
        if not isinstance(it, dict):
            continue
        m = np.ones(len(df), dtype=bool)
        for key, val in it.items():
            field, _, mod = key.partition("|")
            m &= _field_match(df[FIELD_MAP[field]], mod or None, val)
        result |= m
    return result


# --- condition parser: or / and / not / parentheses / "1 of pattern*" ----------
_TOKEN = re.compile(r"\(|\)|[^\s()]+")


def _eval_condition(cond: str, sels: dict[str, np.ndarray]) -> np.ndarray:
    toks = _TOKEN.findall(cond)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def or_expr():
        v = and_expr()
        while peek() == "or":
            take()
            v = v | and_expr()
        return v

    def and_expr():
        v = not_expr()
        while peek() == "and":
            take()
            v = v & not_expr()
        return v

    def not_expr():
        if peek() == "not":
            take()
            return ~not_expr()
        return atom()

    def atom():
        t = take()
        if t == "(":
            v = or_expr()
            take()  # ')'
            return v
        if t in ("1", "all") and peek() == "of":
            take()
            pat = take()
            hit = [v for k, v in sels.items() if fnmatch.fnmatch(k, pat)]
            if not hit:
                raise ValueError(f"no selections match {pat}")
            return np.logical_or.reduce(hit) if t == "1" else np.logical_and.reduce(hit)
        return sels[t]

    out = or_expr()
    if pos != len(toks):
        raise ValueError(f"unparsed condition tail: {toks[pos:]}")
    return out


class SigmaBaseline:
    def __init__(self, rules_dir: str | Path):
        self.supported: list[dict] = []
        self.unsupported: list[dict] = []
        for f in sorted(Path(rules_dir).glob("*.yml")):
            rule = yaml.safe_load(f.read_text())
            det = rule["detection"]
            cond = str(det["condition"])
            sels = {k: v for k, v in det.items() if k != "condition"}
            fields = set().union(*[_selection_fields(v) for v in sels.values()]) if sels else set()
            entry = {"file": f.name, "title": rule.get("title", f.stem), "level": rule.get("level", ""),
                     "condition": cond, "selections": sels, "fields": sorted(fields)}
            missing = sorted(x for x in fields if x not in FIELD_MAP)
            if missing:
                entry["missing"] = missing
                self.unsupported.append(entry)
            else:
                self.supported.append(entry)

    def fire(self, df: pd.DataFrame) -> pd.DataFrame:
        """Boolean matrix: one column per supported rule (title)."""
        cols = {}
        for r in self.supported:
            sels = {k: _eval_selection(df, v) for k, v in r["selections"].items()}
            cols[r["title"]] = _eval_condition(r["condition"], sels)
        return pd.DataFrame(cols, index=df.index)

    def alerts(self, df: pd.DataFrame) -> np.ndarray:
        m = self.fire(df)
        return m.any(axis=1).to_numpy() if m.shape[1] else np.zeros(len(df), dtype=bool)
