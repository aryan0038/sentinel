"use client";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import clsx from "clsx";
import { Card, ErrorBox, Heading, Loading, Notice, Pill, Tip } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { Evidence } from "@/lib/api";
import { label } from "@/lib/format";

const TABS = ["ROC & AUC", "Operating points", "Score distributions", "By technique", "Unseen environments", "Explanations", "Feature importance"] as const;
const TT = { contentStyle: { background: "#10151D", border: "1px solid #263142", borderRadius: 8, fontSize: 12 } };
const AX = { tick: { fill: "#5B6678", fontSize: 11 }, axisLine: false, tickLine: false } as const;
const MODEL_COL: Record<string, string> = { "Isolation Forest": "#4C7DFF", Autoencoder: "#35D0FF", "Rarity-only control": "#8591A3" };

export default function EvidencePage() {
  const { data: E, error } = useApi<Evidence>("/api/evidence");
  const [tab, setTab] = useState<(typeof TABS)[number]>("ROC & AUC");
  const [bud, setBud] = useState<"1%" | "5%">("1%");
  if (error) return <ErrorBox msg={error} />;
  if (!E) return <Loading text="Loading evidence" />;
  const aucSubsets = Object.keys(E.results.auc);
  const aucRows = aucSubsets.map((s) => ({ subset: s.replace(" (clean test)", "").replace(" (confounded)", " ⚠"), ...Object.fromEntries(Object.entries(E.results.auc[s]).map(([m, v]: any) => [m, +v.roc_auc.toFixed(3)])) }));
  const op = E.results.operating_points[bud];
  const opRows = [["all", "All attacks"], ["same_env", "Same-environment"], ["cross_env", "Cross-environment ⚠"], ["seen_calls", "Seen calls"], ["unseen_calls", "Unseen calls"]].map(([k, l]) => ({
    subset: l, "Isolation Forest": +(op[`if_recall_${k}`] * 100).toFixed(1), Autoencoder: +(op[`ae_recall_${k}`] * 100).toFixed(1), "Rarity-only control": +(op[`rare_recall_${k}`] * 100).toFixed(1) }));
  const rocData = Array.from({ length: E.roc["Autoencoder"].fpr.length }, (_, i) => ({ fpr: E.roc["Autoencoder"].fpr[i], "Autoencoder": E.roc["Autoencoder"].tpr[i], "Isolation Forest": E.roc["Isolation Forest"].tpr[i], chance: E.roc["Autoencoder"].fpr[i] }));
  const hist = (m: string) => E.score_hist[m].edges.slice(0, -1).map((x, i) => ({ x: +x.toFixed(2), normal: E.score_hist[m].normal[i], attack: E.score_hist[m].attack[i] }));
  const tech = (E.per_technique[bud] ?? []) as any[];
  const gi = E.global_importance;
  const giRows = gi.features.map((f, i) => ({ f: label(f), shap: +gi.iforest_shap_attack[i].toFixed(3), ae: +gi.ae_error_attack[i].toFixed(3) })).sort((a, b) => b.ae - a.ae).slice(0, 12);

  return (
    <div className="space-y-8">
      <Heading eyebrow="04 · Evidence" title="The numbers, with the controls beside them."
        sub="Models are shown in colour. Baselines and controls are grey, so you can see what a simple method already achieves." />
      <div className="flex gap-1.5 overflow-x-auto pb-1" role="tablist">
        {TABS.map((t) => <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={clsx("shrink-0 rounded-lg border px-3.5 py-1.5 text-[13px] transition-colors", tab === t ? "border-cyan bg-cyan/10 text-text" : "border-line text-mute hover:text-text")}>{t}</button>)}
      </div>

      {tab === "ROC & AUC" && (<div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5"><div className="eyebrow mb-3">ROC curves — all attacks</div><div className="h-[300px]"><ResponsiveContainer><LineChart data={rocData} margin={{ left: -10, right: 10 }}>
          <CartesianGrid stroke="#1A222E" /><XAxis dataKey="fpr" type="number" domain={[0, 1]} {...AX} label={{ value: "False positive rate", fill: "#5B6678", fontSize: 11, dy: 14 }} /><YAxis {...AX} domain={[0, 1]} />
          <Tooltip {...TT} formatter={(v: number) => v.toFixed(3)} /><Legend wrapperStyle={{ fontSize: 12 }} />
          <Line dataKey="chance" stroke="#5B6678" strokeDasharray="4 4" dot={false} strokeWidth={1} name="chance" />
          <Line dataKey="Isolation Forest" stroke="#4C7DFF" dot={false} strokeWidth={2} /><Line dataKey="Autoencoder" stroke="#35D0FF" dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer></div>
          <p className="mt-2 text-[12px] text-dim">AUC: Autoencoder {E.roc["Autoencoder"].auc.toFixed(3)} · Isolation Forest {E.roc["Isolation Forest"].auc.toFixed(3)}</p></Card>
        <Card className="p-5"><div className="mb-3 flex items-center"><div className="eyebrow">ROC-AUC by attack subset</div><Tip text="⚠ Cross-environment attacks come from a different source than the normal data, so a model can score well just by spotting the difference in environment. Same-environment is the clean test." /></div>
          <div className="h-[300px]"><ResponsiveContainer><BarChart data={aucRows} layout="vertical" margin={{ left: 20 }}><CartesianGrid stroke="#1A222E" horizontal={false} /><XAxis type="number" domain={[0.5, 1]} {...AX} /><YAxis type="category" dataKey="subset" width={130} {...AX} />
            <Tooltip {...TT} /><Legend wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="Autoencoder" fill="#35D0FF" radius={[0, 3, 3, 0]} /><Bar dataKey="Isolation Forest" fill="#4C7DFF" radius={[0, 3, 3, 0]} /><Bar dataKey="Rarity-only control" fill="#3a4558" radius={[0, 3, 3, 0]} /></BarChart></ResponsiveContainer></div></Card>
        <div className="lg:col-span-2"><Notice>Same-environment ROC-AUC: autoencoder {E.results.auc["same-environment attacks (clean test)"]["Autoencoder"].roc_auc.toFixed(2)}, Isolation Forest {E.results.auc["same-environment attacks (clean test)"]["Isolation Forest"].roc_auc.toFixed(2)}, rarity-only control {E.results.auc["same-environment attacks (clean test)"]["Rarity-only control"].roc_auc.toFixed(2)}. Cross-environment numbers look better but are inflated by the environment difference.</Notice></div>
      </div>)}

      {tab === "Operating points" && (<div className="space-y-4">
        <BudgetToggle bud={bud} setBud={setBud} />
        <Card className="p-5"><div className="eyebrow mb-3">Attack-event recall at a {bud} alert budget (%)</div><div className="h-[320px]"><ResponsiveContainer><BarChart data={opRows} margin={{ left: -10 }}><CartesianGrid stroke="#1A222E" vertical={false} /><XAxis dataKey="subset" {...AX} /><YAxis {...AX} domain={[0, 100]} />
          <Tooltip {...TT} formatter={(v: number) => v + "%"} /><Legend wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="Autoencoder" fill="#35D0FF" radius={[3, 3, 0, 0]} /><Bar dataKey="Isolation Forest" fill="#4C7DFF" radius={[3, 3, 0, 0]} /><Bar dataKey="Rarity-only control" fill="#3a4558" radius={[3, 3, 0, 0]} /></BarChart></ResponsiveContainer></div></Card>
        <Notice>Sigma rules: {E.results.sigma_rules_supported} runnable rules, {(E.results.sigma_test_normal_alert_rate * 100).toFixed(2)}% alert rate on normal test events and {(E.results.sigma_attack_event_recall * 100).toFixed(2)}% attack-event recall. Thresholds calibrated on validation data did <b>not</b> transfer to the test set (autoencoder alerted on {(op.ae_val_calibrated_test_alert_rate * 100).toFixed(1)}% of normal test events), which is why a fixed-budget threshold is used here.</Notice>
      </div>)}

      {tab === "Score distributions" && (<div className="grid gap-5 lg:grid-cols-2">{["Autoencoder", "Isolation Forest"].map((m) => (
        <Card key={m} className="p-5"><div className="eyebrow mb-3">{m} — score histogram (log₁₀ scale)</div><div className="h-[260px]"><ResponsiveContainer><BarChart data={hist(m)} margin={{ left: -15 }} barGap={0}><CartesianGrid stroke="#1A222E" vertical={false} /><XAxis dataKey="x" {...AX} /><YAxis {...AX} />
          <Tooltip {...TT} /><Legend wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="normal" fill="#35D0FF" fillOpacity={0.7} /><Bar dataKey="attack" fill="#FF5C5C" fillOpacity={0.7} /></BarChart></ResponsiveContainer></div>
          <p className="mt-2 text-[12px] text-dim">Less overlap between normal and attack means easier separation.</p></Card>))}</div>)}

      {tab === "By technique" && (<div className="space-y-4">
        <BudgetToggle bud={bud} setBud={setBud} />
        <Notice>Each technique rests on only 1–3 recorded episodes. Treat these rows as case studies, not statistics.</Notice>
        <Card className="overflow-hidden p-0"><div className="overflow-auto"><table className="w-full text-left text-[13px]"><thead className="bg-panel2 text-[11px] uppercase tracking-wider text-dim"><tr><th className="px-5 py-3">Technique</th><th>Episodes</th><th>Events</th><th className="text-cyan">Autoencoder</th><th className="text-blue">Isolation Forest</th><th>Rarity-only</th><th>Sigma</th></tr></thead>
          <tbody>{tech.map((r) => { const m = E.mitre[r.technique]; return (<tr key={r.technique} className="border-t border-line/60"><td className="px-5 py-2.5"><div>{m?.name ?? r.technique}</div><div className="font-mono text-[10.5px] text-dim">{r.technique}</div></td><td>{r.episodes}</td><td>{r.events.toLocaleString()}</td>
            {["ae", "if", "rare", "sigma"].map((k) => <td key={k} className="font-mono">{(r[`${k}_event_recall`] * 100).toFixed(0)}%</td>)}</tr>); })}</tbody></table></div></Card></div>)}

      {tab === "Unseen environments" && (<div className="space-y-4">
        <Notice>Leave-one-source-out: train without one normal source, then test on it. A high alert rate on the held-out normal data means the model raises false alarms in an environment it has not seen.</Notice>
        <Card className="overflow-hidden p-0"><div className="overflow-auto"><table className="w-full text-left text-[13px]"><thead className="bg-panel2 text-[11px] uppercase tracking-wider text-dim"><tr><th className="px-5 py-3">Held-out source</th><th>Model</th><th>Budget</th><th>False-alarm rate on held-out normal</th><th>Attack recall</th></tr></thead>
          <tbody>{E.leave_one_source_out.map((r, i) => (<tr key={i} className="border-t border-line/60"><td className="px-5 py-2.5 font-mono text-xs">{r.held_out_source}</td><td>{r.model}</td><td>{(r.budget * 100).toFixed(0)}%</td>
            <td className={clsx("font-mono", r.heldout_normal_alert_rate > 0.2 ? "text-threat" : "text-text")}>{(r.heldout_normal_alert_rate * 100).toFixed(1)}%</td><td className="font-mono">{(r.attack_event_recall * 100).toFixed(1)}%</td></tr>))}</tbody></table></div></Card></div>)}

      {tab === "Explanations" && (<div className="space-y-4">
        <Notice>Do the “top reasons” point at the features an expert would expect for that attack? Top-3 hit rate vs simple baselines and a random pick. SHAP did <b>not</b> beat the simple baselines.</Notice>
        <div className="grid gap-4 sm:grid-cols-2">{E.explain_summary.map((r: any) => { const shap = r.method.includes("SHAP"); return (
          <Card key={r.method} className={clsx("p-5", !shap && "border-dashed")}>
            <div className="mb-3 flex items-center justify-between"><div className="font-display text-lg">{r.method}</div><Pill tone={shap ? "cyan" : "mute"}>{shap ? "SHAP" : "baseline"}</Pill></div>
            <div className="mb-1 flex justify-between text-[12px] text-mute"><span>Top-3 hit rate</span><span className="font-mono">{r.hit_rate.toFixed(2)}</span></div>
            <div className="relative h-2.5 rounded-full bg-line"><div className="h-full rounded-full" style={{ width: `${r.hit_rate * 100}%`, background: shap ? "#35D0FF" : "#4a566b" }} /><div className="absolute top-[-3px] h-4 w-px bg-amber" style={{ left: `${r.random_hit_rate * 100}%` }} /></div>
            <div className="mt-2 text-[11.5px] text-dim">Amber tick = random ({r.random_hit_rate.toFixed(2)}) · {r.events} events · {r.techniques} techniques</div></Card>); })}</div></div>)}

      {tab === "Feature importance" && (<Card className="p-5"><div className="eyebrow mb-3">Which features separate attacks from normal activity</div><div className="h-[400px]"><ResponsiveContainer><BarChart data={giRows} layout="vertical" margin={{ left: 20 }}><CartesianGrid stroke="#1A222E" horizontal={false} /><XAxis type="number" {...AX} /><YAxis type="category" dataKey="f" width={140} {...AX} />
        <Tooltip {...TT} /><Legend wrapperStyle={{ fontSize: 12 }} /><Bar dataKey="ae" name="Autoencoder: reconstruction error" fill="#35D0FF" /><Bar dataKey="shap" name="Isolation Forest: SHAP" fill="#4C7DFF" /></BarChart></ResponsiveContainer></div>
        <p className="mt-2 text-[12px] text-dim">{gi.note}</p></Card>)}
    </div>
  );
}

function BudgetToggle({ bud, setBud }: { bud: "1%" | "5%"; setBud: (b: "1%" | "5%") => void }) {
  return <div className="flex items-center gap-3"><span className="eyebrow">Alert budget</span>{(["1%", "5%"] as const).map((b) => <button key={b} onClick={() => setBud(b)} className={clsx("rounded-lg border px-3 py-1 text-[13px]", bud === b ? "border-cyan bg-cyan/10" : "border-line text-mute")}>{b}</button>)}</div>;
}
