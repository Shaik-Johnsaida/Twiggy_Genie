import Link from "next/link";

export default function NotFoundPage() {
  return (
    <main className="container" style={{ maxWidth: 560 }}>
      <section className="card" style={{ textAlign: "center", padding: "40px 24px" }}>
        <h1 style={{ fontSize: 40, margin: "0 0 8px" }}>404</h1>
        <h2 style={{ fontSize: 20, margin: "0 0 12px" }}>Page not found</h2>
        <p style={{ color: "var(--muted)", margin: "0 0 24px" }}>
          The page you requested does not exist on Twiggy. Return home or open Genie to continue ordering.
        </p>
        <div style={{ display: "flex", justifyContent: "center", gap: 12, flexWrap: "wrap" }}>
          <Link href="/" className="btn btn-primary">Go home</Link>
          <Link href="/genie/" className="btn btn-secondary">Open Genie</Link>
        </div>
      </section>
    </main>
  );
}
