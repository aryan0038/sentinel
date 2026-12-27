"use client";
import { AnimatePresence, motion } from "framer-motion";
import { useRef, useState } from "react";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import clsx from "clsx";
import { Card, Heading, Notice, Pill, Segmented, Spinner, Tip } from "@/components/ui";
import { UploadAlert, UploadResult, uploadFile } from "@/lib/api";
import { label } from "@/lib/format";

const STAGES = ["Uploading", "Validating & parsing", "Extracting 29 features", "Scoring events", "Explaining alerts"];

export default function UploadPage() {
  const [det, setDet] = useState<"Autoencoder" | "Isolation Forest">("Autoencoder");
  const [budget, setBudget] = useState<"0.01" | "0.05">("0.01");
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [prog, setProg] = useState(0);
  const [stage, setStage] = useState(0);
  const [err, setErr] = useState<string | null>(null);
  const [res, setRes] = useState<UploadResult | null>(null);
  const [sel, setSel] = useState<UploadAlert | null>(null);
  const input = useRef<HTMLInputElement>(null);

  async function run(file: File | null, sample: string | null) {
    setErr(null); setRes(null); setSel(null); setBusy(true); setProg(0); setStage(0);
    const timers: ReturnType<typeof setTimeout>[] = [];
    try {
      const p = uploadFile(file, sample, det, Number(budget), (x) => { setProg(x); if (x >= 1) setStage(1); });
      if (sample) setStage(1);
      timers.push(setTimeout(() => setStage((s) => Math.max(s, 2)), 700), setTimeout(() => setStage((s) => Math.max(s, 3)), 1500), setTimeout(() => setStage((s) => Math.max(s, 4)), 2600));
      const r = await p; setRes(r);
    } catch (e: any) { setErr(e.message ?? "Upload failed"); } finally { timers.forEach(clearTimeout); setBusy(false); }
  }
  const onDrop = (e: React.DragEvent) => { e.preventDefault(); setDrag(false); const f = e.dataTransfer.files?.[0]; if (f) run(f, null); };
  const csv = () => {
    if (!res) return;
    const rows = [["id", "time", "event", "user", "ratio", "sigma", "reason"], ...res.alerts.map((a) => [a.id, a.time, a.name, a.user, a.ratio.toFixed(3), a.sigma, a.reason])];
    const t = rows.map((r) => r.map((c) => `"${String(c).replace(/"/g, '""')}"`).join(",")).join("\n");
    const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t], { type: "text/csv" })); a.download = "sentinel-alerts.csv"; a.click();
  };

  return (
    <div className="space-y-8">
      <Heading eyebrow="03 · Upload logs" title={<>Score your <span className="text-cyan">own</span> CloudTrail.</>}
        sub="Upload a CloudTrail JSON export. The real detection pipeline runs on it: nothing is mocked and no predictions are made up." />
      <Notice tone="cyan">
        <b>How it works:</b> the model learns “normal” from the first 35% of your file, calibrates its alert threshold on the next 15%, and scores the remaining 50%. So your file must be mostly normal activity at the start. 400 – 200,000 events, up to 60 MB, processed in memory and not stored. Sigma rules always run.
      </Notice>

      <div className="flex flex-wrap items-center gap-5">
        <Segmented label="udet" value={det} onChange={setDet} options={[{ v: "Autoencoder", l: "Autoencoder" }, { v: "Isolation Forest", l: "Isolation Forest" }]} />
        <Segmented label="ubud" value={budget} onChange={setBudget} options={[{ v: "0.01", l: "1% budget" }, { v: "0.05", l: "5% budget" }]} />
        <Tip text="The alert budget is the share of the calibration (assumed normal) events allowed to be flagged." />
      </div>

      <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop}
        className={clsx("relative rounded-2xl border border-dashed p-10 text-center transition-all", drag ? "border-cyan bg-cyan/5 shadow-[0_0_60px_-20px_#35D0FF]" : "border-line2 bg-panel/60")}>
        <input ref={input} type="file" accept=".json,.jsonl,.txt" className="hidden" onChange={(e) => { const f = e.target.files?.[0]; if (f) run(f, null); e.target.value = ""; }} />
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl border border-line2 text-xl text-cyan">↑</div>
        <div className="font-display text-xl">Drop a CloudTrail file here</div>
        <p className="mt-1 text-[13px] text-mute">.json · .jsonl · .txt</p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <button disabled={busy} onClick={() => input.current?.click()} className="rounded-lg bg-cyan px-5 py-2 text-[13px] font-medium text-ink disabled:opacity-50">Choose file</button>
          <button disabled={busy} onClick={() => run(null, "kms")} className="rounded-lg border border-line2 px-4 py-2 text-[13px] text-mute hover:text-text disabled:opacity-50">Try KMS sample</button>
          <button disabled={busy} onClick={() => run(null, "stratus")} className="rounded-lg border border-line2 px-4 py-2 text-[13px] text-mute hover:text-text disabled:opacity-50">Try Stratus sample</button>
        </div>
      </div>

      <AnimatePresence>
        {busy && (
          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}>
            <Card className="p-6">
              <div className="mb-4 h-1 overflow-hidden rounded-full bg-line"><motion.div className="h-full bg-cyan" animate={{ width: `${Math.max(prog * 40, (stage / (STAGES.length - 1)) * 100)}%` }} /></div>
              <ol className="grid gap-2 sm:grid-cols-5">{STAGES.map((s, i) => (
                <li key={s} className={clsx("flex items-center gap-2 text-[12.5px]", i < stage ? "text-ok" : i === stage ? "text-text" : "text-dim")}>
                  {i < stage ? "✓" : i === stage ? <Spinner className="h-3 w-3" /> : "○"} {s}</li>))}</ol>
            </Card>
          </motion.div>
        )}
      </AnimatePresence>
      {err && <div className="rounded-xl border border-threat/40 bg-threat/5 p-4 text-sm text-threat">{err}</div>}

      {res && (
        <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[{ l: "Events in file", v: res.summary.events_total }, { l: "Events scored", v: res.summary.events_scored }, { l: "Model alerts", v: res.summary.alerts }, { l: "Sigma rule hits", v: res.summary.sigma_alerts }].map((s) => (
              <Card key={s.l} className="p-5"><div className="font-display text-3xl tabular-nums">{s.v.toLocaleString()}</div><div className="eyebrow mt-1.5">{s.l}</div></Card>))}
          </div>
          <p className="text-[12.5px] text-mute">Baseline {res.summary.events_baseline.toLocaleString()} · calibration {res.summary.events_calibration.toLocaleString()} · {res.summary.rules_supported} Sigma rules supported, {res.summary.rules_unsupported} skipped · {res.stats.users} users · {res.stats.failed} failed calls · {res.stats.first} → {res.stats.last}</p>

          <div className="grid gap-5 lg:grid-cols-5">
            <Card className="p-5 lg:col-span-3"><div className="eyebrow mb-2">Scores over time (score ÷ threshold)</div>
              <div className="h-[220px]"><ResponsiveContainer><AreaChart data={res.series} margin={{ left: -18, right: 6, top: 6 }}>
                <CartesianGrid stroke="#1A222E" vertical={false} /><XAxis dataKey="t" hide /><YAxis scale="log" domain={["auto", "auto"]} tick={{ fill: "#5B6678", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: "#10151D", border: "1px solid #263142", borderRadius: 8, fontSize: 12 }} formatter={(v: number) => v.toFixed(2) + "×"} labelFormatter={(l) => String(l)} />
                <ReferenceLine y={1} stroke="#F4B740" strokeDasharray="4 4" /><Area dataKey="ratio" stroke="#35D0FF" fill="#35D0FF" fillOpacity={0.12} strokeWidth={1.4} isAnimationActive={false} />
              </AreaChart></ResponsiveContainer></div></Card>
            <Card className="p-5 lg:col-span-2"><div className="eyebrow mb-2">What drove alerts overall</div>
              <div className="h-[220px]"><ResponsiveContainer><BarChart data={res.importance.slice(0, 7).map((x) => ({ ...x, f: label(x.feature) }))} layout="vertical" margin={{ left: 10, right: 10 }}>
                <XAxis type="number" hide /><YAxis type="category" dataKey="f" width={110} tick={{ fill: "#8591A3", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: "#10151D", border: "1px solid #263142", borderRadius: 8, fontSize: 12 }} formatter={(v: number) => (v * 100).toFixed(0) + "%"} />
                <Bar dataKey="share" fill="#4C7DFF" radius={[0, 4, 4, 0]} /></BarChart></ResponsiveContainer></div></Card>
          </div>

          <Card className="overflow-hidden p-0">
            <div className="flex items-center justify-between border-b border-line px-5 py-3"><div className="eyebrow">Top suspicious events ({res.alerts.length})</div>
              <button onClick={csv} className="rounded-lg border border-line2 px-3 py-1 text-xs text-mute hover:text-text">Download CSV</button></div>
            <div className="max-h-[420px] overflow-auto">
              <table className="w-full text-left text-[13px]"><thead className="sticky top-0 bg-panel text-[11px] uppercase tracking-wider text-dim"><tr><th className="px-5 py-2">Time</th><th>Event</th><th>User</th><th className="text-right">Score ×</th><th className="pr-5 text-right">Sigma</th></tr></thead>
                <tbody>{res.alerts.map((a) => (
                  <tr key={a.id} onClick={() => setSel(a)} className="cursor-pointer border-t border-line/60 hover:bg-panel2">
                    <td className="whitespace-nowrap px-5 py-2 font-mono text-[11px] text-dim">{a.time}</td><td>{a.name}</td><td className="max-w-[160px] truncate text-mute">{a.user}</td>
                    <td className={clsx("text-right font-mono", a.alert ? "text-amber" : "text-mute")}>{a.ratio.toFixed(2)}</td><td className="pr-5 text-right">{a.sigma ? <Pill tone="cyan">hit</Pill> : "—"}</td></tr>))}
                </tbody></table>
            </div>
          </Card>
        </motion.div>
      )}

      <AnimatePresence>
        {sel && (<>
          <motion.div className="fixed inset-0 z-[60] bg-black/60" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setSel(null)} />
          <motion.aside role="dialog" aria-label="Event inspector" className="fixed bottom-0 right-0 top-0 z-[70] w-full max-w-md overflow-y-auto border-l border-line2 bg-panel p-6" initial={{ x: 420 }} animate={{ x: 0 }} exit={{ x: 420 }} transition={{ type: "spring", stiffness: 300, damping: 34 }}>
            <button onClick={() => setSel(null)} className="mb-6 text-xs text-mute hover:text-text">✕ Close</button>
            <div className="eyebrow mb-2">Event inspector</div>
            <h2 className="font-display text-2xl">{sel.name}</h2>
            <div className="mt-2 font-mono text-[11px] text-dim">{sel.time} · {sel.region} · {sel.ip}</div>
            <div className="my-4 flex gap-2"><Pill tone={sel.alert ? "amber" : "mute"}>{sel.alert ? "flagged" : "below threshold"}</Pill><Pill>{sel.ratio.toFixed(2)}× threshold</Pill>{sel.result !== "ok" && <Pill tone="amber">failed</Pill>}</div>
            <p className="text-[14px] leading-relaxed text-mute">{sel.reason}</p>
            {sel.sigma && <p className="mt-3 rounded-lg border border-cyan/30 bg-cyan/5 p-3 text-[13px] text-cyan">Sigma rule: {sel.sigma}</p>}
            <div className="eyebrow mb-3 mt-6">Feature contributions</div>
            {sel.features.map((f) => (
              <div key={f.feature} className="mb-3"><div className="mb-1 flex justify-between text-[12.5px]"><span>{label(f.feature)}</span><span className="font-mono text-dim">{(f.share * 100).toFixed(0)}%</span></div>
                <div className="h-1.5 rounded-full bg-line"><motion.div className="h-full rounded-full bg-blue" initial={{ width: 0 }} animate={{ width: `${f.share * 100}%` }} /></div>
                <div className="mt-1 text-[11.5px] text-dim">{f.meaning}</div></div>))}
            <p className="mt-6 text-[11.5px] leading-relaxed text-dim">Contributions are derived from the model's own scoring. The Evidence page shows how well such explanations hold up against simple baselines.</p>
          </motion.aside></>)}
      </AnimatePresence>
    </div>
  );
}
