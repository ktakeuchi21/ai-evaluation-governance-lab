import type { Metadata } from "next";
import Link from "next/link";
import { Navigation } from "@/components/navigation";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "AI Evaluation & Governance Lab",
    template: "%s | AI Evaluation Lab",
  },
  description:
    "Compare AI responses, review evidence, and track evaluation results.",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:bg-white focus:p-4"
        >
          Skip to content
        </a>
        <header className="site-header">
          <div className="brand-row">
            <Link href="/" className="brand">
              <span className="brand-mark" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
              <span>
                AI Evaluation
                <span className="brand-subtitle">& Governance Lab</span>
              </span>
            </Link>
          </div>
          <Navigation />
        </header>
        <main id="main" className="site-main">
          {children}
        </main>
      </body>
    </html>
  );
}
