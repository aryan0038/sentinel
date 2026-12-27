"use client";
import { motion } from "framer-motion";
import { useEffect, useRef } from "react";
import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { Card, Heading, Reveal, AnimatedNumber, Pill, Tip, Loading, ErrorBox } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { Overview } from "@/lib/api";
import { num } from "@/lib/format";

const STEPS = [
  { t: "CloudTrail logs", d: "JSON records of every AWS API call: who, what, when, from where, and whether it failed." },
  { t: "29 features", d: "Each event becomes numbers: service, client type, action kind, rarity, bursts, recent failures." },
  { t: "Two detectors", d: "Isolation Forest isolates unusual points. An autoencoder flags events it cannot reconstruct." },
  { t: "Explanation", d: "Each alert lists the features that pushed it over the line, in plain English." },
  { t: "Analyst view", d: "Alerts, replay and investigation, with Sigma rules and a rarity-only control as yardsticks." },
];

function Pipeline() {
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    gsap.registerPlugin(ScrollTrigger);
    const ctx = gsap.context(() => {
      gsap.from(".pstep", { opacity: 0, y: 40, stagger: 0.18, duration: 0.8, ease: "power3.out", scrollTrigger: { trigger: root.current, start: "top 75%" } });
      gsap.fromTo(".pline", { scaleX: 0 }, { scaleX: 1, transformOrigin: "left", duration: 1.6, ease: "power2.inOut", scrollTrigger: { trigger: root.current, start: "top 75%" } });
    }, root);
    return () => ctx.revert();
  }, []);
  return (
    <div ref={root} className="relative">
      <div className="pline absolute left-0 right-0 top-[22px] hidden h-px bg-gradient-to-r from-cyan/60 via-blue/50 to-cyan/10 lg:block" />
      <div className="grid gap-6 lg:grid-cols-5">
        {STEPS.map((s, i) => (
          <div key={s.t} className="pstep relative">
            <div className="relative z-10 mb-4 flex h-11 w-11 items-center justify-center rounded-xl border border-cyan/40 bg-ink font-mono text-xs text-cyan">0{i + 1}</div>
            <div className="font-display text-lg">{s.t}</div>
            <p className="mt-1.5 text-[13px] leading-relaxed text-mute">{s.d}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function Bar({ label, v, kind, delay }: { label: string; v: number; kind: "model" | "baseline"; delay: number }) {
  const model = kind === "model";
  return (
    <div className="mb-4">
      <div className="mb-1.5 flex items-baseline justify-between text-[13px]">
        <span className="flex items-center gap-2">{label}<Pill tone={model ? "cyan" : "mute"}>{model ? "model" : "control"}</Pill></span>
        <span className="font-mono tabular-nums">{v.toFixed(2)}</span>
      </div>
      <div className="h-2.5 overflow-hidden rounded-full bg-line">
        <motion.div className="h-full rounded-full" style={model ? { background: "linear-gradient(90deg,#1B8AAE,#35D0FF)" } : { background: "repeating-linear-gradient(135deg,#3a4558 0 5px,#2a3445 5px 10px)" }}
          initial={{ width: 0 }} whileInView={{ width: `${v * 100}%` }} viewport={{ once: true }} transition={{ duration: 1.2, delay, ease: [0.22, 1, 0.36, 1] }} />
      </div>
    </div>
  );
}

export default function OverviewPage() {
  const { data: o, error } = useApi<Overview>("/api/overview");
  if (error) return <ErrorBox msg={error} />;
  if (!o) return <Loading text="Loading project overview" />;
  const same = o.auc["same-environment attacks (clean test)"];
  const d = o.dataset;
  return (
    <div className="space-y-20">
      <section>
        <Heading eyebrow="01 · Overview" title={<>Cloud logs, <span className="text-cyan">explained</span>.</>}
          sub="Cloud accounts produce millions of log lines. SENTINEL studies whether two unsupervised models can learn what normal AWS activity looks like, flag what is not, and say why — and it measures that honestly against simple controls." />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[{ l: "Events analysed", v: d.total }, { l: "Behavioural features", v: o.features }, { l: "Attack events (test)", v: o.split.test_attack }, { l: "Detectors compared", v: 2, extra: "+ 2 baselines" }].map((s, i) => (
            <Reveal key={s.l} delay={i * 0.08}><Card className="p-5">
              <div className="font-display text-4xl tabular-nums"><AnimatedNumber value={s.v} /></div>
              <div className="eyebrow mt-2">{s.l}</div>{s.extra && <div className="mt-1 text-[11px] text-dim">{s.extra}</div>}
            </Card></Reveal>
          ))}
        </div>
      </section>

      <section>
        <Reveal><div className="eyebrow mb-6">How it works</div></Reveal>
        <Pipeline />
      </section>

      <section className="grid gap-6 lg:grid-cols-5">
        <Reveal className="lg:col-span-3"><Card className="p-6">
          <div className="mb-1 flex items-center"><h2 className="font-display text-xl">Detection quality (ROC-AUC)</h2><Tip text="ROC-AUC is the chance the model scores a random attack event higher than a random normal one. 0.5 is a coin flip, 1.0 is perfect." /></div>
          <p className="mb-6 text-[13px] text-mute">Same-environment attacks, the cleanest test. Models are solid; baselines are hatched.</p>
          <Bar label="Autoencoder" v={same["Autoencoder"].roc_auc} kind="model" delay={0} />
          <Bar label="Isolation Forest" v={same["Isolation Forest"].roc_auc} kind="model" delay={0.15} />
          <Bar label="Rarity-only" v={same["Rarity-only control"].roc_auc} kind="baseline" delay={0.3} />
          <div className="mt-5 rounded-xl border border-line bg-ink/60 p-4 text-[13px] leading-relaxed text-mute">
            <span className="text-text">Sigma rule baseline:</span> {o.sigma.rules_runnable} of {o.sigma.rules_runnable + o.sigma.rules_skipped} rules runnable. Near-zero false alarms but only{" "}
            <span className="font-mono text-text">{(o.sigma.attack_event_recall * 100).toFixed(2)}%</span> of attack events caught. Rules are precise but narrow.
          </div>
        </Card></Reveal>
        <Reveal delay={0.1} className="lg:col-span-2"><Card className="p-6">
          <h2 className="mb-5 font-display text-xl">Dataset composition</h2>
          {[{ l: "Normal", v: d.normal, c: "#35D0FF" }, { l: "Attack", v: d.attack, c: "#FF5C5C" }, { l: "Unlabelled", v: d.unlabelled, c: "#5B6678" }].map((r) => (
            <div key={r.l} className="mb-3.5"><div className="mb-1 flex justify-between text-[13px]"><span>{r.l}</span><span className="font-mono tabular-nums text-mute">{num(r.v)}</span></div>
              <div className="h-1.5 rounded-full bg-line"><motion.div className="h-full rounded-full" style={{ background: r.c }} initial={{ width: 0 }} whileInView={{ width: `${(r.v / d.total) * 100}%` }} viewport={{ once: true }} transition={{ duration: 1 }} /></div></div>
          ))}
          <p className="mt-5 text-[12.5px] leading-relaxed text-mute">Chronological split per normal source: train {num(o.split.train)}, validation {num(o.split.validation)}. Every attack goes to the test set, alongside {num(o.split.test_normal)} normal events.</p>
        </Card></Reveal>
      </section>

      <section>
        <Reveal><Card className="p-7">
          <div className="eyebrow mb-3">New here?</div>
          <h2 className="mb-5 font-display text-2xl">Three ideas, in plain English</h2>
          <div className="grid gap-6 md:grid-cols-3 text-[14px] leading-relaxed text-mute">
            <div><div className="mb-1 text-text">Anomaly detection</div>Instead of learning attack signatures, the model learns what is normal and flags what is not. It can catch unfamiliar attacks, but unusual is not always malicious.</div>
            <div><div className="mb-1 text-text">Isolation Forest vs autoencoder</div>Isolation Forest randomly splits the data; odd events are separated quickly. The autoencoder compresses and rebuilds each event; badly rebuilt events are suspicious.</div>
            <div><div className="mb-1 text-text">Why explanations matter</div>An alert with no reason is hard to act on. Each alert here names the behaviours behind it. The Evidence page checks whether those explanations are actually any good.</div>
          </div>
        </Card></Reveal>
      </section>
    </div>
  );
}
