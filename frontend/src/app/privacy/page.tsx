import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Privacy Policy | Twiggy",
  description: "How Twiggy handles account details, diet preferences, allergens, orders, and LLM requests.",
};

export default function PrivacyPage() {
  return (
    <main className="container" style={{ maxWidth: 780 }}>
      <article className="card">
        <h1 style={{ marginTop: 0 }}>Privacy Policy</h1>
        <p style={{ color: "var(--muted)", fontSize: 14 }}>
          This policy reflects how the Twiggy application actually collects and stores data.
        </p>

        <h2>Information We Collect</h2>
        <p>
          When you create an account, Twiggy stores your name, email address, hashed password (bcrypt), city, delivery address, dietary preference, allergen list, and default budget. We also store your cart items, order confirmations, orders, and order-status history.
        </p>

        <h2>How Your Data Is Used</h2>
        <p>
          Your diet, allergen, and budget preferences are enforced strictly by the backend API and MCP tools to block unsafe dishes and compute server-side totals. Your delivery address is used only when preparing and placing orders for your account.
        </p>

        <h2>Storage & Third-Party Services</h2>
        <ul>
          <li><strong>PostgreSQL (Neon):</strong> Stores user accounts, profiles, carts, order confirmations, orders, and status history.</li>
          <li><strong>MongoDB Atlas:</strong> Stores the restaurant and menu catalogue.</li>
          <li><strong>Google Gemini API:</strong> Receives your chat messages and profile constraints (city, diet, allergens, budget) to select ordering tools when you chat with Genie. Passwords and authentication tokens are never sent to the LLM.</li>
          <li><strong>Browser localStorage:</strong> Stores your session bearer token locally so you remain signed in.</li>
        </ul>

        <h2>Security & Isolation</h2>
        <p>
          Every cart, order, and confirmation ID is scoped to your authenticated user ID derived server-side from your bearer token. No user can read or modify another user&apos;s cart or orders.
        </p>

        <h2>Contact</h2>
        <p>
          Questions about this policy can be reported via{" "}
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
