import { useEffect, useState } from "react";
import { ParticleRing } from "./ParticleRing";

/**
 * The cycle drawn as a bangle: one full turn is one cycle.
 * Rani pink = her period days, haldi = the window her next period is expected in,
 * the bead = today. Draws itself once on load (skipped for reduced motion).
 */
export interface BangleProps {
  day: number | null;            // cycle day today (1-based), null without records
  cycleLength: number;           // expected length in days
  periodDays: number;            // typical bleeding days
  windowStart?: number | null;   // days after the last start
  windowEnd?: number | null;
  size?: number;
  particles?: boolean;           // dot ring that reacts to the pointer (off for reduced motion)
}

const R = 100;
const reduceMotion = () => typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export function CycleBangle({ day, cycleLength, periodDays, windowStart, windowEnd, size = 260, particles = false }: BangleProps) {
  const dots = particles && !reduceMotion();
  const total = Math.max(cycleLength, day ?? 0, windowEnd ?? 0, 21);
  const [drawn, setDrawn] = useState(reduceMotion());
  const [shown, setShown] = useState(reduceMotion() || day === null ? day ?? 0 : 0);

  useEffect(() => {
    if (reduceMotion()) return;
    const raf = requestAnimationFrame(() => setDrawn(true));
    if (day === null) return () => cancelAnimationFrame(raf);
    const startT = performance.now();
    let id = 0;
    const tick = (t: number) => {
      const k = Math.min(1, (t - startT) / 1100);
      setShown(Math.round(day * (1 - Math.pow(1 - k, 3))));
      if (k < 1) id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      cancelAnimationFrame(id);
    };
  }, [day]);

  const seg = (from: number, to: number) => ({
    strokeDasharray: drawn ? `${Math.max(0, to - from)} ${total}` : `0 ${total}`,
    strokeDashoffset: -from,
  });
  const beadAngle = day === null ? 0 : ((Math.min(day, total) - 0.5) / total) * 2 * Math.PI - Math.PI / 2;
  const bx = 130 + R * Math.cos(beadAngle);
  const by = 130 + R * Math.sin(beadAngle);
  const ticks = Array.from({ length: Math.floor(total / 7) }, (_, i) => ((i + 1) * 7) / total);
  const arc = "transition-[stroke-dasharray] duration-[1100ms] ease-[cubic-bezier(.22,1,.36,1)]";

  return (
    <div className="relative mx-auto aspect-square w-full touch-pan-y select-none" style={{ maxWidth: size }}>
    {dots && <ParticleRing day={day} total={total} periodDays={periodDays} windowStart={windowStart} windowEnd={windowEnd} />}
    <svg viewBox="0 0 260 260" width="100%" height="100%" className="pointer-events-none relative" role="img" aria-label={day === null ? "Cycle ring, no periods logged yet" : `Cycle ring: day ${day} of about ${cycleLength}`}>
      <defs>
        <filter id="bead-glow" x="-1" y="-1" width="3" height="3">
          <feGaussianBlur stdDeviation="5" />
        </filter>
      </defs>
      <g transform="rotate(-90 130 130)" fill="none" strokeLinecap="round">
        {!dots && <circle cx="130" cy="130" r={R} stroke="rgba(255,255,255,0.1)" strokeWidth="16" />}
        {day !== null && !dots && (
          <>
            <circle cx="130" cy="130" r={R} pathLength={total} stroke="rgba(226,186,208,0.35)" strokeWidth="16" className={arc} style={seg(0, Math.min(day, total))} />
            {windowStart != null && windowEnd != null && (
              <circle cx="130" cy="130" r={R} pathLength={total} stroke="#e8a33d" strokeWidth="16" className={arc} style={{ ...seg(windowStart, windowEnd + 1), transitionDelay: "250ms" }} />
            )}
            <circle cx="130" cy="130" r={R} pathLength={total} stroke="#d4317a" strokeWidth="16" className={arc} style={seg(0, periodDays)} />
          </>
        )}
        {ticks.map((t) => {
          const a = t * 2 * Math.PI;
          return <line key={t} x1={130 + 116 * Math.cos(a)} y1={130 + 116 * Math.sin(a)} x2={130 + 121 * Math.cos(a)} y2={130 + 121 * Math.sin(a)} stroke="rgba(255,255,255,0.35)" strokeWidth="2" />;
        })}
      </g>
      {day !== null && (
        <g className="transition-opacity delay-700 duration-500" style={{ opacity: drawn ? 1 : 0 }}>
          <circle cx={bx} cy={by} r="12" fill="#d4317a" opacity="0.7" filter="url(#bead-glow)" />
          <circle cx={bx} cy={by} r="9" fill="#fff" stroke="#d4317a" strokeWidth="3.5" />
        </g>
      )}
      <text x="130" y="112" textAnchor="middle" className="fill-plum-200" style={{ font: "500 15px Mukta, sans-serif" }}>
        {day === null ? "no periods yet" : "day"}
      </text>
      {day !== null && (
        <>
          <text x="130" y="162" textAnchor="middle" className="fill-white" style={{ font: "600 64px 'Bricolage Grotesque Variable', sans-serif", letterSpacing: "-0.04em" }}>
            {shown}
          </text>
          <text x="130" y="186" textAnchor="middle" className="fill-plum-200" style={{ font: "400 14px Mukta, sans-serif" }}>
            of about {cycleLength}
          </text>
        </>
      )}
    </svg>
    </div>
  );
}
