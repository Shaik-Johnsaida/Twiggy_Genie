"use client";

import { useEffect, useState } from "react";

const REAL_STATS = [
  { target: 120, label: "Restaurants", sub: "Seeded in MongoDB catalogue" },
  { target: 3000, label: "Dishes", sub: "Unique dish IDs (D0001–D3000)" },
  { target: 6, label: "Cities", sub: "Bengaluru to Pune coverage" },
];

function CountUp({ target }: { target: number }) {
  const [val, setVal] = useState(target);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduceMotion) {
      setVal(target);
      return;
    }
    let raf = 0;
    const duration = 900;
    const start = performance.now();
    setVal(0);

    function frame(now: number) {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setVal(Math.round(target * eased));
      if (t < 1) {
        raf = requestAnimationFrame(frame);
      }
    }
    raf = requestAnimationFrame(frame);
    return () => cancelAnimationFrame(raf);
  }, [target]);

  return <span className="tabular">{val.toLocaleString("en-IN")}</span>;
}

export function RealStatsStrip() {
  return (
    <section className="stats-grid" aria-label="Dataset summary">
      {REAL_STATS.map((s) => (
        <div key={s.label} className="stat-card">
          <div className="heading-font gradient-text" style={{ fontSize: 34, fontWeight: 700, lineHeight: 1.1 }}>
            <CountUp target={s.target} />
          </div>
          <div style={{ fontSize: 15, fontWeight: 600, marginTop: 4, color: "var(--ink)" }}>
            {s.label}
          </div>
          <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 2 }}>{s.sub}</div>
        </div>
      ))}
    </section>
  );
}
