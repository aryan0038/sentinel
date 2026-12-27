"use client";
import { useEffect, useRef } from "react";

type Node = { x: number; y: number; z: number; vx: number; vy: number; r: number };
type Pulse = { a: number; b: number; t: number; speed: number; hot: boolean };

/** Ambient cloud-infrastructure network: drifting nodes, faint links, occasional event pulses.
 *  Purely decorative; respects prefers-reduced-motion. */
export default function NetworkCanvas({ density = 1, className }: { density?: number; className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current!;
    const ctx = canvas.getContext("2d")!;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, raf = 0, mx = 0, my = 0, tx = 0, ty = 0;
    let nodes: Node[] = [];
    const pulses: Pulse[] = [];
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = canvas.clientWidth; h = canvas.clientHeight;
      canvas.width = w * dpr; canvas.height = h * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.round(Math.min(110, (w * h) / 15000) * density);
      nodes = Array.from({ length: n }, () => ({ x: Math.random() * w, y: Math.random() * h, z: 0.3 + Math.random() * 0.7,
        vx: (Math.random() - 0.5) * 0.12, vy: (Math.random() - 0.5) * 0.12, r: 0.8 + Math.random() * 1.6 }));
    };
    const onMove = (e: MouseEvent) => { tx = (e.clientX / window.innerWidth - 0.5) * 2; ty = (e.clientY / window.innerHeight - 0.5) * 2; };
    const LINK = 150;
    const frame = () => {
      mx += (tx - mx) * 0.04; my += (ty - my) * 0.04;
      ctx.clearRect(0, 0, w, h);
      for (const n of nodes) {
        if (!reduce) { n.x += n.vx; n.y += n.vy; }
        if (n.x < -20) n.x = w + 20; if (n.x > w + 20) n.x = -20; if (n.y < -20) n.y = h + 20; if (n.y > h + 20) n.y = -20;
      }
      const px = (n: Node) => n.x + mx * 22 * n.z, py = (n: Node) => n.y + my * 22 * n.z;
      for (let i = 0; i < nodes.length; i++) for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j]; const dx = px(a) - px(b), dy = py(a) - py(b); const d = Math.hypot(dx, dy);
        if (d < LINK) { ctx.strokeStyle = `rgba(80,160,210,${(1 - d / LINK) * 0.16 * Math.min(a.z, b.z)})`; ctx.lineWidth = 0.7;
          ctx.beginPath(); ctx.moveTo(px(a), py(a)); ctx.lineTo(px(b), py(b)); ctx.stroke(); }
      }
      for (const n of nodes) { ctx.fillStyle = `rgba(150,215,255,${0.25 + 0.5 * n.z})`; ctx.beginPath(); ctx.arc(px(n), py(n), n.r * n.z, 0, 6.283); ctx.fill(); }
      if (!reduce && Math.random() < 0.05 && pulses.length < 10) {
        const a = Math.floor(Math.random() * nodes.length); let best = -1, bd = LINK;
        for (let k = 0; k < nodes.length; k++) if (k !== a) { const d = Math.hypot(nodes[a].x - nodes[k].x, nodes[a].y - nodes[k].y); if (d < bd) { bd = d; best = k; } }
        if (best >= 0) pulses.push({ a, b: best, t: 0, speed: 0.012 + Math.random() * 0.012, hot: Math.random() < 0.07 });
      }
      for (let i = pulses.length - 1; i >= 0; i--) {
        const p = pulses[i]; p.t += p.speed; if (p.t >= 1) { pulses.splice(i, 1); continue; }
        const a = nodes[p.a], b = nodes[p.b]; const x = px(a) + (px(b) - px(a)) * p.t, y = py(a) + (py(b) - py(a)) * p.t;
        const c = p.hot ? "255,92,92" : "53,208,255";
        const g = ctx.createRadialGradient(x, y, 0, x, y, 9); g.addColorStop(0, `rgba(${c},0.9)`); g.addColorStop(1, `rgba(${c},0)`);
        ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, 9, 0, 6.283); ctx.fill();
      }
      raf = requestAnimationFrame(frame);
    };
    resize(); frame();
    window.addEventListener("resize", resize); window.addEventListener("mousemove", onMove);
    return () => { cancelAnimationFrame(raf); window.removeEventListener("resize", resize); window.removeEventListener("mousemove", onMove); };
  }, [density]);
  return <canvas ref={ref} className={className ?? "absolute inset-0 h-full w-full"} aria-hidden />;
}
