"use client";
import { motion } from "framer-motion";

/** Semi-circle threat gauge, 0-100. */
export default function Gauge({ value, label }: { value: number; label: string }) {
  const R = 78, C = Math.PI * R;
  const v = Math.max(0, Math.min(100, value));
  const color = v > 60 ? "#FF5C5C" : v > 25 ? "#F4B740" : "#35D0FF";
  return (
    <div className="relative mx-auto w-[210px]" role="img" aria-label={`${label}: ${Math.round(v)} out of 100`}>
      <svg viewBox="0 0 200 118" className="w-full">
        <path d="M 22 104 A 78 78 0 0 1 178 104" fill="none" stroke="#161D28" strokeWidth="12" strokeLinecap="round" />
        <motion.path d="M 22 104 A 78 78 0 0 1 178 104" fill="none" stroke={color} strokeWidth="12" strokeLinecap="round"
          strokeDasharray={C} animate={{ strokeDashoffset: C * (1 - v / 100), stroke: color }} transition={{ type: "spring", stiffness: 60, damping: 16 }}
          style={{ filter: `drop-shadow(0 0 6px ${color}66)` }} />
        {[0, 25, 50, 75, 100].map((t) => {
          const a = Math.PI * (1 - t / 100); const x1 = 100 + 90 * Math.cos(a), y1 = 104 - 90 * Math.sin(a), x2 = 100 + 96 * Math.cos(a), y2 = 104 - 96 * Math.sin(a);
          return <line key={t} x1={x1} y1={y1} x2={x2} y2={y2} stroke="#2A3445" strokeWidth="1.5" />;
        })}
      </svg>
      <div className="absolute inset-x-0 bottom-1 text-center">
        <div className="font-display text-4xl font-medium tabular-nums" style={{ color }}>{Math.round(v)}</div>
        <div className="eyebrow mt-0.5 text-[9.5px]">{label}</div>
      </div>
    </div>
  );
}
