"use client";

import { useEffect, useRef } from "react";

type Particle = { x: number; y: number; vx: number; vy: number; r: number };

export function AmbientCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = 0;
    let height = 0;
    let rafId = 0;
    const pointer = { x: -999, y: -999, active: false };
    let particles: Particle[] = [];

    function resize() {
      const rect = parent!.getBoundingClientRect();
      width = Math.max(1, rect.width);
      height = Math.max(1, rect.height);
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas!.width = Math.floor(width * dpr);
      canvas!.height = Math.floor(height * dpr);
      canvas!.style.width = `${width}px`;
      canvas!.style.height = `${height}px`;
      ctx!.setTransform(dpr, 0, 0, dpr, 0, 0);

      const count = width < 520 ? 18 : 30;
      particles = Array.from({ length: count }, (_, i) => ({
        x: ((i * 73.13) % 100) * 0.01 * width,
        y: ((i * 41.79) % 100) * 0.01 * height,
        vx: reduceMotion ? 0 : (Math.sin(i * 1.9) * 0.16),
        vy: reduceMotion ? 0 : (Math.cos(i * 2.3) * 0.14),
        r: (i % 3) + 1.6,
      }));
    }

    function draw() {
      if (!ctx) return;
      const styles = getComputedStyle(document.documentElement);
      const primary = styles.getPropertyValue("--primary").trim();
      const accent = styles.getPropertyValue("--accent").trim();
      const isDark = document.documentElement.getAttribute("data-theme") === "dark";

      ctx.clearRect(0, 0, width, height);

      // Soft cursor-following aura (subtle, non-distracting).
      if (pointer.active) {
        const g = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 200);
        g.addColorStop(0, isDark ? "rgba(157,136,255,0.16)" : "rgba(109,74,255,0.10)");
        g.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, width, height);
      }

      if (!reduceMotion) {
        for (const p of particles) {
          p.x += p.vx;
          p.y += p.vy;
          if (p.x < 8 || p.x > width - 8) p.vx *= -1;
          if (p.y < 8 || p.y > height - 8) p.vy *= -1;
        }
      }

      // Faint constellation lines
      ctx.lineWidth = 1;
      for (let i = 0; i < particles.length; i++) {
        for (let j = i + 1; j < particles.length; j++) {
          const a = particles[i];
          const b = particles[j];
          const d = Math.hypot(a.x - b.x, a.y - b.y);
          if (d < 130) {
            ctx.globalAlpha = (1 - d / 130) * (isDark ? 0.22 : 0.14);
            ctx.strokeStyle = primary;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
      }

      // Subtle floating dots
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        ctx.globalAlpha = isDark ? 0.35 : 0.24;
        ctx.fillStyle = i % 3 === 0 ? accent : primary;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;

      if (!reduceMotion) {
        rafId = requestAnimationFrame(draw);
      }
    }

    function onMove(e: PointerEvent) {
      const rect = parent!.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
      pointer.active = true;
      if (reduceMotion) draw();
    }

    function onLeave() {
      pointer.active = false;
      if (reduceMotion) draw();
    }

    const ro = new ResizeObserver(() => {
      resize();
      if (reduceMotion) draw();
    });
    ro.observe(parent);
    parent.addEventListener("pointermove", onMove);
    parent.addEventListener("pointerleave", onLeave);

    resize();
    draw();

    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      parent.removeEventListener("pointermove", onMove);
      parent.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return <canvas ref={canvasRef} className="hero-canvas-bg" aria-hidden="true" />;
}
