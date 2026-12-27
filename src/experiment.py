"""Train the detectors and run the whole evaluation.

Protocol
--------
* Normal events: per normal source (file / day-range), the first 60% in time
  trains the detectors, the next 15% sets alert thresholds (validation), the last
  25% measures false alarms (test). Attack events are never seen in training.
* Alert budget = alerts per 10,000 NORMAL test events (the normal data is stitched
  from separate sources, so "alerts per day" would be fiction).
* Sigma baseline is a fixed rule set, so it has one operating point; ML
  detectors are also reported at the budget Sigma happens to use.
"""
from __future__ import annotations

import json
import time
from math import comb
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.neural_network import MLPRegressor

from .detectors import AE, STD_FLOOR
from .expected import EXPECTED, MIN_EVENTS
from .features import FEATURES, add_rarity, base_features, rarity_table
from .sigma_baseline import SigmaBaseline

SEED = 0
BUDGETS = [0.01, 0.05]  # fraction of normal test events that may alert
OUT = Path("reports")
MODELS = Path("models")


def load_and_split(path="data/processed/events_labelled.parquet"):
    lab = pd.read_parquet(path)
    df, f = base_features(lab)
    df["split"] = "none"
    norm = df.label == "normal"
    for _, idx in df[norm].groupby("source_file").groups.items():
        idx = sorted(idx)  # already chronological
        n = len(idx)
        a, b = int(n * 0.60), int(n * 0.75)
        df.loc[idx[:a], "split"] = "train"
        df.loc[idx[a:b], "split"] = "val"
        df.loc[idx[b:], "split"] = "test"
    df.loc[df.label == "attack", "split"] = "test"
    return df, f


def threshold(val_scores, budget):
    return float(np.quantile(val_scores, 1 - budget))


def recall_table(df, alerts: dict[str, np.ndarray]):
    att = df[df.label == "attack"]
    rows = []
    for tech, g in att.groupby("attack_technique"):
        row = {"technique": tech, "events": len(g),
               "episodes": g.groupby("source_file").ngroups}
        for name, a in alerts.items():
            hit = a[g.index]
            row[f"{name}_event_recall"] = float(hit.mean())
            ep = pd.Series(hit, index=g.index).groupby(g.source_file).any()
            row[f"{name}_episode_recall"] = float(ep.mean())
        rows.append(row)
    return pd.DataFrame(rows).sort_values("events", ascending=False)


def random_hit_expectation(m: int, F: int = len(FEATURES), k: int = 3) -> float:
    return 1 - comb(F - m, k) / comb(F, k)


def topk(scores_row, k=3):
    return np.argsort(-scores_row)[:k]


def explanation_check(df, X, X_train, iforest, ae, scores, thr, rng):
    """Do the top-3 explanation features hit the a-priori expected features?"""
    tech = df.attack_technique
    idx_all = df.index[(df.label == "attack") & tech.isin(EXPECTED)]
    sample = []
    for t, g in df.loc[idx_all].groupby("attack_technique"):
        take = min(len(g), 15)
        sample += list(rng.choice(g.index.to_numpy(), take, replace=False))
    sample = np.array(sorted(sample))
    Xs = X.loc[sample].to_numpy()

    # explanations for every sampled event (alerted or not; filtered below)
    t0 = time.time()
    shap_if = -shap.TreeExplainer(iforest).shap_values(Xs)       # + = pushes toward anomalous
    mu = X_train.mean(0).to_numpy()
    sd = np.maximum(X_train.std(0).to_numpy(), STD_FLOOR)
    z_if = np.abs((Xs - mu) / sd)                                  # model-free baseline
    err_ae = ae.errors(Xs)                                         # AE native explanation
    bg = shap.sample(X_train.to_numpy(), 40, random_state=SEED)
    kexp = shap.KernelExplainer(lambda a: ae.score(a), bg)
    shap_ae = kexp.shap_values(Xs, nsamples=250, silent=True)
    print(f"  explanations computed in {time.time() - t0:.0f}s for {len(sample)} events")

    methods = {
        "IF + SHAP": (shap_if, "iforest"),
        "IF + z-score baseline": (z_if, "iforest"),
        "AE + KernelSHAP": (shap_ae, "ae"),
        "AE + reconstruction error": (err_ae, "ae"),
    }
    rows = []
    for mname, (S, model) in methods.items():
        for i, ev in enumerate(sample):
            if not scores[f"{model}_alert"][ev]:
                continue  # only explain events the detector actually alerted on
            t = tech[ev]
            exp = {FEATURES.index(f) for f in EXPECTED[t]}
            top = topk(S[i])
            hit = len(exp & set(top)) > 0
            rows.append({"method": mname, "technique": t, "hit": hit,
                         "prec3": len(exp & set(top)) / 3,
                         "random_hit": random_hit_expectation(len(exp))})
    res = pd.DataFrame(rows)
    # techniques with too few alerted events are reported but excluded from the headline
    cnt = res.groupby(["method", "technique"]).size().rename("n").reset_index()
    res = res.merge(cnt, on=["method", "technique"])
    return res, sample


