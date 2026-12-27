"use client";
import { animate, motion, useInView, useMotionValue, useTransform } from "framer-motion";
import clsx from "clsx";
import { ReactNode, useEffect, useRef, useState } from "react";

export function Card({ children, className, glow }: { children: ReactNode; className?: string; glow?: "cyan" | "threat" | "amber" }) {
  return (
    <div className={clsx("relative rounded-2xl border border-line bg-panel/80 shadow-card backdrop-blur-sm", className,
      glow === "cyan" && "border-cyan/30", glow === "threat" && "border-threat/40", glow === "amber" && "border-amber/30")}>
      {children}
    </div>
  );
}

export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={clsx("eyebrow", className)}>{children}</div>;
}

export function Heading({ eyebrow, title, sub }: { eyebrow: string; title: ReactNode; sub?: ReactNode }) {
  return (
    <div className="mb-8">
      <Eyebrow className="mb-3 flex items-center gap-3"><span className="h-px w-8 bg-cyan/60" />{eyebrow}</Eyebrow>
      <h1 className="font-display text-4xl font-medium tracking-tight md:text-5xl">{title}</h1>
      {sub && <p className="mt-3 max-w-3xl text-[15px] leading-relaxed text-mute">{sub}</p>}
    </div>
  );
}

export function Reveal({ children, delay = 0, className, y = 22 }: { children: ReactNode; delay?: number; className?: string; y?: number }) {
  return (
    <motion.div className={className} initial={{ opacity: 0, y }} whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.7, delay, ease: [0.22, 1, 0.36, 1] }}>
      {children}
    </motion.div>
  );
}

export function AnimatedNumber({ value, decimals = 0, suffix = "", className }: { value: number; decimals?: number; suffix?: string; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true });
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => v.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix);
  useEffect(() => {
    if (inView) { const c = animate(mv, value, { duration: 1.6, ease: [0.22, 1, 0.36, 1] }); return () => c.stop(); }
  }, [inView, value, mv]);
  return <motion.span ref={ref} className={className}>{text}</motion.span>;
}

export function Tip({ text, children }: { text: string; children?: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-flex items-center" onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}>
      {children ?? <button type="button" aria-label="More information" className="ml-1.5 flex h-4 w-4 items-center justify-center rounded-full border border-line2 text-[10px] text-mute hover:border-cyan hover:text-cyan">?</button>}
      {open && (
        <motion.span initial={{ opacity: 0, y: 4 }} animate={{ opacity: 1, y: 0 }} role="tooltip"
          className="absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-lg border border-line2 bg-panel2 p-3 text-xs normal-case leading-relaxed tracking-normal text-text shadow-xl">
          {text}
        </motion.span>
      )}
    </span>
  );
}

export function Pill({ children, tone = "mute", className }: { children: ReactNode; tone?: "mute" | "cyan" | "threat" | "amber" | "ok"; className?: string }) {
  const tones = { mute: "border-line2 text-mute", cyan: "border-cyan/40 text-cyan bg-cyan/5", threat: "border-threat/40 text-threat bg-threat/5",
    amber: "border-amber/40 text-amber bg-amber/5", ok: "border-ok/40 text-ok bg-ok/5" };
  return <span className={clsx("inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-[10.5px] uppercase tracking-wider", tones[tone], className)}>{children}</span>;
}

export function Segmented<T extends string>({ options, value, onChange, label }: { options: { v: T; l: string }[]; value: T; onChange: (v: T) => void; label?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-xl border border-line bg-panel p-1">
      {options.map((o) => (
        <button key={o.v} role="radio" aria-checked={value === o.v} onClick={() => onChange(o.v)}
          className={clsx("relative rounded-lg px-3.5 py-1.5 text-[13px] transition-colors", value === o.v ? "text-ink" : "text-mute hover:text-text")}>
          {value === o.v && <motion.span layoutId={`seg-${label}`} className="absolute inset-0 rounded-lg bg-cyan" transition={{ type: "spring", stiffness: 420, damping: 34 }} />}
          <span className="relative z-10 font-medium">{o.l}</span>
        </button>
      ))}
    </div>
  );
}

export function Spinner({ className }: { className?: string }) {
  return <span className={clsx("inline-block h-4 w-4 animate-spin rounded-full border-2 border-cyan border-t-transparent", className)} />;
}

export function Loading({ text = "Loading" }: { text?: string }) {
  return <div className="flex items-center gap-3 py-24 text-mute"><Spinner /><span className="eyebrow">{text}</span></div>;
}

export function ErrorBox({ msg }: { msg: string }) {
  return <div className="rounded-xl border border-threat/40 bg-threat/5 p-4 text-sm text-threat">{msg}</div>;
}

export function Notice({ children, tone = "amber" }: { children: ReactNode; tone?: "amber" | "cyan" }) {
  return (
    <div className={clsx("flex gap-3 rounded-xl border p-3.5 text-[13px] leading-relaxed", tone === "amber" ? "border-amber/30 bg-amber/5 text-amber/90" : "border-cyan/30 bg-cyan/5 text-cyan/90")}>
      <span aria-hidden className="mt-0.5 font-mono">!</span><div>{children}</div>
    </div>
  );
}
