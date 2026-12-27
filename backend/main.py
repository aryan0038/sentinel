"""SENTINEL API: a thin FastAPI layer over the existing Python pipeline.
No model, threshold or evaluation logic is changed here; everything is read from the saved reports,
models and data, or computed by src.engine (the same code the Streamlit app uses).
Run:  uvicorn backend.main:app --port 8000
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sklearn.metrics import roc_auc_score, roc_curve

from src.engine import MAX_EVENTS, MIN_EVENTS, score_upload
from src.features import FEATURES
from src.parse_cloudtrail import parse_text

from .mitre import describe

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
RULES = str(ROOT / "app" / "rules")
MAX_BYTES = 60 * 1024 * 1024
SAMPLES = {"kms": ("KMS ransomware simulation (Splunk Attack Data)", ROOT / "samples" / "kms_key_sample.json"),
           "stratus": ("Stratus Red Team simulations (Invictus IR)", ROOT / "samples" / "stratus_sample.json")}

app = FastAPI(title="SENTINEL API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", *[o.strip().rstrip("/") for o in os.environ.get("SENTINEL_ALLOWED_ORIGINS", "").split(",") if o.strip()]],
                   allow_methods=["GET", "POST"], allow_headers=["*"])


@lru_cache
def results() -> dict:
    return json.loads((REPORTS / "results.json").read_text())


@lru_cache
def csv(name: str) -> pd.DataFrame:
    return pd.read_csv(REPORTS / name)


@lru_cache
def thresholds() -> dict:
    return joblib.load(ROOT / "models" / "detectors.joblib")["thresholds"]


@lru_cache
def labelled_counts() -> dict:
    lab = pd.read_parquet(ROOT / "data" / "processed" / "events_labelled.parquet", columns=["label"])
    return {"total": int(len(lab)), **{k: int(v) for k, v in lab.label.value_counts().items()}}


def records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records"))


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/overview")
def overview():
    r = results()
    return {
        "dataset": labelled_counts(),
        "features": len(FEATURES),
        "feature_names": FEATURES,
        "split": {"train": r["n_train"], "validation": r["n_val"], "test_normal": r["n_test_normal"], "test_attack": r["n_attack"]},
        "auc": r["auc"],
        "sigma": {"rules_runnable": r["sigma_rules_supported"], "rules_skipped": r["sigma_rules_unsupported"],
                  "false_alarm_rate": r["sigma_test_normal_alert_rate"], "attack_event_recall": r["sigma_attack_event_recall"]},
        "sources": ["Splunk Attack Data (Apache 2.0)", "Invictus IR Sigma-AWS and Stratus Red Team logs (MIT)", "MITRE ATT&CK"],
    }


@app.get("/api/replay")
def replay():
    d = pd.read_parquet(ROOT / "data" / "processed" / "replay.parquet")
    thr = thresholds()
    d["ep"] = (d.is_attack != d.is_attack.shift()).cumsum().where(d.is_attack)
    ev = pd.DataFrame({
        "n": d.event_no, "t": d.replay_time.dt.strftime("%Y-%m-%dT%H:%M:%SZ"), "name": d.event_name,
        "source": d.event_source, "region": d.region, "result": d.result, "user": d.user_key,
        "attack": d.is_attack, "tech": d.attack_technique.fillna(""), "ep": d.ep.fillna(-1).astype(int),
        "sIF": d.score_if, "sAE": d.score_ae, "sigma": d.sigma_alert,
        "ratioIF": d.score_if / thr["if@5%"], "ratioAE": d.score_ae / thr["ae@5%"],
        "if1": d["if_alert_1%"], "if5": d["if_alert_5%"], "ae1": d["ae_alert_1%"], "ae5": d["ae_alert_5%"],
        "reasonIF": d.reason_if.fillna(""), "reasonAE": d.reason_ae.fillna(""),
    })
    eps = d[d.is_attack].groupby("ep").agg(tech=("attack_technique", "first"), start=("event_no", "min"),
                                           end=("event_no", "max"), n=("event_no", "size")).reset_index()
    episodes = [{"id": int(r.ep), "tech": r.tech, "start": int(r.start), "end": int(r.end), "n": int(r.n),
                 "mitre": describe(r.tech)} for r in eps.itertuples()]
    return {"composite_notice": "This is a replay of recorded events. Normal and attack events come from different AWS environments and were interleaved for demonstration. It is not a live AWS monitor and not a measurement.",
            "events": records(ev), "episodes": episodes, "thresholds": {"if1": thr["if@1%"], "if5": thr["if@5%"], "ae1": thr["ae@1%"], "ae5": thr["ae@5%"]}}


def _roc(y, s):
    fpr, tpr, _ = roc_curve(y, s)
    grid = np.linspace(0, 1, 101)
    return {"fpr": grid.tolist(), "tpr": np.interp(grid, fpr, tpr).tolist(), "auc": float(roc_auc_score(y, s))}


def _hist(s, y, bins=36):
    x = np.log10(np.clip(s, 1e-9, None))
    edges = np.linspace(np.percentile(x, 0.5), np.percentile(x, 99.5), bins + 1)
    n, _ = np.histogram(x[~y], edges)
    a, _ = np.histogram(x[y], edges)
    return {"edges": edges.tolist(), "normal": (n / max(n.sum(), 1)).tolist(), "attack": (a / max(a.sum(), 1)).tolist()}


@lru_cache
def _evidence() -> dict:
    r = results()
    s = pd.read_parquet(ROOT / "data" / "processed" / "scored_test.parquet", columns=["label", "score_if", "score_ae"])
    y = (s.label == "attack").to_numpy()
    gi = json.loads((REPORTS / "global_importance.json").read_text())
    return {
        "results": r,
        "roc": {"Isolation Forest": _roc(y, s.score_if.to_numpy()), "Autoencoder": _roc(y, s.score_ae.to_numpy())},
        "score_hist": {"Isolation Forest": _hist(s.score_if.to_numpy(), y), "Autoencoder": _hist(s.score_ae.to_numpy(), y)},
        "per_technique": {"1%": records(csv("per_technique_1pct.csv")), "5%": records(csv("per_technique_5pct.csv"))},
        "leave_one_source_out": records(csv("leave_one_source_out.csv")),
        "explain_summary": records(csv("explain_check_summary.csv")),
        "explain_by_technique": records(csv("explain_check_by_technique.csv")),
        "global_importance": gi,
        "mitre": {t["technique"]: describe(t["technique"]) for t in records(csv("per_technique_5pct.csv"))},
    }


@app.get("/api/evidence")
def evidence():
    return _evidence()


@app.get("/api/samples")
def samples():
    return [{"id": k, "title": v[0]} for k, v in SAMPLES.items()]


def _run_upload(text: str, name: str, detector: str, budget: float):
    if detector not in ("Autoencoder", "Isolation Forest"):
        raise HTTPException(422, "Unknown detector.")
    if budget not in (0.01, 0.05):
        raise HTTPException(422, "Budget must be 0.01 or 0.05.")
    try:
        ev = parse_text(text, name=name)
        out, sm, det = score_upload(ev, detector, budget, RULES, return_details=True)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except Exception:
        raise HTTPException(422, "Could not read that file as a CloudTrail export (JSON, JSONL, a {\"Records\": [...]} file or an array).")
    out = out.reset_index(drop=True) if False else out
    flagged = out[out.alert | (out.sigma_rules != "")]
    alerts = []
    for idx, row in flagged.head(300).iterrows():
        alerts.append({"id": int(idx), "time": str(row.event_time), "user": row.user, "name": row.event_name,
                       "source": row.event_source, "region": row.region, "ip": row.source_ip, "result": row.result,
                       "ratio": float(row.ratio_to_threshold), "alert": bool(row.alert), "sigma": row.sigma_rules,
                       "reason": row.reason, "features": det.get(idx, [])})
    ser = out.sort_values("event_time")
    step = max(1, len(ser) // 1200)
    series = [{"t": str(r.event_time), "ratio": float(r.ratio_to_threshold), "alert": bool(r.alert), "name": r.event_name}
              for r in ser.iloc[::step].itertuples()]
    share = {}
    for feats in det.values():
        for f in feats:
            share[f["feature"]] = share.get(f["feature"], 0.0) + f["share"]
    tot = sum(share.values()) or 1.0
    importance = sorted(({"feature": k, "share": v / tot} for k, v in share.items()), key=lambda z: -z["share"])
    stats = {"top_events": [{"name": k, "count": int(v)} for k, v in ev.event_name.value_counts().head(8).items()],
             "top_services": [{"name": k, "count": int(v)} for k, v in ev.event_source.value_counts().head(6).items()],
             "failed": int((ev.result != "success").sum()) if "result" in ev else 0,
             "users": int(ev.user.nunique()), "first": str(ev.event_time.min()), "last": str(ev.event_time.max())}
    return {"file": name, "detector": detector, "budget": budget, "summary": sm, "alerts": alerts,
            "series": series, "importance": importance, "stats": stats}


@app.post("/api/upload")
def upload(file: UploadFile = File(...), detector: str = Form("Autoencoder"), budget: float = Form(0.05)):
    name = (file.filename or "upload").rsplit("/", 1)[-1][:120]
    if not name.lower().endswith((".json", ".jsonl", ".txt")):
        raise HTTPException(415, "Please upload a .json, .jsonl or .txt CloudTrail export.")
    raw = file.file.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 60 MB.")
    if not raw.strip():
        raise HTTPException(422, "The file is empty.")
    return _run_upload(raw.decode("utf-8", errors="replace"), name, detector, budget)


@app.post("/api/upload/sample/{sample_id}")
def upload_sample(sample_id: str, detector: str = Form("Autoencoder"), budget: float = Form(0.05)):
    if sample_id not in SAMPLES:
        raise HTTPException(404, "Unknown sample.")
    title, path = SAMPLES[sample_id]
    return _run_upload(path.read_text(), path.name, detector, budget)


@app.get("/api/limits")
def limits():
    return {"limits": [
        {"title": "Narrow normal-data coverage", "body": "Public sets label attacks only. The normal logs are a few small sources with about 25 distinct API calls; real accounts are far busier. Normal activity is assumed, not verified."},
        {"title": "Normal and attack data come from different environments", "body": "A detector can score 'different environment' as 'attack'. A rarity-only control reaches 0.976 AUC on cross-environment attacks, so those numbers mostly reflect environment differences. The clean same-environment subset is lower and rests on few episodes."},
        {"title": "SHAP explanations are validated only against simple baselines", "body": "Against a pre-registered feature map the explanations beat random (about 0.36) but a z-score baseline and a reconstruction-error baseline did as well or better."},
        {"title": "Models do not transfer between environments", "body": "Leave-one-source-out shows far more false alarms on an unseen environment than the alert budget. That is why the upload tool learns from the user's own file."},
        {"title": "Few episodes per technique", "body": "Several techniques have one to three attack episodes, so per-technique results are indicative only."},
        {"title": "Threshold calibration did not transfer cleanly", "body": "Thresholds set on the validation split did not give the intended alert rate on test. Both calibrations are reported."}],
        "demonstrates": ["An autoencoder trained on normal events only separates same-environment attacks well (ROC-AUC 0.98 vs 0.93 for Isolation Forest and 0.79 for a rarity-only control).",
                         "Alerts can be given short plain-English reasons derived from SHAP and reconstruction error.",
                         "Rule-based Sigma detection alone is almost silent on this data."],
        "does_not_establish": ["That these results hold on a real production AWS account.",
                               "That SHAP explanations are better than simple baselines.",
                               "That one trained model can be moved between AWS environments without recalibration."],
        "future": ["Collect labelled normal activity from several real accounts.", "Test explanation quality with analysts.",
                   "Evaluate per-environment calibration on long, real logs."]}