def op_flags(score, val, test_norm, budget):
    """Two ways to pick a threshold for 'budget' false alarms per normal event.
    roc  : quantile of TEST normal scores (standard recall-at-fixed-FPR; the FPR is exact)
    val  : quantile of VALIDATION normal scores (what a deployed system would do;
           the realized test false-alarm rate can differ - it is reported)."""
    t_roc = float(np.quantile(score[test_norm], 1 - budget))
    t_val = float(np.quantile(score[val], 1 - budget))
    return t_roc, t_val


def main():
    OUT.mkdir(exist_ok=True)
    MODELS.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEED)
    df, f = load_and_split()
    print(f"events {len(df):,}; split: {df.split.value_counts().to_dict()}")

    tr = df.split == "train"
    counts, n = rarity_table(df.loc[tr, "event_name"])
    X = add_rarity(f, df["event_name"], counts, n)
    Xtr = X[tr]

    iforest = IsolationForest(n_estimators=300, max_samples=256, random_state=SEED).fit(Xtr)
    ae = AE().fit(Xtr)

    sb = SigmaBaseline("data/raw/invictus/SigmaHQ AWS")
    sigma_alert = sb.alerts(df)
    s_if = -iforest.score_samples(X)
    s_ae = ae.score(X.to_numpy())
    s_rare = X["event_rarity"].to_numpy()          # control: unseen-call-name shortcut only

    val = (df.split == "val").to_numpy()
    test_norm = ((df.split == "test") & (df.label == "normal")).to_numpy()
    attack = (df.label == "attack").to_numpy()
    evalmask = test_norm | attack
    vocab = set(counts)
    in_vocab = df["event_name"].isin(vocab).to_numpy()
    # Attacks that live in the SAME file/environment as normal data are the clean test:
    # no environment difference can help the detector. All other attacks come from
    # different labs than the normal data, so "looks like another environment" helps it.
    same_env = (attack & df["source_file"].str.contains(
        "abnormally_high|create_acl|delete_acl|kms_key").to_numpy())
    cross_env = attack & ~same_env

    srcn = df["source_file"].str.extract(r"(abnormally_high|create_acl|delete_acl|kms_key)")[0]
    results = {"n_train": int(tr.sum()), "n_val": int(val.sum()), "n_test_normal": int(test_norm.sum()),
               "n_attack": int(attack.sum()), "train_vocab_size": len(vocab),
               "attack_events_in_vocab": int((attack & in_vocab).sum()),
               "attack_events_same_env": int(same_env.sum()), "attack_events_cross_env": int(cross_env.sum()),
               "sigma_rules_supported": len(sb.supported), "sigma_rules_unsupported": len(sb.unsupported),
               "sigma_test_normal_alert_rate": float(sigma_alert[test_norm].mean()),
               "sigma_attack_event_recall": float(sigma_alert[attack].mean()),
               "auc": {}, "operating_points": {}}

    scorers = {"Isolation Forest": s_if, "Autoencoder": s_ae, "Rarity-only control": s_rare}
    subsets = {"all attacks": attack, "same-environment attacks (clean test)": same_env,
               "cross-environment attacks (confounded)": cross_env,
               "attacks using calls seen in normal": attack & in_vocab,
               "attacks using unseen calls": attack & ~in_vocab}
    for sname, smask in subsets.items():
        m = test_norm | smask
        y = smask[m].astype(int)
        results["auc"][sname] = {k: {"roc_auc": float(roc_auc_score(y, s[m])),
                                     "pr_auc": float(average_precision_score(y, s[m]))}
                                 for k, s in scorers.items()}

    tables, thr = {}, {}
    for budget in BUDGETS:
        bname = f"{int(budget * 100)}%"
        a = {}
        row = {"budget": budget}
        for key, s in [("if", s_if), ("ae", s_ae), ("rare", s_rare)]:
            t_roc, t_val = op_flags(s, val, test_norm, budget)
            thr[f"{key}@{bname}"] = t_val
            a[key] = s >= t_roc
            va = s > t_val
            row[f"{key}_recall_all"] = float(a[key][attack].mean())
            row[f"{key}_recall_same_env"] = float(a[key][same_env].mean())
            row[f"{key}_recall_cross_env"] = float(a[key][cross_env].mean())
            row[f"{key}_recall_seen_calls"] = float(a[key][attack & in_vocab].mean())
            row[f"{key}_recall_unseen_calls"] = float(a[key][attack & ~in_vocab].mean())
            row[f"{key}_val_calibrated_test_alert_rate"] = float(va[test_norm].mean())
            row[f"{key}_val_calibrated_recall_all"] = float(va[attack].mean())
        tables[bname] = a
        results["operating_points"][bname] = row

    for bname, a in tables.items():
        t = recall_table(df, {"if": a["if"], "ae": a["ae"], "rare": a["rare"], "sigma": sigma_alert})
        t.to_csv(OUT / f"per_technique_{bname.replace('%', 'pct')}.csv", index=False)
    clean = recall_table(df[same_env | ~attack], {"if": tables["5%"]["if"], "ae": tables["5%"]["ae"],
                         "sigma": sigma_alert}) if False else None
    fire = sb.fire(df)
    fired = fire[attack].groupby(df.loc[attack, "attack_technique"]).sum()
    fired.loc[:, (fired > 0).any()].to_csv(OUT / "sigma_rule_hits_by_technique.csv")
    fp = fire[test_norm].sum()
    results["sigma_false_alarms_by_rule"] = {k: int(v) for k, v in fp[fp > 0].items()}

    scores = {"iforest_alert": tables["5%"]["if"], "ae_alert": tables["5%"]["ae"]}
    exp_res, sample = explanation_check(df, X, Xtr, iforest, ae, scores, thr, rng)
    exp_res.to_csv(OUT / "explain_check_raw.csv", index=False)
    ok = exp_res[exp_res.n >= MIN_EVENTS]
    summ = (ok.groupby("method").agg(events=("hit", "size"), techniques=("technique", "nunique"),
                                      hit_rate=("hit", "mean"), random_hit_rate=("random_hit", "mean"),
                                      prec3=("prec3", "mean")).reset_index())
    summ.to_csv(OUT / "explain_check_summary.csv", index=False)
    (ok.groupby(["method", "technique"]).agg(events=("hit", "size"), hit_rate=("hit", "mean"),
                                             random_hit_rate=("random_hit", "mean")).reset_index()
       .to_csv(OUT / "explain_check_by_technique.csv", index=False))
    results["explain_summary"] = summ.to_dict("records")

    joblib.dump({"iforest": iforest, "ae": ae, "rarity_counts": counts, "rarity_n": n,
                 "features": FEATURES, "thresholds": thr, "budgets": BUDGETS}, MODELS / "detectors.joblib")
    keep = df[["event_time", "event_name", "event_source", "region", "result", "label", "attack_technique",
               "label_confidence", "split", "collection"]].copy()
    keep["user_key"] = df["user"].map(lambda x: __import__("hashlib").sha1(str(x).encode()).hexdigest()[:8])
    keep["score_if"], keep["score_ae"], keep["sigma_alert"], keep["in_vocab"] = s_if, s_ae, sigma_alert, in_vocab
    for bname, a in tables.items():
        keep[f"if_alert_{bname}"], keep[f"ae_alert_{bname}"] = a["if"], a["ae"]
    keep = pd.concat([keep, X.add_prefix("x_")], axis=1)
    keep[keep.split == "test"].to_parquet("data/processed/scored_test.parquet", index=False)
    (OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
    print(json.dumps(results["auc"], indent=1))
    print(json.dumps(results["operating_points"], indent=1))
    print(summ.to_string(index=False))


if __name__ == "__main__":
    main()
