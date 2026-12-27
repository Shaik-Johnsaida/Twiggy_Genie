"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Terminal, UtensilsCrossed } from "lucide-react";
import { AmbientCanvas } from "@/components/AmbientCanvas";
import { RealStatsStrip } from "@/components/RealStatsStrip";

const EXAMPLES = [
  "Something spicy vegetarian under ₹300 in 30 minutes, no peanuts",
  "Light Jain lunch under ₹350",
  "Show me highly rated desserts under ₹200",
];

const QUICK_PICKS = [
  { label: "South Indian", count: "18", query: "South Indian dishes under ₹350" },
  { label: "North Indian", count: "15", query: "North Indian dinner under ₹350" },
  { label: "Chinese", count: "15", query: "Chinese noodles or fried rice under ₹300" },
  { label: "Street Food", count: "15", query: "Street food snacks under ₹200" },
  { label: "Healthy", count: "15", query: "Healthy light meal under ₹350" },
  { label: "Seafood", count: "15", query: "Fresh seafood under ₹450" },
  { label: "Biryani", count: "14", query: "Spicy biryani under ₹400" },
  { label: "Desserts", count: "13", query: "Highly rated desserts under ₹200" },
  { label: "Masala Dosa", count: "dish", query: "Masala Dosa under ₹350" },
  { label: "Paneer", count: "dish", query: "Spicy paneer dish under ₹350" },
  { label: "Jain", count: "diet", query: "Jain-friendly lunch under ₹350" },
];

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

const MCP_TOOLS = [
  "search_restaurants",
  "get_menu",
  "add_to_cart",
  "view_cart",
  "preview_order",
  "place_order",
  "track_order",
  "cancel_order",
];

export default function HomePage() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [typedText, setTypedText] = useState("");
  const [exampleIdx, setExampleIdx] = useState(0);

  useEffect(() => {
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const target = EXAMPLES[exampleIdx];
    if (reduceMotion) {
      setTypedText(target);
      return;
    }
    let pos = 0;
    let deleting = false;
    let timer = 0;

    function tick() {
      if (!deleting) {
        pos += 1;
        setTypedText(target.slice(0, pos));
        if (pos >= target.length) {
          deleting = true;
          timer = window.setTimeout(tick, 1800);
          return;
        }
        timer = window.setTimeout(tick, 34);
      } else {
        pos -= 2;
        setTypedText(target.slice(0, Math.max(0, pos)));
        if (pos <= 0) {
          setExampleIdx((i) => (i + 1) % EXAMPLES.length);
          return;
        }
        timer = window.setTimeout(tick, 18);
      }
    }

    timer = window.setTimeout(tick, 220);
    return () => window.clearTimeout(timer);
  }, [exampleIdx]);

  function go(text: string) {
    const q = text.trim();
    if (!q) {
      router.push("/genie/");
      return;
    }
    router.push(`/genie/?q=${encodeURIComponent(q)}`);
  }

  return (
    <main className="container">
      <section className="hero-shell">
        <AmbientCanvas />
        <div className="hero-foreground">
          <div>
            <div className="eyebrow hero-rise">
              <UtensilsCrossed size={14} aria-hidden="true" />
              Twiggy Genie · AI Food Ordering over MCP
            </div>
            <h1
              className="hero-rise gradient-text"
              style={{
                fontSize: "clamp(32px, 4.6vw, 48px)",
                lineHeight: 1.08,
                margin: "0 0 14px",
              }}
            >
              Order safely in plain language.
            </h1>
            <p
              className="hero-rise-delay"
              style={{
                color: "var(--muted)",
                margin: "0 0 16px",
                fontSize: 16,
                maxWidth: 560,
              }}
            >
              Tell Genie what you feel like eating. Every allergen, diet, open-status, budget and confirmation check runs in backend code over the exact same 8 MCP tools used by external AI assistants.
            </p>

            <button
              type="button"
              className="chip-btn"
              style={{ marginBottom: 14, textAlign: "left", maxWidth: "100%", overflowWrap: "anywhere" }}
              onClick={() => setPrompt(EXAMPLES[exampleIdx])}
              title="Click to use this example"
            >
              <span style={{ color: "var(--accent-ink)", fontWeight: 700, marginRight: 6 }}>Try:</span>
              <span>{typedText}</span>
              <span className="typed-caret" aria-hidden="true" />
            </button>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                go(prompt);
              }}
              style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 16 }}
            >
              <input
                className="input"
                style={{ flex: "1 1 240px" }}
                aria-label="What would you like to eat?"
                placeholder="Click a cuisine pill or type your craving"
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
              />
              <button type="submit" className="btn btn-primary">
                Ask Genie <ArrowRight size={16} aria-hidden="true" />
              </button>
            </form>

            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <Link href="/signup/" className="btn btn-secondary btn-sm">
                Create free account
              </Link>
              <Link href="/login/" className="btn btn-secondary btn-sm">
                Log in
              </Link>
            </div>
          </div>

          <div className="explore-panel">
            <div style={{ fontWeight: 700, fontSize: 15, color: "var(--ink)" }}>
              Explore cuisines &amp; dishes
            </div>
            <div style={{ fontSize: 13, color: "var(--muted)", marginTop: 2 }}>
              Tap any pill to fill your Genie prompt
            </div>
            <div className="explore-pills">
              {QUICK_PICKS.map((item) => (
                <button
                  key={item.label}
                  type="button"
                  className="explore-pill"
                  onClick={() => setPrompt(item.query)}
                >
                  <span>{item.label}</span>
                  <span className="explore-count">{item.count}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      <RealStatsStrip />

      <section className="city-strip" aria-label="Cities served">
        {CITIES.map((city) => (
          <div key={city} className="city-tile">
            {city}
          </div>
        ))}
      </section>

      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))", gap: 14 }}>
        <div className="step-card">
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--primary)" }}>
            01 · SEARCH
          </div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Natural language to real filters</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Say what you want in plain English. Genie calls <code>search_restaurants</code> and shows real dishes with ratings, spice levels and allergens.
          </p>
        </div>
        <div className="step-card" style={{ borderTopColor: "var(--accent)" }}>
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--accent-ink)" }}>
            02 · PROTECT
          </div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Guardrails in backend code</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Even if an AI tries to ignore rules, PostgreSQL and MongoDB block unsafe allergens, closed kitchens and cart mismatches.
          </p>
        </div>
        <div className="step-card">
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--primary)" }}>
            03 · CONFIRM
          </div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Preview, yes, then track</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Every order requires an expiring, user-bound confirmation ID and an explicit yes before advancing from PLACED to DELIVERED.
          </p>
        </div>
      </section>

      <section className="mcp-band">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
          <div>
            <div style={{ display: "inline-flex", alignItems: "center", gap: 6, color: "var(--accent-ink)", fontSize: 12, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em" }}>
              <Terminal size={14} aria-hidden="true" />
              Remote MCP Server · Streamable HTTP
            </div>
            <h2 style={{ margin: "6px 0 6px", fontSize: 24 }}>
              Connect Claude, Cursor or MCP Inspector
            </h2>
            <p style={{ margin: 0, color: "var(--muted)", fontSize: 14, maxWidth: 640 }}>
              Same 8 typed tools with real Pydantic <code>outputSchema</code>, per-user Bearer authentication from <code>POST /api/eval/token</code>, served directly at <code>/mcp</code>.
            </p>
          </div>
          <Link href="/genie/" className="btn btn-primary">
            Try Genie now
          </Link>
        </div>
        <div className="tool-grid">
          {MCP_TOOLS.map((t) => (
            <div key={t} className="tool-chip">
              {t}
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}
