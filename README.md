# Explainable Cloud Log Anomaly Detection (CloudTrail)

Weeks 1-2 of the 14-week plan: data collection, parsing, dataset audit.

## Run

```bash
pip install pandas pyarrow tabulate pytest
# raw data (not committed): clone Invictus and download Splunk files into data/raw/
git clone --depth 1 https://github.com/invictus-ir/Sigma-AWS data/raw/invictus
python -I src/parse_cloudtrail.py      # -> data/interim/events.parquet
python -I src/audit_dataset.py         # -> reports/dataset_audit.md
python -m pytest -q tests
```

## Layout

- `src/parse_cloudtrail.py` - JSONL / `Records` / array CloudTrail -> one row per event
- `src/audit_dataset.py` - counts, time spans, technique coverage, leakage check
- `tests/test_parser.py` - parser tests (includes the filename-timestamp regression)
- `reports/dataset_audit.md` - audit output

## Licences (checked 5 Dec 2026)

- Invictus IR Sigma-AWS: MIT
- Splunk attack_data: Apache 2.0

## Data after Weeks 1-2 (rebuilt 5 Dec 2026)

58 Splunk AWS CloudTrail files + Invictus Stratus logs -> 46,074 parsed events ->
31,800 after de-duplication (by CloudTrail eventID, trusted only where unique in-file).

| Label | Events | Notes |
| --- | --- | --- |
| attack | 8,086 | 29 ATT&CK techniques + 1 behavioural spike day + Stratus (no technique ID) |
| normal | 18,275 | 47 users, 72 event names; ASSUMED background (see below) |
| unlabelled | 5,439 | excluded from training and scoring |

## Honest limits (what a mentor may ask, and the answer)

1. **Normal data is assumed, not verified.** It comes from background calls in files
   whose attack is a specific API call, and from the pre-spike days of one synthetic file.
   `label_confidence` marks each row (`curated`/`rule`/`marker`/`assumed`). Plan: report results
   with and without assumed-normal rows as a sensitivity check.
2. **Per-folder Splunk labels become event labels by explicit rules** (`src/labels.py: RULES`).
   Ambiguous files (e.g. excessive-list) are left unlabelled rather than guessed.
3. **Leakage is real:** 100% of account IDs and 98% of user-agent strings occur in one
   collection only. `labels.mask()` pseudonymises users, collapses user agents to a family
   (hiding the Stratus tag), coarsens IPs and drops account/ARN/key fields.
4. **Two Splunk files are search-result exports without timestamps** and are skipped.
5. **Normal data is not one continuous timeline.** It is stitched from separate sources, so the
   evaluation timeline is a composite with attacks injected (built in Weeks 3-4).

## Bugs caught while building

- Technique regex read timestamps in Invictus filenames (`...T1145Z`) as technique IDs.
- First de-duplication key was too coarse and deleted legitimate repeated calls; the two ACL
  files ARE exact copies (all 13,274 eventIDs shared), but the synthetic file reuses 7 IDs
  across 8,100 different events, so eventID is only trusted when unique within a file.

## Run it

```bash
pip install -r requirements.txt
streamlit run app/app.py            # http://localhost:8501
python -m pytest -q                 # 26 tests
# or: docker build -t ct-anomaly . && docker run -p 8501:8501 ct-anomaly
```

Re-create results from scratch (needs `data/raw`): `python -I src/labels.py`, then
`python -m src.experiment`, `python -m src.loso`, `python -m src.make_replay`.

## Results (test: 4,570 normal events, 8,086 attack events; no attack seen in training)

| ROC-AUC | Isolation Forest | Autoencoder | Rarity-only control |
| --- | --- | --- | --- |
| all attacks | 0.950 | 0.990 | 0.889 |
| same-environment attacks (cleanest) | 0.931 | 0.981 | 0.790 |
| cross-environment attacks (confounded) | 0.966 | 0.999 | 0.976 |
| attacks using calls seen in normal | 0.915 | 0.976 | 0.726 |

- Recall at a 1% false-alarm budget (threshold from test-normal): AE 94.7%, IF 6.3%, rarity 62.4%;
  same-environment: AE 89.8%, IF 0.2%, rarity 32.3%.
- Thresholds calibrated on the validation split did NOT transfer (AE alerted on ~0% of test normal at a 1% budget).
- Sigma baseline (20/29 rules runnable): ~0 false alarms, 0.26% attack-event recall.
- Leave-one-source-out: models trained on other environments raise far more false alarms than the budget.
- Explanations (top-3 hit vs pre-registered expectations in `src/expected.py`): IF+SHAP 0.72, AE+KernelSHAP 0.58,
  random ~0.36, but z-score (0.77) and reconstruction-error (0.66) baselines match or beat SHAP.
- Per-technique results rest on 1-3 episodes each: indicative only.

## Disclosures
KernelSHAP uses nsamples=250 with a 40-sample background (speed). The technique-to-expected-features map was
fixed before results were seen. The app's replay is a composite stream for demonstration, not a measurement.
