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
    "A personal educational sandbox for synthetic healthcare agent evaluation.",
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
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5">
            <Link href="/" className="text-lg font-semibold tracking-tight">
              AI Evaluation & Governance Lab
            </Link>
            <span className="rounded-md border border-slate-300 px-3 py-1 text-xs font-semibold uppercase tracking-wider">
              Synthetic data only
            </span>
          </div>
          <Navigation />
        </header>
        <main id="main" className="mx-auto min-h-[65vh] max-w-6xl px-6 py-10">
          {children}
        </main>
        <footer className="mx-auto max-w-6xl border-t border-slate-200 px-6 py-6 text-sm text-slate-600">
          Personal educational & portfolio project. No real patient data or
          production healthcare integrations.
        </footer>
      </body>
    </html>
  );
}
