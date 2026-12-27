"""Global feature importance from the saved models on the held-out test set. Writes reports/global_importance.json.
Run once:  python -m backend.precompute"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap

from src.features import FEATURES

ROOT = Path(__file__).resolve().parent.parent


def main():
    d = joblib.load(ROOT / "models" / "detectors.joblib")
    s = pd.read_parquet(ROOT / "data" / "processed" / "scored_test.parquet")
    X = s[["x_" + f for f in FEATURES]].rename(columns=lambda c: c[2:])
    att = s.label == "attack"
    rng = np.random.default_rng(0)
    idx = rng.choice(np.where(att)[0], size=min(1200, int(att.sum())), replace=False)
    Xa = X.iloc[idx].to_numpy()
    if_imp = np.clip(-shap.TreeExplainer(d["iforest"]).shap_values(Xa), 0, None).mean(0)
    ae_imp = d["ae"].errors(Xa).mean(0)
    ae_norm = d["ae"].errors(X[~att].iloc[:1200].to_numpy()).mean(0)
    out = {"features": FEATURES,
           "iforest_shap_attack": (if_imp / if_imp.sum()).tolist(),
           "ae_error_attack": (ae_imp / ae_imp.sum()).tolist(),
           "ae_error_normal": (ae_norm / ae_norm.sum()).tolist(),
           "note": "Mean positive SHAP (Isolation Forest) and mean per-feature reconstruction error (autoencoder) over a random sample of 1,200 test attack events (normal: 1,200 test normal events); each normalised to sum to 1."}
    (ROOT / "reports" / "global_importance.json").write_text(json.dumps(out))
    print("ok")


if __name__ == "__main__":
    main()
