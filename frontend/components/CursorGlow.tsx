"use client";
import { useEffect, useRef } from "react";

/** Soft spotlight that follows a fine pointer. Hidden on touch devices. */
export default function CursorGlow() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!window.matchMedia("(pointer: fine)").matches) return;
    const el = ref.current!; let x = 0, y = 0, cx = 0, cy = 0, raf = 0;
    const move = (e: MouseEvent) => { x = e.clientX; y = e.clientY; el.style.opacity = "1"; };
    const tick = () => { cx += (x - cx) * 0.12; cy += (y - cy) * 0.12; el.style.transform = `translate(${cx - 220}px, ${cy - 220}px)`; raf = requestAnimationFrame(tick); };
    window.addEventListener("mousemove", move); tick();
    return () => { window.removeEventListener("mousemove", move); cancelAnimationFrame(raf); };
  }, []);
  return <div ref={ref} aria-hidden className="pointer-events-none fixed left-0 top-0 z-0 h-[440px] w-[440px] rounded-full opacity-0 transition-opacity duration-500"
    style={{ background: "radial-gradient(circle, rgba(53,208,255,0.07), transparent 65%)" }} />;
}
