"""CloudTrail Anomaly Lab - Streamlit front end.

Pages: Overview, Live replay, Upload your logs, Evidence, Limits.
Run:  streamlit run app/app.py
"""
import json
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.engine import MAX_EVENTS, MIN_EVENTS, score_upload  # noqa: E402
from src.parse_cloudtrail import parse_text  # noqa: E402

RULES = str(ROOT / "app" / "rules")
REPORTS = ROOT / "reports"
MAX_MB = 60
ACCENT, WARN, BAD, OK, MUTED = "#38BDF8", "#FBBF24", "#F87171", "#34D399", "#8FA3C0"

st.set_page_config(page_title="CloudTrail Anomaly Lab", page_icon="🛰️", layout="wide")

st.markdown(f"""
<style>
.block-container {{padding-top:2rem; max-width:1250px;}}
h1,h2,h3 {{letter-spacing:-0.02em;}}
.hero {{padding:28px 32px; border-radius:18px; border:1px solid #1E2B47;
  background:radial-gradient(1200px 300px at 0% 0%, #12304F 0%, #0F1A30 60%);}}
.hero h1 {{margin:0 0 6px 0; font-size:2.2rem;}}
.hero p {{color:{MUTED}; margin:0; font-size:1.05rem;}}
.card {{padding:16px 18px; border-radius:14px; background:#111B30; border:1px solid #1E2B47; height:100%;}}
.card .k {{color:{MUTED}; font-size:.78rem; text-transform:uppercase; letter-spacing:.08em;}}
.card .v {{font-size:1.9rem; font-weight:700; margin-top:2px;}}
.card .s {{color:{MUTED}; font-size:.85rem; margin-top:2px;}}
.alert {{padding:10px 14px; margin:6px 0; border-radius:10px; background:#111B30;
  border-left:4px solid {BAD}; font-size:.92rem;}}
.alert.hit {{border-left-color:{OK};}}
.alert .meta {{color:{MUTED}; font-size:.8rem;}}
.pill {{display:inline-block; padding:2px 9px; border-radius:99px; font-size:.75rem;
  background:#1B2A4A; color:{ACCENT}; margin-right:6px;}}
.warnbox {{padding:14px 16px; border-radius:12px; background:#2A2410; border:1px solid #5A4A14;}}

@keyframes pulse {{0%{{box-shadow:0 0 0 0 rgba(248,113,113,.55);}} 70%{{box-shadow:0 0 0 10px rgba(248,113,113,0);}} 100%{{box-shadow:0 0 0 0 rgba(248,113,113,0);}}}}
@keyframes drift {{0%{{background-position:0% 50%;}} 50%{{background-position:100% 50%;}} 100%{{background-position:0% 50%;}}}}
@keyframes blink {{0%,100%{{opacity:1;}} 50%{{opacity:.25;}}}}
@keyframes slidein {{from{{transform:translateY(-8px);opacity:0;}} to{{transform:none;opacity:1;}}}}
.alert.new {{animation:pulse 1.6s infinite, slidein .4s ease-out;}}
.live-head {{font-weight:800; letter-spacing:.18em; font-size:1.15rem; margin-bottom:10px;}}
.live-head .sub {{color:{MUTED}; font-weight:400; letter-spacing:.02em; font-size:.85rem; margin-left:10px;}}
.live-head .dot {{display:inline-block; width:11px; height:11px; border-radius:50%; background:{BAD}; margin-right:8px; animation:blink 1.2s infinite;}}
.card {{transition:transform .2s, border-color .2s;}} .card:hover {{transform:translateY(-3px); border-color:{ACCENT};}}
.hero {{background:linear-gradient(120deg,#0B2A4A,#1B1450,#0B3B3F,#0B2A4A); background-size:300% 300%; animation:drift 14s ease infinite; position:relative; overflow:hidden;}}
.hero h1 {{font-size:2.8rem; background:linear-gradient(90deg,#7DD3FC,#A78BFA,#34D399); -webkit-background-clip:text; -webkit-text-fill-color:transparent;}}
.chips span {{display:inline-block; margin:10px 8px 0 0; padding:5px 12px; border-radius:99px; background:rgba(56,189,248,.12); border:1px solid rgba(56,189,248,.35); font-size:.8rem;}}
</style>""", unsafe_allow_html=True)


def card(k, v, s=""):
    return f'<div class="card"><div class="k">{k}</div><div class="v">{v}</div><div class="s">{s}</div></div>'


