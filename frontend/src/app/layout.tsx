import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy | AI-Powered Food Ordering",
  description:
    "Tell Genie what you feel like eating. It respects your diet, allergies, and budget using real backend checks and MCP tools.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="topbar">
          <Link href="/" style={{ fontWeight: 700, fontSize: 18 }}>
            Twiggy
          </Link>
          <nav className="topbar-nav">
            <Link href="/genie">Genie</Link>
            <Link href="/login">Login</Link>
            <Link href="/signup">Sign Up</Link>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
