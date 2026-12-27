"""Shared scoring + explanation engine used by the replay and the upload tool.

Why 'learn from the file'
-------------------------
The leave-one-source-out control (reports/leave_one_source_out.csv) shows that a
detector trained on one environment raises many false alarms on another. So the
upload tool does NOT apply the demo model to foreign logs by default: it learns
the uploaded environment's own early activity, then scores the rest. Sigma rules
(environment-independent) always run.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from .detectors import AE
from .features import FEATURES, PHRASES, add_rarity, base_features, rarity_table
from .sigma_baseline import SigmaBaseline

MIN_EVENTS = 400
MAX_EVENTS = 200_000


COUNT_TEMPLATES = {
    "burst_5m": "this user made {n} calls within 5 minutes",
    "same_call_10m": "this exact call was made {n} times by this user within 10 minutes",
    "failures_10m": "{n} failed calls from this user within 10 minutes",
    "distinct_calls_10m": "this user tried {n} different kinds of calls within 10 minutes",
}
COUNT_MIN = {"burst_5m": 3, "same_call_10m": 3, "failures_10m": 2, "distinct_calls_10m": 3}


def describe_feature(name: str, value: float, event_name: str) -> str:
    if name in COUNT_TEMPLATES:
        return COUNT_TEMPLATES[name].format(n=int(round(np.expm1(value))))
    if name == "event_rarity":
        return f"'{event_name}' is rare in this environment's normal activity"
    return PHRASES[name]


def _active(name: str, value: float) -> bool:
    if name in COUNT_MIN:
        return np.expm1(value) >= COUNT_MIN[name] - 1e-9
    return value > 0


def reasons(X: pd.DataFrame, names: pd.Series, importance: np.ndarray, k: int = 3) -> list[str]:
    """Plain-English reasons from the top features the event actually HAS.

    Attributes that are absent (value 0) are skipped because a sentence like
    'it creates something' would be false for an event that does not. Counts are
    only mentioned when they are meaningful (3+ calls, 2+ failures).
    """
    out = []
    Xv = X.to_numpy()
    for i in range(len(X)):
        order = np.argsort(-importance[i])
        picks = [j for j in order if _active(FEATURES[j], Xv[i, j])][:k]
        if not picks:
            picks = list(order[:1])
        out.append("Flagged because " + "; ".join(
            describe_feature(FEATURES[j], Xv[i, j], names.iloc[i]) for j in picks) + ".")
    return out


def importances(X: pd.DataFrame, iforest, ae, kind: str) -> np.ndarray:
    if kind == "Isolation Forest":
        import shap  # lazy: keeps API start-up memory low
        return -shap.TreeExplainer(iforest).shap_values(X.to_numpy())
    return ae.errors(X.to_numpy())


@dataclass
class EnvFit:
    iforest: IsolationForest
    ae: AE
    counts: dict
    n: int
    thresholds: dict = field(default_factory=dict)  # (detector, budget) -> value


def fit_environment(events: pd.DataFrame, budgets=(0.01, 0.05), train_frac=0.35, cal_frac=0.15, seed=0):
    """Learn normal from the earliest part of the file, calibrate on the next part, score the rest."""
    if len(events) < MIN_EVENTS:
        raise ValueError(f"Need at least {MIN_EVENTS} events to learn a baseline; this file has {len(events)}.")
    if len(events) > MAX_EVENTS:
        raise ValueError(f"File has {len(events):,} events; the limit is {MAX_EVENTS:,}.")
    df, f = base_features(events.assign(source_file="upload"))
    n = len(df)
    a, b = int(n * train_frac), int(n * (train_frac + cal_frac))
    tr, cal = np.arange(n) < a, (np.arange(n) >= a) & (np.arange(n) < b)
    counts, nn = rarity_table(df.loc[tr, "event_name"])
    X = add_rarity(f, df["event_name"], counts, nn)
    iforest = IsolationForest(n_estimators=200, max_samples=256, random_state=seed).fit(X[tr])
    ae = AE().fit(X[tr])
    scores = {"Isolation Forest": -iforest.score_samples(X), "Autoencoder": ae.score(X.to_numpy())}
    fit = EnvFit(iforest, ae, counts, nn)
    for det, s in scores.items():
        for bud in budgets:
            fit.thresholds[(det, bud)] = float(np.quantile(s[cal], 1 - bud))
    phase = np.where(tr, "learning baseline", np.where(cal, "calibration", "scored"))
    return df, X, scores, fit, phase


def score_upload(events: pd.DataFrame, detector: str, budget: float, rules_dir: str, return_details: bool = False):
    df, X, scores, fit, phase = fit_environment(events)
    s = scores[detector]
    thr = fit.thresholds[(detector, budget)]
    scored = phase == "scored"
    out = df.loc[scored, ["event_time", "user", "user_type", "event_name", "event_source", "region",
                          "source_ip", "result"]].copy()
    out["score"] = s[scored]
    out["alert"] = out["score"] > thr
    out["ratio_to_threshold"] = out["score"] / max(thr, 1e-9)
    sb = SigmaBaseline(rules_dir)
    fired = sb.fire(df.loc[scored])
    out["sigma_rules"] = fired.apply(lambda r: ", ".join(fired.columns[r.to_numpy()]), axis=1) if fired.shape[1] else ""
    out["reason"] = ""
    sel = out.index[out.alert]
    details = {}
    if len(sel):
        imp = importances(X.loc[sel], fit.iforest, fit.ae, detector)
        out.loc[sel, "reason"] = reasons(X.loc[sel], df.loc[sel, "event_name"], imp)
        if return_details:  # additive: per-alert top features, same importances as the reasons
            Xv = X.loc[sel].to_numpy()
            for r, idx in enumerate(sel):
                pos = np.clip(imp[r], 0, None)
                tot = float(pos.sum()) or 1.0
                top = np.argsort(-pos)[:5]
                details[idx] = [{"feature": FEATURES[j],
                                 "meaning": describe_feature(FEATURES[j], Xv[r, j], df.loc[idx, "event_name"]) if _active(FEATURES[j], Xv[r, j]) else PHRASES[FEATURES[j]],
                                 "share": float(pos[j] / tot)} for j in top if pos[j] > 0]
    out.loc[out.sigma_rules != "", "reason"] = (out.loc[out.sigma_rules != "", "reason"]
                                                 + " Sigma rule: " + out.loc[out.sigma_rules != "", "sigma_rules"])
    summary = {"events_total": int(len(df)), "events_baseline": int((phase == "learning baseline").sum()),
               "events_calibration": int((phase == "calibration").sum()), "events_scored": int(scored.sum()),
               "alerts": int(out.alert.sum()), "sigma_alerts": int((out.sigma_rules != "").sum()),
               "threshold": thr, "rules_supported": len(sb.supported), "rules_unsupported": len(sb.unsupported)}
    out = out.sort_values(["alert", "ratio_to_threshold"], ascending=False)
    if return_details:
        return out, summary, details
    return out, summary
