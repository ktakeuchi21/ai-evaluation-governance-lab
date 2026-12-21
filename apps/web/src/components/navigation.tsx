"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const pages = [
  ["/", "Overview"],
  ["/pharma", "Pharma lab"],
  ["/cases", "Cases"],
  ["/evaluations", "Evaluations"],
  ["/runs", "Runs"],
  ["/governance", "Governance"],
] as const;

export function Navigation() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main navigation" className="main-navigation">
      {pages.map(([href, label]) => (
        <Link
          key={href}
          href={href}
          aria-current={
            (href === "/" ? pathname === href : pathname.startsWith(href))
              ? "page"
              : undefined
          }
          className="navigation-link"
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
