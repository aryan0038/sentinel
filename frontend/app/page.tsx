"use client";
import { AnimatePresence, motion } from "framer-motion";
import { useRouter } from "next/navigation";
import { useState } from "react";
import NetworkCanvas from "@/components/NetworkCanvas";

const WORD = "SENTINEL".split("");

export default function Landing() {
  const router = useRouter();
  const [leaving, setLeaving] = useState(false);
  const enter = () => { setLeaving(true); setTimeout(() => router.push("/overview"), 750); };
  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden grid-bg">
      <NetworkCanvas />
      <div className="pointer-events-none absolute inset-0" style={{ background: "radial-gradient(ellipse at center, transparent 30%, #06080C 85%)" }} />
      <div className="relative z-10 px-6 text-center">
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2, duration: 1 }} className="eyebrow mb-8 flex items-center justify-center gap-3">
          <span className="h-px w-10 bg-cyan/50" />Cloud log anomaly detection · AWS CloudTrail<span className="h-px w-10 bg-cyan/50" />
        </motion.div>
        <h1 className="font-display text-6xl font-medium sm:text-8xl md:text-[9.5rem] md:leading-none" aria-label="SENTINEL">
          {WORD.map((ch, i) => (
            <motion.span key={i} aria-hidden className="inline-block" initial={{ opacity: 0, y: 40, filter: "blur(12px)" }}
              animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} transition={{ delay: 0.35 + i * 0.07, duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
              style={{ letterSpacing: "0.08em", marginRight: "-0.02em" }}>{ch}</motion.span>
          ))}
        </h1>
        <motion.p initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 1.2, duration: 0.8 }}
          className="mt-6 font-display text-lg tracking-wide text-text/90 sm:text-xl">Explainable Cloud Threat Intelligence</motion.p>
        <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.6, duration: 0.8 }} className="mt-3 text-[15px] text-mute">
          See the anomaly. Understand the threat.</motion.p>
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 2.0, duration: 0.8 }} className="mt-12">
          <button onClick={enter} className="group relative overflow-hidden rounded-full border border-cyan/50 px-9 py-4 font-mono text-xs uppercase tracking-[0.3em] text-cyan transition-all hover:border-cyan hover:shadow-[0_0_40px_-8px_#35D0FF]">
            <span className="absolute inset-0 -translate-x-full bg-cyan transition-transform duration-500 ease-out group-hover:translate-x-0" />
            <span className="relative z-10 transition-colors duration-500 group-hover:text-ink">Enter platform →</span>
          </button>
        </motion.div>
        <motion.p initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 2.6 }} className="mx-auto mt-14 max-w-md text-[11px] leading-relaxed text-dim">
          A research project. Built on public attack datasets, replayed from recorded events. It does not connect to or monitor any live AWS account.
        </motion.p>
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 3 }} className="mt-6 text-center">
          <div className="font-mono text-[11px] uppercase tracking-[0.25em] text-mute">
            Developed by <span className="text-text">Sujal Das</span>
          </div>
          <div className="mt-2 text-[12px] text-dim">
            <a href="mailto:sujaldas2205@gmail.com" className="hover:text-cyan">sujaldas2205@gmail.com</a>
            <span className="mx-2">·</span>
            <a href="tel:+917721865578" className="hover:text-cyan">+91 77218 65578</a>
          </div>
        </motion.div>
      </div>
      <AnimatePresence>
        {leaving && <motion.div className="fixed inset-0 z-[100] bg-ink" initial={{ clipPath: "circle(0% at 50% 60%)" }} animate={{ clipPath: "circle(150% at 50% 60%)" }} transition={{ duration: 0.75, ease: [0.76, 0, 0.24, 1] }} />}
      </AnimatePresence>
    </main>
  );
}