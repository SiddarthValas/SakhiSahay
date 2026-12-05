import { useEffect, useRef } from "react";

/**
 * The cycle ring drawn as a few thousand dots. Each dot keeps its colour
 * (period days, likely window, days gone, days to come) and springs back home
 * after the pointer pushes it away. A tap sends a ripple through the ring.
 * Coordinates are in the 260-unit space the SVG ring uses.
 */
export interface ParticleRingProps {
  day: number | null;
  total: number;
  periodDays: number;
  windowStart?: number | null;
  windowEnd?: number | null;
}

const R = 100;
const C = 130;
const COUNT = 5600;
const REACH = 46;

type Colour = 0 | 1 | 2 | 3;
// period, likely window, elapsed, still to come
const FILL = ["#f04a95", "#f0b14e", "rgba(240,190,218,0.55)", "rgba(255,255,255,0.16)"];

function gauss() {
  return (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
}

export function ParticleRing({ day, total, periodDays, windowStart, windowEnd }: ParticleRingProps) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const el = canvas.current;
    const host = wrap.current?.parentElement;
    if (!el || !host) return;
    const ctx = el.getContext("2d");
    if (!ctx) return;

    // particles: home angle/radius, position, velocity, size, colour group
    const n = COUNT;
    const th = new Float32Array(n), hr = new Float32Array(n);
    const x = new Float32Array(n), y = new Float32Array(n);
    const vx = new Float32Array(n), vy = new Float32Array(n);
    const sz = new Float32Array(n), ph = new Float32Array(n);
    const col = new Uint8Array(n);
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      th[i] = a;
      hr[i] = R + gauss() * 10;
      sz[i] = 0.45 + Math.random() * Math.random() * 1.35;
      ph[i] = Math.random() * Math.PI * 2;
      const d = (a / (Math.PI * 2)) * total;
      let c: Colour = 3;
      if (day !== null) {
        if (d < periodDays) c = 0;
        else if (windowStart != null && windowEnd != null && d >= windowStart && d < windowEnd + 1) c = 1;
        else if (d < day) c = 2;
      } else c = 3;
      col[i] = c;
      // start scattered around the ring, then gather
      const s = 30 + Math.random() * 170;
      const b = Math.random() * Math.PI * 2;
      x[i] = C + s * Math.cos(b);
      y[i] = C + s * Math.sin(b);
    }

    let scale = 1, dpr = 1;
    const resize = () => {
      const w = el.clientWidth;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      el.width = Math.round(w * dpr);
      el.height = Math.round(w * dpr);
      scale = (w * dpr) / 260;
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);

    const ptr = { x: -999, y: -999, on: false };
    const toLocal = (e: PointerEvent) => {
      const r = el.getBoundingClientRect();
      return { x: ((e.clientX - r.left) / r.width) * 260, y: ((e.clientY - r.top) / r.height) * 260 };
    };
    const move = (e: PointerEvent) => {
      const p = toLocal(e);
      ptr.x = p.x; ptr.y = p.y; ptr.on = true;
    };
    const leave = () => { ptr.on = false; };
    const tap = (e: PointerEvent) => {
      const p = toLocal(e);
      for (let i = 0; i < n; i++) {
        const dx = x[i] - p.x, dy = y[i] - p.y;
        const d = Math.hypot(dx, dy) || 1;
        const f = Math.max(0, 1 - d / 160) * 9;
        vx[i] += (dx / d) * f;
        vy[i] += (dy / d) * f;
      }
    };
    host.addEventListener("pointermove", move);
    host.addEventListener("pointerdown", tap);
    host.addEventListener("pointerleave", leave);

    let visible = true;
    const io = new IntersectionObserver(([en]) => {
      visible = en.isIntersecting;
      if (visible && !raf) raf = requestAnimationFrame(frame);
    });
    io.observe(el);

    const t0 = performance.now();
    let raf = 0;
    const frame = (now: number) => {
      raf = 0;
      if (!visible) return;
      const t = (now - t0) / 1000;
      const gather = Math.min(1, t / 1.6);
      const k = 0.012 + 0.03 * gather;       // spring gets stiffer as the ring forms
      const damp = 0.86;
      for (let i = 0; i < n; i++) {
        const breathe = Math.sin(t * 1.3 + th[i] * 5 + ph[i]) * 1.1;
        const rr = hr[i] + breathe;
        const hx = C + rr * Math.sin(th[i]);
        const hy = C - rr * Math.cos(th[i]);
        let ax = (hx - x[i]) * k;
        let ay = (hy - y[i]) * k;
        if (ptr.on) {
          const dx = x[i] - ptr.x, dy = y[i] - ptr.y;
          const d2 = dx * dx + dy * dy;
          if (d2 < REACH * REACH) {
            const d = Math.sqrt(d2) || 1;
            const f = (1 - d / REACH) ** 2 * 2.2;
            ax += (dx / d) * f - (dy / d) * f * 0.35;  // push out with a slight swirl
            ay += (dy / d) * f + (dx / d) * f * 0.35;
          }
        }
        vx[i] = (vx[i] + ax) * damp;
        vy[i] = (vy[i] + ay) * damp;
        x[i] += vx[i];
        y[i] += vy[i];
      }
      ctx.clearRect(0, 0, el.width, el.height);
      // soft glow under period and window dots
      ctx.globalCompositeOperation = "lighter";
      for (let g = 3; g >= 0; g--) {
        ctx.fillStyle = FILL[g];
        ctx.beginPath();
        for (let i = 0; i < n; i++) {
          if (col[i] !== g) continue;
          const tw = 0.75 + 0.25 * Math.sin(t * 2.4 + ph[i] * 3);
          const s = sz[i] * scale * (g < 2 ? 1.15 : 1) * tw;
          const px = x[i] * scale, py = y[i] * scale;
          ctx.moveTo(px + s, py);
          ctx.arc(px, py, s, 0, Math.PI * 2);
        }
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
      raf = requestAnimationFrame(frame);
    };
    raf = requestAnimationFrame(frame);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      host.removeEventListener("pointermove", move);
      host.removeEventListener("pointerdown", tap);
      host.removeEventListener("pointerleave", leave);
    };
  }, [day, total, periodDays, windowStart, windowEnd]);

  return (
    <div ref={wrap} className="absolute inset-0" aria-hidden>
      <canvas ref={canvas} className="size-full" />
    </div>
  );
}
