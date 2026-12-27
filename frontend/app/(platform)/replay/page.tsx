"use client";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Area, AreaChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import clsx from "clsx";
import { Card, ErrorBox, Heading, Loading, Notice, Pill, Segmented, Tip } from "@/components/ui";
import Gauge from "@/components/Gauge";
import { useApi } from "@/components/useApi";
import { Replay, ReplayEvent } from "@/lib/api";

type Det = "AE" | "IF" | "SIGMA";
const SPEEDS = [{ v: "1", l: "1×" }, { v: "3", l: "3×" }, { v: "8", l: "8×" }, { v: "20", l: "20×" }] as const;

export default function ReplayPage() {
  const { data, error } = useApi<Replay>("/api/replay");
  const [det, setDet] = useState<Det>("AE");
  const [budget, setBudget] = useState<"1" | "5">("1");
  const [ep, setEp] = useState<number | "all">("all");
  const [speed, setSpeed] = useState<string>("3");
  const [playing, setPlaying] = useState(true);
  const [truth, setTruth] = useState(false);
  const [onlyAlerts, setOnlyAlerts] = useState(false);
  const [pos, setPos] = useState(0);
  const [sel, setSel] = useState<ReplayEvent | null>(null);
  const raf = useRef<number>();

  const stream: ReplayEvent[] = useMemo(() => {
    if (!data) return [];
    if (ep === "all") return data.events;
    const e = data.episodes.find((x) => x.id === ep)!;
    // include some normal context before the episode
    return data.events.slice(Math.max(0, e.start - 40), e.end + 1);
  }, [data, ep]);

  const flagged = useCallback((e: ReplayEvent) => {
    if (det === "SIGMA") return e.sigma;
    const k = `${det === "AE" ? "ae" : "if"}${budget}` as "ae1";
    return e[k];
  }, [det, budget]);
  const ratio = useCallback((e: ReplayEvent) => {
    if (!data) return 0;
    const th = data.thresholds;
    if (det === "AE") return e.sAE / (budget === "1" ? th.ae1 : th.ae5);
    if (det === "IF") return e.sIF / (budget === "1" ? th.if1 : th.if5);
    return e.sigma ? 2 : 0;
  }, [data, det, budget]);

  useEffect(() => { setPos(0); setSel(null); }, [ep]);
  useEffect(() => {
    if (!playing || stream.length === 0) return;
    let last = performance.now(), acc = 0;
    const tick = (now: number) => {
      acc += ((now - last) / 1000) * Number(speed) * 6; last = now;
      if (acc >= 1) { const step = Math.floor(acc); acc -= step; setPos((p) => Math.min(stream.length, p + step)); }
      raf.current = requestAnimationFrame(tick);
    };
    raf.current = requestAnimationFrame(tick);
    return () => { if (raf.current) cancelAnimationFrame(raf.current); };
  }, [playing, speed, stream.length]);

  const seen = stream.slice(0, pos);
  const recent = seen.slice(-60);
  const gaugeVal = Math.min(100, (recent.filter(flagged).length / Math.max(1, recent.length)) * 100 * 2.2);
  const feed = seen.filter((e) => !onlyAlerts || flagged(e)).slice(-14).reverse();
  const chart = useMemo(() => seen.slice(-240).map((e) => ({ n: e.n, r: Math.max(0.05, ratio(e)), a: flagged(e) })), [seen, ratio, flagged]);
  const total = seen.filter(flagged).length;
  const done = pos >= stream.length;

  if (error) return <ErrorBox msg={error} />;
  if (!data) return <Loading text="Loading recorded events" />;

  return (
    <div className="space-y-6">
      <Heading eyebrow="02 · Live replay" title={<>Watch an attack <span className="text-cyan">unfold</span>.</>}
        sub="Pick a detector and an attack episode, then watch events stream past the model one by one." />
      <Notice tone="cyan"><b>Replay of recorded events — not live monitoring.</b> {data.composite_notice} SENTINEL never connects to a real AWS account.</Notice>

      <Card className="flex flex-wrap items-center gap-x-5 gap-y-3 p-4">
        <Segmented label="det" value={det} onChange={setDet} options={[{ v: "AE", l: "Autoencoder" }, { v: "IF", l: "Isolation Forest" }, { v: "SIGMA", l: "Sigma rules" }]} />
        {det !== "SIGMA" && <span className="flex items-center"><Segmented label="bud" value={budget} onChange={setBudget} options={[{ v: "1", l: "1% budget" }, { v: "5", l: "5% budget" }]} /><Tip text="Alert budget: the share of normal events the model is allowed to flag. Smaller budgets mean fewer false alarms but more missed attacks." /></span>}
        <Segmented label="spd" value={speed} onChange={setSpeed} options={SPEEDS.map((s) => ({ v: s.v, l: s.l }))} />
        <div className="ml-auto flex items-center gap-2">
          <button onClick={() => { if (done) setPos(0); setPlaying(!playing || done); }} className="rounded-lg bg-cyan px-4 py-1.5 text-[13px] font-medium text-ink">{done ? "Replay" : playing ? "Pause" : "Play"}</button>
          <button onClick={() => { setPos(0); setSel(null); }} className="rounded-lg border border-line2 px-3 py-1.5 text-[13px] text-mute hover:text-text">Restart</button>
        </div>
        <div className="flex w-full flex-wrap items-center gap-5 border-t border-line pt-3 text-[13px] text-mute">
          <label className="flex cursor-pointer items-center gap-2"><input type="checkbox" checked={truth} onChange={(e) => setTruth(e.target.checked)} className="accent-cyan" />Reveal ground truth <Tip text="Shows which events are really attacks, and the MITRE ATT&CK technique. Off by default so you can judge the detector first." /></label>
          <label className="flex cursor-pointer items-center gap-2"><input type="checkbox" checked={onlyAlerts} onChange={(e) => setOnlyAlerts(e.target.checked)} className="accent-cyan" />Alerts only</label>
          <span className="ml-auto font-mono text-xs">{pos.toLocaleString()} / {stream.length.toLocaleString()} events · {total} alerts</span>
        </div>
      </Card>

      <div className="flex gap-2 overflow-x-auto pb-1">
        <button onClick={() => setEp("all")} className={clsx("shrink-0 rounded-xl border px-4 py-2 text-left text-[12.5px]", ep === "all" ? "border-cyan bg-cyan/10 text-text" : "border-line text-mute hover:border-line2")}>
          <div>Full stream</div><div className="text-[11px] text-dim">{data.events.length.toLocaleString()} events</div></button>
        {data.episodes.map((e) => (
          <button key={e.id} onClick={() => setEp(e.id)} className={clsx("shrink-0 rounded-xl border px-4 py-2 text-left text-[12.5px]", ep === e.id ? "border-cyan bg-cyan/10 text-text" : "border-line text-mute hover:border-line2")}>
            <div>Episode {e.id + 1}</div><div className="text-[11px] text-dim">{truth ? e.mitre.name : "Hidden technique"} · {e.n} events</div></button>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="flex flex-col items-center justify-center p-6" glow={gaugeVal > 60 ? "threat" : undefined}>
          <div className="eyebrow mb-3">Alert pressure · last 60 events</div>
          <Gauge value={gaugeVal} label={gaugeVal > 60 ? "Elevated" : gaugeVal > 25 ? "Rising" : "Calm"} />
          <p className="mt-4 text-center text-[12px] text-mute">Share of recent events the {det === "SIGMA" ? "Sigma rules" : "model"} flagged.</p>
        </Card>
        <Card className="p-5 lg:col-span-2">
          <div className="mb-2 flex items-center justify-between"><div className="eyebrow">Score vs alert threshold</div><Tip text="Each point is score ÷ threshold on a log scale. Above the dashed line (1.0) means the event is flagged." /></div>
          <div className="h-[200px]">
            <ResponsiveContainer>
              <AreaChart data={chart} margin={{ top: 6, right: 6, left: -18, bottom: 0 }}>
                <defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#35D0FF" stopOpacity={0.35} /><stop offset="100%" stopColor="#35D0FF" stopOpacity={0} /></linearGradient></defs>
                <CartesianGrid stroke="#1A222E" vertical={false} />
                <XAxis dataKey="n" tick={{ fill: "#5B6678", fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis scale="log" domain={[0.05, 20]} allowDataOverflow ticks={[0.1, 1, 10]} tick={{ fill: "#5B6678", fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: "#10151D", border: "1px solid #263142", borderRadius: 8, fontSize: 12 }} formatter={(v: number) => [v.toFixed(2) + "×", "score / threshold"]} labelFormatter={(l) => `event #${l}`} />
                <ReferenceLine y={1} stroke="#F4B740" strokeDasharray="4 4" />
                <Area dataKey="r" type="monotone" stroke="#35D0FF" strokeWidth={1.6} fill="url(#g)" isAnimationActive={false} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="overflow-hidden p-0 lg:col-span-3">
          <div className="flex items-center justify-between border-b border-line px-5 py-3"><div className="eyebrow">Event stream</div><Pill tone="cyan"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-cyan" />replay</Pill></div>
          <div className="min-h-[430px] divide-y divide-line/60">
            <AnimatePresence initial={false}>
              {feed.map((e) => {
                const f = flagged(e); const r = ratio(e);
                return (
                  <motion.button key={e.n} layout initial={{ opacity: 0, x: -24, backgroundColor: "rgba(53,208,255,0.12)" }} animate={{ opacity: 1, x: 0, backgroundColor: "rgba(0,0,0,0)" }} exit={{ opacity: 0 }} transition={{ duration: 0.5 }}
                    onClick={() => { setSel(e); setPlaying(false); }} className={clsx("flex w-full items-center gap-3 px-5 py-2.5 text-left text-[13px] hover:bg-panel2", sel?.n === e.n && "bg-panel2")}>
                    <span className={clsx("h-2 w-2 shrink-0 rounded-full", f ? (r > 3 ? "bg-threat shadow-[0_0_8px_#FF5C5C]" : "bg-amber") : "bg-line2")} />
                    <span className="w-14 shrink-0 font-mono text-[11px] text-dim">#{e.n}</span>
                    <span className="min-w-0 flex-1 truncate">{e.name}<span className="ml-2 text-[11px] text-dim">{e.source}</span></span>
                    {truth && e.attack && <Pill tone="threat">attack</Pill>}
                    {e.result !== "ok" && <span className="text-[11px] text-amber">failed</span>}
                    <span className={clsx("w-14 shrink-0 text-right font-mono text-[11px]", f ? "text-amber" : "text-dim")}>{r.toFixed(1)}×</span>
                  </motion.button>
                );
              })}
            </AnimatePresence>
            {feed.length === 0 && <div className="p-8 text-center text-sm text-dim">{pos === 0 ? "Starting replay…" : "No alerts yet in this window."}</div>}
          </div>
        </Card>
        <Card className="p-5 lg:col-span-2">
          <div className="eyebrow mb-4">Investigation</div>
          {!sel ? <p className="text-[14px] leading-relaxed text-mute">Click any event in the stream to pause and inspect it: what the model saw, why it scored the way it did, and (if revealed) what the event really was.</p> : (
            <motion.div key={sel.n} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-4 text-[13px]">
              <div><div className="font-display text-xl">{sel.name}</div><div className="mt-1 font-mono text-[11px] text-dim">{sel.t} · {sel.region} · {sel.user}</div></div>
              <div className="flex flex-wrap gap-2"><Pill tone={flagged(sel) ? "amber" : "mute"}>{flagged(sel) ? "flagged" : "not flagged"}</Pill>{sel.result !== "ok" && <Pill tone="amber">call failed</Pill>}{sel.sigma && <Pill tone="cyan">Sigma rule hit</Pill>}</div>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-line p-3"><div className="eyebrow text-[9.5px]">Autoencoder</div><div className="mt-1 font-mono">{(sel.sAE / (budget === "1" ? data.thresholds.ae1 : data.thresholds.ae5)).toFixed(2)}× threshold</div></div>
                <div className="rounded-lg border border-line p-3"><div className="eyebrow text-[9.5px]">Isolation Forest</div><div className="mt-1 font-mono">{(sel.sIF / (budget === "1" ? data.thresholds.if1 : data.thresholds.if5)).toFixed(2)}× threshold</div></div>
              </div>
              <div><div className="eyebrow mb-1">Why (autoencoder)</div><p className="leading-relaxed text-mute">{sel.reasonAE || "—"}</p></div>
              <div><div className="eyebrow mb-1">Why (Isolation Forest)</div><p className="leading-relaxed text-mute">{sel.reasonIF || "—"}</p></div>
              {truth ? (
                <div className="rounded-lg border border-line p-3">
                  <div className="eyebrow mb-1">Ground truth</div>
                  {sel.attack ? (() => { const m = data.episodes.find((x) => x.id === sel.ep)?.mitre; return <div>Attack{m && <> · <span className="text-text">{m.name}</span> ({m.id}){m.url && <> · <a className="text-cyan underline" href={m.url} target="_blank" rel="noreferrer">MITRE ATT&CK</a></>}</>}</div>; })() : <div className="text-mute">Normal activity</div>}
                </div>
              ) : <p className="text-[11.5px] text-dim">Enable “Reveal ground truth” to see whether this was a real attack.</p>}
            </motion.div>
          )}
        </Card>
      </div>
    </div>
  );
}
