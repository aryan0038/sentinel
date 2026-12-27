"use client";
import { motion } from "framer-motion";
import Link from "next/link";
import { usePathname } from "next/navigation";
import clsx from "clsx";
import { useState } from "react";

const ITEMS = [
  { href: "/overview", n: "01", l: "Overview" }, { href: "/replay", n: "02", l: "Live replay" }, { href: "/upload", n: "03", l: "Upload logs" },
  { href: "/evidence", n: "04", l: "Evidence" }, { href: "/limitations", n: "05", l: "Limitations" },
];

export default function Nav() {
  const path = usePathname();
  const [open, setOpen] = useState(false);
  return (
    <header className="pointer-events-none fixed inset-x-0 top-4 z-50 flex justify-center px-4">
      <nav aria-label="Primary" className="pointer-events-auto flex w-full max-w-[920px] items-center justify-between rounded-2xl border border-line2/70 bg-ink/70 px-3 py-2 shadow-2xl backdrop-blur-xl">
        <Link href="/" className="flex items-center gap-2.5 pl-2 pr-4" aria-label="SENTINEL home">
          <span className="relative flex h-6 w-6 items-center justify-center rounded-md border border-cyan/50"><span className="h-2 w-2 rounded-sm bg-cyan" /></span>
          <span className="font-display text-[13px] font-semibold tracking-[0.3em]">SENTINEL</span>
        </Link>
        <ul className="hidden items-center gap-0.5 md:flex">
          {ITEMS.map((it) => {
            const active = path.startsWith(it.href);
            return (
              <li key={it.href} className="relative">
                <Link href={it.href} className={clsx("relative block rounded-xl px-3.5 py-2 text-[13px] transition-colors", active ? "text-text" : "text-mute hover:text-text")}>
                  {active && <motion.span layoutId="nav-active" className="absolute inset-0 rounded-xl border border-line2 bg-panel2" transition={{ type: "spring", stiffness: 400, damping: 34 }} />}
                  <span className="relative z-10 flex items-center gap-2"><span className="font-mono text-[9.5px] text-dim">{it.n}</span>{it.l}</span>
                  {active && <motion.span layoutId="nav-dot" className="absolute -bottom-0.5 left-1/2 h-px w-6 -translate-x-1/2 bg-cyan shadow-[0_0_8px_#35D0FF]" />}
                </Link>
              </li>
            );
          })}
        </ul>
        <button className="rounded-lg border border-line2 px-3 py-1.5 text-xs text-mute md:hidden" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Toggle menu">Menu</button>
        {open && (
          <motion.ul initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="absolute left-4 right-4 top-[calc(100%+8px)] rounded-2xl border border-line2 bg-ink/95 p-2 backdrop-blur-xl md:hidden">
            {ITEMS.map((it) => (
              <li key={it.href}><Link href={it.href} onClick={() => setOpen(false)} className={clsx("block rounded-xl px-4 py-3 text-sm", path.startsWith(it.href) ? "bg-panel2 text-text" : "text-mute")}>
                <span className="mr-3 font-mono text-[10px] text-dim">{it.n}</span>{it.l}</Link></li>
            ))}
          </motion.ul>
        )}
      </nav>
    </header>
  );
}