@st.cache_data
def load_replay():
    return pd.read_parquet(ROOT / "data" / "processed" / "replay.parquet")


@st.cache_data
def load_results():
    return json.loads((REPORTS / "results.json").read_text())


@st.cache_data
def csv(name):
    return pd.read_csv(REPORTS / name)


def plotly_dark(fig, h=380):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      height=h, margin=dict(l=10, r=10, t=40, b=10), legend_title_text="")
    return fig


page = st.sidebar.radio("Navigate", ["Overview", "Live replay", "Upload your logs", "Evidence", "Limits"],
                        label_visibility="collapsed")
st.sidebar.markdown("---")
st.sidebar.caption("Explainable anomaly detection for AWS CloudTrail.\n\nIsolation Forest · Autoencoder · Sigma baseline.")

# ---------------------------------------------------------------- Overview
if page == "Overview":
    R = load_results()
    st.markdown('<div class="hero"><h1>🛰️ CloudTrail Anomaly Lab</h1>'
                '<p>Flags unusual AWS activity and says <b>why</b> in plain English. '
                'Tested honestly against real attack logs, with the weaknesses shown.</p>'
                '<div class="chips"><span>🌲 Isolation Forest</span><span>🧠 Autoencoder</span><span>🔍 SHAP explanations</span>'
                '<span>📜 Sigma rules</span><span>⚔️ MITRE ATT&amp;CK</span></div></div>', unsafe_allow_html=True)
    st.write("")
    auc = R["auc"]["same-environment attacks (clean test)"]
    c = st.columns(4)
    c[0].markdown(card("Autoencoder AUC", f'{auc["Autoencoder"]["roc_auc"]:.2f}', "attacks from the same environment"), unsafe_allow_html=True)
    c[1].markdown(card("Isolation Forest AUC", f'{auc["Isolation Forest"]["roc_auc"]:.2f}', "same test"), unsafe_allow_html=True)
    c[2].markdown(card("Rarity-only control", f'{auc["Rarity-only control"]["roc_auc"]:.2f}', "a dumb baseline the models must beat"), unsafe_allow_html=True)
    c[3].markdown(card("Sigma false alarms", f'{R["sigma_test_normal_alert_rate"]:.1%}', f'but catches only {R["sigma_attack_event_recall"]:.1%} of attack events'), unsafe_allow_html=True)
    st.write("")
    a, b = st.columns(2)
    with a:
        st.subheader("How it works")
        st.markdown("""
1. **Parse** CloudTrail JSON into one row per API call.
2. **Features**: 29 numbers per event (failed?, read vs write, burst of calls, rarity of the call...).
3. **Detectors**: Isolation Forest and an Autoencoder learn what *normal* looks like; the odder an event, the higher its score.
4. **Explain**: SHAP picks the features that pushed the score up and the app turns them into a sentence.
5. **Compare** against a Sigma rule baseline and a rarity-only control.
""")
    with b:
        st.subheader("Where to go")
        st.markdown("""
- **Live replay**: watch a 1,641-event stream with 31 injected attack episodes.
- **Upload your logs**: run it on your own CloudTrail file (processed in memory only).
- **Evidence**: every number, including the controls that cut our results down.
- **Limits**: what this does *not* prove. Read this before quoting any score.
""")

