"use client";
import { Card, Heading, Reveal, Loading, ErrorBox, Pill } from "@/components/ui";
import { useApi } from "@/components/useApi";
import { Limits } from "@/lib/api";

export default function LimitationsPage() {
  const { data: L, error } = useApi<Limits>("/api/limits");
  if (error) return <ErrorBox msg={error} />;
  if (!L) return <Loading text="Loading limitations" />;
  return (
    <div className="space-y-16">
      <Heading eyebrow="05 · Limitations" title="What this work does — and does not — show."
        sub="A research result is only as strong as its weakest assumption. These are ours, stated up front." />
      <section className="grid gap-4 md:grid-cols-2">
        {L.limits.map((l, i) => (
          <Reveal key={l.title} delay={(i % 2) * 0.08}><Card className="h-full p-6">
            <div className="mb-3 font-mono text-xs text-amber">0{i + 1}</div>
            <h2 className="mb-2 font-display text-xl">{l.title}</h2>
            <p className="text-[14px] leading-relaxed text-mute">{l.body}</p>
          </Card></Reveal>
        ))}
      </section>
      <section className="grid gap-4 md:grid-cols-2">
        <Reveal><Card className="h-full p-6" glow="cyan"><Pill tone="ok" className="mb-4">Demonstrates</Pill>
          <ul className="space-y-3 text-[14px] leading-relaxed text-mute">{L.demonstrates.map((t) => <li key={t} className="flex gap-3"><span className="text-ok">✓</span>{t}</li>)}</ul></Card></Reveal>
        <Reveal delay={0.1}><Card className="h-full p-6" glow="threat"><Pill tone="threat" className="mb-4">Does not establish</Pill>
          <ul className="space-y-3 text-[14px] leading-relaxed text-mute">{L.does_not_establish.map((t) => <li key={t} className="flex gap-3"><span className="text-threat">✕</span>{t}</li>)}</ul></Card></Reveal>
      </section>
      <section>
        <Reveal><div className="mb-4 flex items-center gap-3"><h2 className="font-display text-2xl">Future directions</h2><Pill tone="amber">Not done</Pill></div>
          <p className="mb-5 text-[13px] text-mute">None of the following has been completed. They are proposals only.</p></Reveal>
        <div className="grid gap-3 md:grid-cols-2">
          {L.future.map((t, i) => <Reveal key={t} delay={i * 0.05}><div className="rounded-xl border border-dashed border-line2 p-4 text-[14px] text-mute">{t}</div></Reveal>)}
        </div>
      </section>
    </div>
  );
}
