"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Clock, Search } from "lucide-react";

const EXAMPLES = [
  "Something spicy vegetarian under ₹300 in 30 minutes, no peanuts",
  "Light Jain lunch under ₹350",
  "Show me highly rated desserts under ₹200",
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
      <section className="card" style={{ padding: "36px 28px", marginBottom: 20 }}>
        <h1 style={{ fontSize: "clamp(28px, 4vw, 40px)", lineHeight: 1.15, margin: "0 0 12px", maxWidth: 760 }}>
          Tell Genie what you feel like eating. It respects your diet, allergies and budget.
        </h1>
        <p style={{ color: "var(--muted)", margin: "0 0 24px", maxWidth: 620, fontSize: 16 }}>
          Order from 120 restaurants and 3,000 dishes across Bengaluru, Mumbai, Delhi, Hyderabad, Chennai and Pune. Every safety check and confirmation runs in backend code over the same 8 MCP tools.
        </p>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            go(prompt);
          }}
          style={{ display: "flex", gap: 8, maxWidth: 660, flexWrap: "wrap", marginBottom: 14 }}
        >
          <input
            className="input"
            style={{ flex: "1 1 260px" }}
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
      </section>

      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 14 }}>
        <div className="card">
          <ShieldCheck size={20} color="#18794E" aria-hidden="true" />
          <h2 style={{ fontSize: 18, margin: "10px 0 6px" }}>Backend-enforced guardrails</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            Allergens, diet compatibility, open status and budget checks run server-side before every cart update and order placement.
          </p>
        </div>
        <div className="card">
          <Clock size={20} color="#C2410C" aria-hidden="true" />
          <h2 style={{ fontSize: 18, margin: "10px 0 6px" }}>Honest ETAs and tracking</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            ETAs combine dish prep time with distance-based travel. Orders move cleanly through PLACED to DELIVERED via the simulator.
          </p>
        </div>
        <div className="card">
          <Search size={20} color="#16241D" aria-hidden="true" />
          <h2 style={{ fontSize: 18, margin: "10px 0 6px" }}>Remote MCP interoperable</h2>
          <p style={{ margin: 0, fontSize: 14, color: "var(--muted)" }}>
            External AI assistants connect to the exact same 8 tools at <code>/mcp</code> with per-user Bearer authentication.
          </p>
        </div>
      </section>

      <div style={{ marginTop: 20, display: "flex", gap: 12, flexWrap: "wrap" }}>
        <Link href="/signup/" className="btn btn-primary">Create an account</Link>
        <Link href="/login/" className="btn btn-secondary">Log in</Link>
      </div>
    </main>
  );
}