# ---------------------------------------------------------------- Replay
elif page == "Live replay":
    import time
    st.markdown('<div class="live-head"><span class="dot"></span> THREAT MONITOR <span class="sub">replay of a composite stream</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="warnbox">⚠️ This stream is a <b>composite</b>: normal events and attack episodes come from '
                'different AWS environments and were interleaved for demonstration. It shows how alerts look; '
                'it is not a measurement. Measurements are on the Evidence page.</div>', unsafe_allow_html=True)
    d = load_replay()
    c1, c2, c3 = st.columns([1, 1, 2])
    det = c1.selectbox("Detector", ["Autoencoder", "Isolation Forest", "Sigma rules"])
    bud = c2.selectbox("Alert budget", ["1%", "5%"], help="Share of normal events allowed to alert (set on held-out normal data).")
    reveal = c3.toggle("Reveal ground truth (mark real attack events)", value=False)
    if det == "Sigma rules":
        flag, reason = d["sigma_alert"], pd.Series("Matched a Sigma detection rule.", index=d.index)
    elif det == "Autoencoder":
        flag, reason = d[f"ae_alert_{bud}"], d["reason_ae"]
    else:
        flag, reason = d[f"if_alert_{bud}"], d["reason_if"]
    d = d.assign(flag=flag.values, reason=reason.values)
    d["ep"] = (d.is_attack != d.is_attack.shift()).cumsum().where(d.is_attack)

    tab_live, tab_story = st.tabs(["🔴 Live stream", "🎬 Attack stories"])

    def draw(pos, key):
        seen = d.iloc[:pos]
        recent = seen.iloc[-60:]
        threat = float(min(100, recent.flag.mean() * 100 * 2.2)) if len(recent) else 0.0
        tp = int((seen.flag & seen.is_attack).sum())
        fp = int((seen.flag & ~seen.is_attack).sum())
        n_att = int(seen.is_attack.sum())
        top = st.columns([1.1, 2.2])
        g = go.Figure(go.Indicator(mode="gauge+number", value=threat, number={"suffix": "", "font": {"size": 44}},
                                   title={"text": "THREAT LEVEL (last 60 events)"},
                                   gauge={"axis": {"range": [0, 100]}, "bar": {"color": BAD if threat > 60 else (WARN if threat > 25 else OK)},
                                          "bgcolor": "#111B30", "borderwidth": 0,
                                          "steps": [{"range": [0, 25], "color": "#10261F"}, {"range": [25, 60], "color": "#2A2410"}, {"range": [60, 100], "color": "#2D1417"}]}))
        top[0].plotly_chart(plotly_dark(g, 250), width="stretch", key=f"g{key}")
        with top[1]:
            m = st.columns(4)
            m[0].markdown(card("Events seen", f"{pos:,}"), unsafe_allow_html=True)
            m[1].markdown(card("Alerts", f"{int(seen.flag.sum()):,}"), unsafe_allow_html=True)
            if reveal:
                m[2].markdown(card("Attack caught", f"{tp}/{n_att}", f"{tp / max(n_att, 1):.0%} recall"), unsafe_allow_html=True)
                m[3].markdown(card("False alarms", f"{fp}", f"{fp / max(int((~seen.is_attack).sum()), 1):.1%} of normal"), unsafe_allow_html=True)
            else:
                m[2].markdown(card("Attack caught", "🔒", "reveal to see"), unsafe_allow_html=True)
                m[3].markdown(card("False alarms", "🔒", "reveal to see"), unsafe_allow_html=True)
            sb = seen.assign(bin=(seen.event_no // 20) * 20).groupby("bin").agg(alerts=("flag", "sum"), attacks=("is_attack", "sum")).reset_index()
            fig = go.Figure()
            fig.add_bar(x=sb.bin, y=sb.alerts, name="Alerts", marker_color=ACCENT)
            if reveal:
                fig.add_scatter(x=sb.bin, y=sb.attacks, name="Real attack events", mode="lines", line=dict(color=BAD, width=2))
            fig.update_layout(xaxis=dict(range=[0, len(d)]), margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
            st.plotly_chart(plotly_dark(fig, 150), width="stretch", key=f"t{key}")
        st.markdown("##### Alert feed")
        feed = seen[seen.flag].sort_values("event_no", ascending=False).head(12)
        if feed.empty:
            st.info("All quiet. No alerts yet.")
        for i, (_, r) in enumerate(feed.iterrows()):
            cls = "alert new" if i == 0 else "alert"
            tag = ""
            if reveal:
                cls += " hit" if r.is_attack else ""
                tag = f'<span class="pill">{"attack: " + str(r.attack_technique) if r.is_attack else "false alarm"}</span>'
            st.markdown(f'<div class="{cls}">{tag}<b>{r.event_name}</b> '
                        f'<span class="meta">· {r.event_source} · {r.region} · {r.result} · user {r.user_key} · #{r.event_no}</span><br>'
                        f'{r.reason or "No explanation available."}</div>', unsafe_allow_html=True)

    with tab_live:
        b1, b2 = st.columns([1, 3])
        speed = b2.select_slider("Stream speed", ["slow", "normal", "fast"], value="normal")
        go_live = b1.button("▶ Start live stream", type="primary")
        box = st.empty()
        if go_live:
            step, delay = {"slow": (4, 0.25), "normal": (10, 0.2), "fast": (25, 0.15)}[speed]
            for n, pos in enumerate(range(50, len(d) + 1, step)):
                with box.container():
                    draw(pos, f"live{n}")
                time.sleep(delay)
            with box.container():
                draw(len(d), "liveend")
        else:
            pos = st.slider("Or scrub manually (events seen so far)", 50, len(d), len(d), step=10)
            with box.container():
                draw(pos, "static")

    with tab_story:
        eps = d[d.is_attack].groupby("ep").agg(tech=("attack_technique", "first"), start=("event_no", "min"),
                                               end=("event_no", "max"), n=("event_no", "size")).reset_index()
        eps["label"] = eps.apply(lambda r: f"{r.tech}  ·  {r.n} events  ·  starts at #{r.start}", axis=1)
        pick = st.selectbox("Pick an attack episode", eps.label)
        e = eps[eps.label == pick].iloc[0]
        win = d[(d.event_no >= e.start - 15) & (d.event_no <= e.end + 15)]
        scol = "score_ae" if det != "Isolation Forest" else "score_if"
        fig = go.Figure()
        nor = win[~win.is_attack]
        att = win[win.is_attack]
        fig.add_scatter(x=nor.event_no, y=nor[scol], mode="markers", name="normal", marker=dict(color="#3A4A6B", size=8))
        fig.add_scatter(x=att.event_no, y=att[scol], mode="markers", name="attack event",
                        marker=dict(color=BAD, size=10, line=dict(color="white", width=1)))
        fl = win[win.flag]
        fig.add_scatter(x=fl.event_no, y=fl[scol], mode="markers", name="alerted",
                        marker=dict(color="rgba(0,0,0,0)", size=18, line=dict(color=ACCENT, width=2)))
        fig.update_yaxes(type="log", title="anomaly score (log)")
        fig.update_xaxes(title="event number")
        st.plotly_chart(plotly_dark(fig, 360), width="stretch", key="story")
        a_ev = d[(d.ep == e.ep)]
        hit = a_ev[a_ev.flag]
        m = st.columns(3)
        m[0].markdown(card("Attack events", f"{len(a_ev)}"), unsafe_allow_html=True)
        m[1].markdown(card("Caught", f"{len(hit)}/{len(a_ev)}", f"{len(hit) / len(a_ev):.0%}"), unsafe_allow_html=True)
        if len(hit):
            first = int(hit.event_no.min() - e.start) + 1
            m[2].markdown(card("First alert", f"event {first}", "of the attack"), unsafe_allow_html=True)
            r = hit.iloc[0]
            st.markdown(f'<div class="alert hit"><span class="pill">first alert</span><b>{r.event_name}</b> '
                        f'<span class="meta">· {r.event_source} · #{r.event_no}</span><br>{r.reason}</div>', unsafe_allow_html=True)
        else:
            m[2].markdown(card("First alert", "missed", "this detector never fired"), unsafe_allow_html=True)
            st.warning("This detector missed the whole episode. Try another detector or the 5% budget, and note that misses are shown, not hidden.")

# ---------------------------------------------------------------- Upload
elif page == "Upload your logs":
    st.title("Upload your CloudTrail logs")
    st.markdown(f"""
Drop a CloudTrail export (`.json`, `.jsonl`, or `.gz`-free text; a `{{"Records": [...]}}` file or a plain array).
- The tool **learns "normal" from the earliest 35% of your own file**, calibrates on the next 15%, and scores the rest. It does not apply the demo model to your data, because we showed that fails across environments.
- Needs **{MIN_EVENTS}–{MAX_EVENTS:,} events**, max {MAX_MB} MB. Processed in memory; nothing is stored.
- Sigma rules always run too. Alerts are *leads to review*, not verdicts.
""")
    s1, s2 = st.columns(2)
    sample = None
    if s1.button("Try sample: KMS ransomware (Splunk)"):
        sample = ROOT / "samples" / "kms_key_sample.json"
    if s2.button("Try sample: Stratus Red Team (Invictus)"):
        sample = ROOT / "samples" / "stratus_sample.json"
    up = st.file_uploader("CloudTrail file", type=["json", "jsonl", "txt"])
    c1, c2 = st.columns(2)
    det = c1.selectbox("Detector", ["Autoencoder", "Isolation Forest"], key="udet")
    bud = c2.selectbox("Alert budget", [0.01, 0.05], format_func=lambda x: f"{x:.0%}", key="ubud")
    if sample is not None:
        st.session_state["upload_name"] = sample.name
        st.session_state["upload_text"] = sample.read_text()
    if up is not None:
        if up.size > MAX_MB * 1024 * 1024:
            st.error(f"File is larger than {MAX_MB} MB.")
        else:
            st.session_state["upload_name"] = up.name
            st.session_state["upload_text"] = up.getvalue().decode("utf-8", errors="replace")
    if "upload_text" in st.session_state:
        name = st.session_state["upload_name"]
        try:
            with st.spinner("Parsing, learning your baseline, scoring..."):
                ev = parse_text(st.session_state["upload_text"], name=name)
                out, sm = score_upload(ev, det, bud, RULES)
        except ValueError as e:
            st.error(str(e))
            st.stop()
        except Exception:
            st.error("Could not read that file as CloudTrail JSON. Check that it is a CloudTrail export.")
            st.stop()
        st.success(f"Loaded **{name}**: {sm['events_total']:,} events.")
        m = st.columns(4)
        m[0].markdown(card("Learned baseline", f"{sm['events_baseline']:,}", "events"), unsafe_allow_html=True)
        m[1].markdown(card("Scored", f"{sm['events_scored']:,}", "events"), unsafe_allow_html=True)
        m[2].markdown(card("Alerts", f"{sm['alerts']:,}", f"budget {bud:.0%}"), unsafe_allow_html=True)
        m[3].markdown(card("Sigma hits", f"{sm['sigma_alerts']:,}", f"{sm['rules_supported']} rules active"), unsafe_allow_html=True)
        st.write("")
        sc = out.assign(t=pd.to_datetime(out.event_time, utc=True))
        fig = px.scatter(sc, x="t", y="ratio_to_threshold", color="alert", log_y=True,
                         color_discrete_map={True: BAD, False: "#3A4A6B"}, hover_data=["event_name", "user"],
                         title="Score relative to alert threshold (above 1 = alert)")
        fig.add_hline(y=1, line_dash="dash", line_color=WARN)
        st.plotly_chart(plotly_dark(fig, 320), width="stretch")
        al = out[out.alert | (out.sigma_rules != "")]
        st.subheader(f"Alerts ({len(al):,})")
        st.dataframe(al[["event_time", "user", "event_name", "event_source", "source_ip", "result",
                         "ratio_to_threshold", "reason"]].head(500), width="stretch", hide_index=True)
        st.download_button("Download all scored events (CSV)", out.to_csv(index=False).encode(), "scored_events.csv", "text/csv")
        if sm["rules_unsupported"]:
            st.caption(f"{sm['rules_unsupported']} Sigma rules need fields we don't parse and were skipped.")

# ---------------------------------------------------------------- Evidence
elif page == "Evidence":
    st.title("Evidence")
    R = load_results()
    st.caption(f"Test set: {R['n_test_normal']:,} normal events and {R['n_attack']:,} attack events. Detectors trained only on normal data from separate sources; no attack seen in training.")
    t1, t2, t3, t4 = st.tabs(["Accuracy & controls", "By attack technique", "New environments", "Do explanations work?"])
    with t1:
        rows = [{"subset": k, "model": m, "ROC-AUC": v["roc_auc"]} for k, d in R["auc"].items() for m, v in d.items()]
        df = pd.DataFrame(rows)
        fig = px.bar(df, x="subset", y="ROC-AUC", color="model", barmode="group", range_y=[0.5, 1.0],
                     color_discrete_sequence=[ACCENT, OK, WARN], title="ROC-AUC by test subset")
        st.plotly_chart(plotly_dark(fig, 420), width="stretch")
        st.markdown("**Read this:** on the cleanest subset (same environment) the rarity-only control drops to ~0.79 while the autoencoder stays ~0.98. "
                    "On cross-environment attacks the dumb control scores ~0.98, so those numbers mostly reflect *environment differences*, not attack detection.")
        ops = []
        for k, v in R["operating_points"].items():
            for m, key in [("Isolation Forest", "if"), ("Autoencoder", "ae"), ("Rarity-only control", "rare")]:
                ops.append({"budget": k if str(k).endswith("%") else f"{float(v['budget']):.0%}", "model": m,
                            "recall (all)": v[f"{key}_recall_all"], "recall (same env)": v[f"{key}_recall_same_env"],
                            "recall (seen calls)": v[f"{key}_recall_seen_calls"]})
        st.subheader("Recall at a fixed false-alarm budget (threshold set on test-normal)")
        st.dataframe(pd.DataFrame(ops).style.format({c: "{:.1%}" for c in ["recall (all)", "recall (same env)", "recall (seen calls)"]}),
                     width="stretch", hide_index=True)
        st.caption("With thresholds calibrated on the validation split instead, alert rates on test did not match the budget (e.g. autoencoder ≈0% at a 1% budget). Calibration does not transfer cleanly. This is reported, not hidden.")
    with t2:
        b = st.radio("Budget", ["1pct", "5pct"], horizontal=True, format_func=lambda x: x.replace("pct", "%"))
        p = csv(f"per_technique_{b}.csv")
        p = p[p.episodes >= 1]
        m = p.melt(id_vars=["technique", "events", "episodes"],
                   value_vars=["if_episode_recall", "ae_episode_recall", "rare_episode_recall", "sigma_episode_recall"],
                   var_name="model", value_name="episode recall")
        m["model"] = m.model.map({"if_episode_recall": "Isolation Forest", "ae_episode_recall": "Autoencoder",
                                  "rare_episode_recall": "Rarity-only", "sigma_episode_recall": "Sigma"})
        fig = px.bar(m, x="technique", y="episode recall", color="model", barmode="group",
                     color_discrete_sequence=[ACCENT, OK, WARN, BAD])
        st.plotly_chart(plotly_dark(fig, 420), width="stretch")
        st.warning("Most techniques have only 1–3 episodes. Treat per-technique bars as indicative, not statistical.")
        st.dataframe(p, width="stretch", hide_index=True)
    with t3:
        L = csv("leave_one_source_out.csv")
        st.markdown("Train on all normal sources except one, then test on the held-out source. A good detector would alert on about the budget (1% or 5%) of that unseen-but-normal data.")
        L["budget"] = (L.budget * 100).astype(int).astype(str) + "%"
        fig = px.bar(L, x="held_out_source", y="heldout_normal_alert_rate", color="model", barmode="group",
                     facet_row="budget", color_discrete_sequence=[ACCENT, OK], labels={"heldout_normal_alert_rate": "false alarm rate"})
        st.plotly_chart(plotly_dark(fig, 520), width="stretch")
        st.error("Models trained on one environment raise far more false alarms than the budget on a different environment. This is why the upload tool learns from your own file.")
    with t4:
        E = csv("explain_check_summary.csv")
        st.markdown("Does the explanation point at the features an analyst would expect for that attack type? Expected features were written down **before** looking at results (`src/expected.py`). Metric: expected feature appears in the top 3.")
        e = E.melt(id_vars="method", value_vars=["hit_rate", "random_hit_rate"], var_name="kind", value_name="top-3 hit rate")
        fig = px.bar(E, x="method", y="hit_rate", color_discrete_sequence=[ACCENT])
        fig.add_scatter(x=E.method, y=E.random_hit_rate, mode="markers", name="random guess",
                        marker=dict(color=WARN, size=14, symbol="line-ew-open", line=dict(width=3)))
        fig.update_yaxes(range=[0, 1], title="top-3 hit rate")
        st.plotly_chart(plotly_dark(fig, 380), width="stretch")
        st.markdown("SHAP explanations beat random (≈0.36), **but simple baselines (z-score for Isolation Forest, reconstruction error for the autoencoder) did as well or slightly better.** "
                    "So the honest claim is: explanations are sensible and usable, not that SHAP is superior.")
        st.dataframe(E, width="stretch", hide_index=True)

# ---------------------------------------------------------------- Limits
else:
    st.title("Limits: what this does not prove")
    st.markdown("""
**1. "Normal" data is assumed.** Public datasets label attacks, but normal logs are a few small, narrow sources (about 25 distinct API calls). Real accounts are far busier.

**2. Environments are confounded.** Attack logs and normal logs come from different AWS accounts, so a detector can score "different environment" as "attack". We controlled for this with a rarity-only baseline and a same-environment subset; the clean numbers are lower and based on few episodes.

**3. Environment dependence is real.** Leave-one-source-out shows models trained elsewhere raise many false alarms. Hence the upload tool learns from your own file.

**4. Few episodes.** Several techniques have a single attack episode. Per-technique results are indicative only.

**5. Explanations are sensible, not superior.** SHAP beats random but not simple baselines. The expected-feature map is one author's judgement.

**6. Sigma baseline is weak here.** Only 20 of 29 AWS rules could run with the fields we parse; it stays almost silent (few false alarms, very low recall).

**7. Alerts are leads, not verdicts.** A human must review. Do not use as a sole security control.

**8. Calibration.** Budget thresholds set on validation data did not transfer exactly to test; both calibrations are reported.
""")
    st.caption("Data: Splunk Attack Data (Apache 2.0), Invictus IR Sigma-AWS / Stratus Red Team set (MIT).")
