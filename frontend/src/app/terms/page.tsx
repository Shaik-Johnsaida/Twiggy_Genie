import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Terms and Conditions | Twiggy",
  description: "Usage terms for Twiggy, order confirmation rules, cancellations, and simulated delivery tracking.",
};

export default function TermsPage() {
  return (
    <main className="container" style={{ maxWidth: 780 }}>
      <article className="card">
        <h1 style={{ marginTop: 0 }}>Terms and Conditions</h1>
        <p style={{ color: "var(--muted)", fontSize: 14 }}>
          These terms describe how the Twiggy demo ordering platform behaves.
        </p>

        <h2>Platform Purpose</h2>
        <p>
          Twiggy is an AI-powered food ordering platform built for demonstration and evaluation. All orders, fees, and lifecycle transitions are persisted in the backend database, and delivery progression is driven by an order-status simulator rather than live courier integrations.
        </p>

        <h2>Ordering & Confirmation</h2>
        <p>
          Orders cannot be placed without a valid, unexpired, single-use confirmation ID returned by <code>preview_order</code> and explicit user confirmation. Orders totalling above ₹2,000 require a second explicit confirmation.
        </p>

        <h2>Pricing, Availability & Cancellation</h2>
        <p>
          All item prices, delivery fees (₹30), and totals are computed server-side from the authoritative catalogue. Closed restaurants cannot accept new orders. Orders may be cancelled only while in <code>PLACED</code> or <code>ACCEPTED</code> status.
        </p>

        <h2>Account Responsibilities</h2>
        <p>
          Keep your login credentials and MCP bearer tokens confidential. Each account is responsible for accurately configuring its dietary and allergen preferences.
        </p>

        <h2>Contact</h2>
        <p>
          For support, open an issue on{" "}
          <a
            href="https://github.com/Shaik-Johnsaida/Twiggy_Genie/issues"
            target="_blank"
            rel="noreferrer"
            style={{ textDecoration: "underline" }}
          >
            GitHub Issues
          </a>.
        </p>
      </article>
    </main>
  );
}
