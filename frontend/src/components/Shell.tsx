"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Moon, Sun, UtensilsCrossed } from "lucide-react";

export function Header() {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    if (current === "dark" || current === "light") {
      setDark(current === "dark");
    } else {
      const prefers = window.matchMedia("(prefers-color-scheme: dark)").matches;
      setDark(prefers);
      document.documentElement.setAttribute("data-theme", prefers ? "dark" : "light");
    }
  }, []);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    const val = next ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", val);
    try {
      localStorage.setItem("twiggy_theme", val);
    } catch {
      // ignore storage quota/privacy errors
    }
  }

  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link href="/" className="brand-link" aria-label="Twiggy Home">
          <span className="brand-mark" aria-hidden="true">
            <UtensilsCrossed size={16} />
          </span>
          <span>Twiggy</span>
        </Link>
        <nav className="topbar-nav" aria-label="Main navigation">
          <Link href="/genie/">Genie</Link>
          <Link href="/orders/">Orders</Link>
          <Link href="/profile/">Profile</Link>
          <Link href="/login/">Log in</Link>
          <button
            type="button"
            className="theme-toggle-btn"
            onClick={toggleTheme}
            aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
            title={dark ? "Switch to light mode" : "Switch to dark mode"}
          >
            {dark ? <Sun size={17} aria-hidden="true" /> : <Moon size={17} aria-hidden="true" />}
          </button>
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
