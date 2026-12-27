"""Build the replay timeline used by the dashboard.

The normal activity is held-out TEST normal data; attack episodes are inserted at
evenly spaced points. The result is a *composite* (labelled as such in the app).
"""
import joblib
import numpy as np
import pandas as pd

from .engine import importances, reasons
from .features import FEATURES

SEED = 7
N_NORMAL = 1200
PER_TECH = 30


def main():
    d = pd.read_parquet("data/processed/scored_test.parquet").reset_index(drop=True)
    m = joblib.load("models/detectors.joblib")
    rng = np.random.default_rng(SEED)

    norm = d[d.label == "normal"]
    norm = norm.loc[np.sort(rng.choice(norm.index, min(N_NORMAL, len(norm)), replace=False))]
    att = d[d.label == "attack"]
    episodes = []
    for tech, g in att.groupby("attack_technique"):
        episodes.append(g.sort_values("event_time").head(PER_TECH))
    rng.shuffle(episodes)

    stream = []
    cuts = np.linspace(0, len(norm), len(episodes) + 2)[1:-1].astype(int)
    prev = 0
    for ep, cut in zip(episodes, cuts):
        stream.append(norm.iloc[prev:cut]); stream.append(ep); prev = cut
    stream.append(norm.iloc[prev:])
    r = pd.concat(stream).reset_index(drop=True)
    r["event_no"] = np.arange(1, len(r) + 1)
    r["replay_time"] = pd.Timestamp("2026-01-01 09:00", tz="UTC") + pd.to_timedelta(r.event_no * 20, unit="s")

    X = r[[f"x_{c}" for c in FEATURES]].rename(columns=lambda c: c[2:])
    for det, key in [("Isolation Forest", "if"), ("Autoencoder", "ae")]:
        flag = r[f"{key}_alert_5%"].to_numpy()
        txt = pd.Series("", index=r.index)
        idx = r.index[flag]
        imp = importances(X.loc[idx], m["iforest"], m["ae"], det)
        txt.loc[idx] = reasons(X.loc[idx], r.loc[idx, "event_name"], imp)
        r[f"reason_{key}"] = txt
    r["is_attack"] = r.label == "attack"
    keep = ["event_no", "replay_time", "event_name", "event_source", "region", "result", "user_key",
            "is_attack", "attack_technique", "score_if", "score_ae", "sigma_alert",
            "if_alert_1%", "if_alert_5%", "ae_alert_1%", "ae_alert_5%", "reason_if", "reason_ae"]
    r[keep].to_parquet("data/processed/replay.parquet", index=False)
    print(len(r), "replay events;", int(r.is_attack.sum()), "attack events in", len(episodes), "episodes")
    print("AE 5% alerts", int(r["ae_alert_5%"].sum()), " IF 5% alerts", int(r["if_alert_5%"].sum()),
          " Sigma", int(r.sigma_alert.sum()))


if __name__ == "__main__":
    main()
