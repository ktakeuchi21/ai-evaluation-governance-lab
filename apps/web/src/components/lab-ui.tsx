import type { ReactNode } from "react";

export function Icon({
  name,
  size = 18,
}: {
  name:
    | "arrow"
    | "check"
    | "search"
    | "compare"
    | "clock"
    | "play"
    | "shield"
    | "file";
  size?: number;
}) {
  const paths = {
    arrow: "M5 12h14m-6-6 6 6-6 6",
    check: "m5 12 4 4L19 6",
    search: "m16 16 5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
    compare: "M9 3H3v18h6M15 3h6v18h-6M12 2v20",
    clock: "M12 8v5l3 2M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0",
    play: "m8 4 12 8-12 8V4Z",
    shield: "m12 2 8 3v7c0 5-8 10-8 10S4 17 4 12V5l8-3Zm-5 9 3 3 7-7",
    file: "M14 2H4v20h16V8l-6-6Zm0 0v6h6M8 12h8M8 16h6",
  };
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={paths[name]} />
    </svg>
  );
}
export function PageHeading({
  title,
  action,
}: {
  title: string;
  action?: ReactNode;
}) {
  return (
    <header className="page-heading">
      <div>
        <h1>{title}</h1>
      </div>
      {action && <div className="page-heading-actions">{action}</div>}
    </header>
  );
}
export function Notice({
  children,
  error = false,
}: {
  children: ReactNode;
  error?: boolean;
}) {
  return (
    <div
      className={`notice ${error ? "notice-error" : ""}`}
      role={error ? "alert" : "status"}
    >
      {children}
    </div>
  );
}
export function Loading({
  label = "Loading recorded evidence…",
}: {
  label?: string;
}) {
  return (
    <div className="loading-state" role="status">
      <span className="loading-marker" />
      {label}
    </div>
  );
}
export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "good" | "attention";
}) {
  return <span className={`lab-badge ${tone}`}>{children}</span>;
}
