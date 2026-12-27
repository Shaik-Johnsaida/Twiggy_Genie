import Link from "next/link";

export default function HomePage() {
  return (
    <main className="container">
      <section className="card" style={{ padding: 32 }}>
        <h1 style={{ fontSize: 36, margin: "0 0 12px" }}>
          Tell Genie what you feel like eating. It respects your diet, allergies and budget.
        </h1>
        <p style={{ color: "var(--muted)", margin: "0 0 24px", maxWidth: 640 }}>
          Search 120 restaurants and 3,000 dishes across 6 Indian cities. Every allergen,
          diet, budget, and confirmation check runs in backend code over the same 8 MCP
          tools used by external AI assistants.
        </p>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <Link href="/genie" className="btn btn-primary">
            Open Genie Chat
          </Link>
          <Link href="/signup" className="btn btn-secondary">
            Create Account
          </Link>
          <Link href="/login" className="btn btn-secondary">
            Log In
          </Link>
        </div>
      </section>
    </main>
  );
}
