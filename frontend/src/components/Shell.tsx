"use client";

import Link from "next/link";
import { UtensilsCrossed } from "lucide-react";

export function Header() {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link href="/" className="brand-link" aria-label="Twiggy Home">
          <UtensilsCrossed size={20} color="#FFC845" aria-hidden="true" />
          <span>Twiggy</span>
        </Link>
        <nav className="topbar-nav" aria-label="Main navigation">
          <Link href="/genie/">Genie</Link>
          <Link href="/orders/">Orders</Link>
          <Link href="/profile/">Profile</Link>
          <Link href="/login/">Log in</Link>
        </nav>
      </div>
    </header>
  );
}

export function Footer() {
  const year = new Date().getFullYear();
  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div>
          <strong style={{ color: "var(--ink)" }}>Twiggy</strong> · Food ordering powered by verified backend guardrails and MCP tools.
        </div>
        <div className="footer-links">
          <Link href="/genie/">Genie</Link>
          <Link href="/orders/">Orders</Link>
          <Link href="/privacy/">Privacy Policy</Link>
          <Link href="/terms/">Terms</Link>
          <a
            href="https://github.com/Shaik-Johnsaida/Twiggy_Genie/issues"
            target="_blank"
            rel="noreferrer"
          >
            Support
          </a>
          <span>© {year} Twiggy</span>
        </div>
      </div>
    </footer>
  );
}
