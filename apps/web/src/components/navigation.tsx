"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const pages = [
  ["/", "Overview"],
  ["/cases", "Cases"],
  ["/runs", "Runs"],
  ["/evaluations", "Evaluations"],
  ["/governance", "Governance"],
] as const;

export function Navigation() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Main navigation"
      className="mx-auto flex max-w-6xl flex-wrap gap-x-2 px-4"
    >
      {pages.map(([href, label]) => (
        <Link
          key={href}
          href={href}
          aria-current={pathname === href ? "page" : undefined}
          className={`min-h-11 border-b-2 px-3 py-3 text-sm font-medium hover:bg-slate-100 ${pathname === href ? "border-sky-700 text-sky-800" : "border-transparent text-slate-600"}`}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
