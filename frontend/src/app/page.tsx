"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Check,
  Clock,
  Lock,
  ReceiptText,
  ShieldCheck,
  Terminal,
  UtensilsCrossed,
} from "lucide-react";

const EXAMPLES = [
  "Something spicy vegetarian under ₹300 in 30 minutes, no peanuts",
  "Light Jain lunch under ₹350",
  "Show me highly rated desserts under ₹200",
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
      {/* Split Editorial Hero */}
      <section className="hero-split">
        <div className="hero-surface">
          <div className="eyebrow">
            <UtensilsCrossed size={14} aria-hidden="true" />
            120 restaurants · 3,000 dishes · 6 cities
          </div>
          <h1
            style={{
              fontSize: "clamp(30px, 4.2vw, 42px)",
              lineHeight: 1.12,
              margin: "0 0 14px",
              color: "var(--ink)",
            }}
          >
            Tell Genie what you feel like eating. It respects your diet, allergies and budget.
          </h1>
          <p
            style={{
              color: "var(--muted)",
              margin: "0 0 22px",
              fontSize: 16,
              maxWidth: 580,
            }}
          >
            Ask in plain language. Every allergen, diet, open-status, budget and confirmation check runs in backend code over the exact same MCP tools used by external AI assistants.
          </p>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              go(prompt);
            }}
            style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}
          >
            <input
              className="input"
              style={{ flex: "1 1 240px", borderWidth: 1.5 }}
              aria-label="What would you like to eat?"
              placeholder="e.g. spicy veg dinner under ₹350, no dairy"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
            />
            <button type="submit" className="btn btn-primary">
              Ask Genie <ArrowRight size={16} aria-hidden="true" />
            </button>
          </form>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {EXAMPLES.map((ex) => (
              <button key={ex} type="button" className="chip-btn" onClick={() => go(ex)}>
                {ex}
              </button>
            ))}
          </div>

          <div style={{ marginTop: 22, display: "flex", gap: 10, flexWrap: "wrap" }}>
            <Link href="/signup/" className="btn btn-secondary btn-sm">
              Create free account
            </Link>
            <Link href="/login/" className="btn btn-secondary btn-sm">
              Log in
            </Link>
          </div>
        </div>

        {/* Signature Order Ticket Preview */}
        <div className="ticket-card" aria-label="How the live order ticket protects you">
          <div className="ticket-head">
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8, fontWeight: 700, fontSize: 15 }}>
              <ReceiptText size={16} color="#FFC845" aria-hidden="true" />
              Live Order Ticket
            </span>
            <span style={{ fontSize: 12, color: "#FFC845", fontWeight: 600 }}>Backend-verified</span>
          </div>
          <div className="ticket-body">
            <div style={{ fontSize: 13, color: "var(--muted)", marginBottom: 10 }}>
              Every Genie chat fills your real kitchen ticket step by step:
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 9, fontSize: 14 }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span className="diet-marker diet-veg">
                  <span className="diet-box" aria-hidden="true"><span className="diet-dot" /></span>
                </span>
                <span><strong>Diet lock:</strong> veg, jain, eggetarian or nonveg</span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <ShieldCheck size={15} color="#18794E" aria-hidden="true" />
                <span><strong>Allergen gate:</strong> checked separately from diet</span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Clock size={15} color="#C2410C" aria-hidden="true" />
                <span><strong>Real ETA:</strong> prep time + Haversine travel</span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Lock size={15} color="#16241D" aria-hidden="true" />
                <span><strong>Single-use ID:</strong> required before any order</span>
              </div>
            </div>

            <div className="ticket-perf" />

            <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, fontWeight: 600, marginBottom: 6 }}>
              <span>Above ₹2,000 protection</span>
              <span style={{ color: "var(--brand)" }}>2-step confirm</span>
            </div>
            <div className="budget-bar">
              <div className="budget-fill" style={{ width: "68%", background: "var(--highlight)" }} />
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, color: "var(--veg)", marginTop: 10 }}>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <Check size={13} aria-hidden="true" /> Prompt-injection descriptions stripped from MCP
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <Check size={13} aria-hidden="true" /> Closed restaurants blocked at checkout
              </span>
            </div>
            <Link href="/genie/" className="btn btn-primary" style={{ width: "100%", marginTop: 14 }}>
              Open Genie workspace <ArrowRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>

      {/* Real 6-City Coverage Strip */}
      <section className="city-strip" aria-label="Cities served">
        {CITIES.map((city) => (
          <div key={city} className="city-tile">
            {city}
          </div>
        ))}
      </section>

      {/* How It Works */}
      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))", gap: 14 }}>
        <div className="step-card">
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--brand)" }}>01 · SEARCH</div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Natural language to real filters</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Say what you want in plain English. Genie calls <code>search_restaurants</code> and shows real dishes with ratings, spice levels and allergens.
          </p>
        </div>
        <div className="step-card" style={{ borderLeftColor: "var(--veg)" }}>
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--veg)" }}>02 · PROTECT</div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Guardrails in backend code</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Even if an AI tries to ignore rules, PostgreSQL and MongoDB block unsafe allergens, closed kitchens and cart mismatches.
          </p>
        </div>
        <div className="step-card" style={{ borderLeftColor: "var(--ink)" }}>
          <div className="tabular" style={{ fontSize: 12, fontWeight: 700, color: "var(--ink)" }}>03 · CONFIRM</div>
          <h2 style={{ fontSize: 20, margin: "6px 0" }}>Preview, yes, then track</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Every order requires an expiring, user-bound confirmation ID and an explicit yes before moving through PLACED to DELIVERED.
          </p>
        </div>
      </section>

      {/* MCP Developer Band */}
      <section className="mcp-band">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, flexWrap: "wrap" }}>
          <div>
            <div style={{ display: "inline-flex", alignItems: "center", gap: 6, color: "#FFC845", fontSize: 12, fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.06em" }}>
              <Terminal size={14} aria-hidden="true" />
              Remote MCP Server · Streamable HTTP
            </div>
            <h2 style={{ margin: "6px 0 6px", fontSize: 24 }}>
              Connect Claude, Cursor or MCP Inspector
            </h2>
            <p style={{ margin: 0, color: "#c9d6ce", fontSize: 14, maxWidth: 640 }}>
              Same 8 typed tools, per-user Bearer authentication from <code>POST /api/eval/token</code>, served directly at <code>/mcp</code>.
            </p>
          </div>
          <Link href="/genie/" className="btn btn-secondary" style={{ background: "#FFC845", color: "#16241D", borderColor: "#FFC845" }}>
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
