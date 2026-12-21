import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import { RefreshButton } from "@/components/refresh-button";
import Link from "next/link";
import { Icon } from "@/components/lab-ui";
import { getSystemStatus, type ComponentStatus } from "@/lib/status";

export const dynamic = "force-dynamic";

const labels = {
  healthy: "Healthy",
  unavailable: "Unavailable",
  disabled: "Disabled",
  configured_not_connected: "Not connected",
  mock: "Test mode",
  not_implemented: "Not available",
} as const;

function Status({ item }: { item?: ComponentStatus }) {
  const good = item?.status === "healthy" || item?.status === "mock";
  return (
    <span
      className={`inline-flex items-center gap-2 text-sm font-medium ${good ? "text-emerald-800" : "text-slate-700"}`}
    >
      <span
        aria-hidden="true"
        className={`h-2 w-2 rounded-full ${good ? "bg-emerald-600" : "bg-slate-400"}`}
      />
      {item ? labels[item.status] : "Unknown"}
    </span>
  );
}

export default async function Dashboard() {
  const status = await getSystemStatus();
  const cards = [
    ["PostgreSQL", status?.database],
    ["Case AI provider", status?.ai_provider],
    ["Databricks", status?.databricks],
    ["MLflow", status?.mlflow],
  ] as const;
  const services = [
    ["orchestrator", "Cases"],
    ["payer-simulator", "Eligibility"],
    ["ehr-simulator", "Patient records"],
    ["document-simulator", "Documents"],
    ["communications-simulator", "Messages"],
  ] as const;
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            System overview
          </h1>
        </div>
        <div className="page-heading-actions">
          <WalkthroughButton tour={walkthroughs.overview} />
          <RefreshButton />
        </div>
      </div>
      <section
        className="overview-feature"
        data-walkthrough="overview-evaluations"
      >
        <div>
          <h2>Evaluation workbench</h2>
          <p>
            Compare Foundry outputs against sources and save your assessments.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link href="/pharma" className="lab-button primary">
              Explore the pharma lab <Icon name="arrow" size={16} />
            </Link>
            <Link href="/evaluations" className="lab-button primary">
              Open evaluation workbench
              <Icon name="arrow" size={16} />
            </Link>
          </div>
        </div>
        <ol className="workflow-steps">
          <li className="workflow-step">
            <span>01</span>
            <div>
              <strong>Inspect a scenario</strong>
              <p>
                Source availability, patient identity, and conflicting requests.
              </p>
            </div>
          </li>
          <li className="workflow-step">
            <span>02</span>
            <div>
              <strong>Compare the prompts</strong>
              <p>
                Recorded outputs with checks, latency, and token cost estimates.
              </p>
            </div>
          </li>
          <li className="workflow-step">
            <span>03</span>
            <div>
              <strong>Record your judgment</strong>
              <p>Assess usefulness, support for claims, and conciseness.</p>
            </div>
          </li>
        </ol>
      </section>
      {!status && (
        <div
          role="status"
          className="mt-6 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900"
        >
          Service status is unavailable. Refresh to try again.
        </div>
      )}
      <div
        className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        data-walkthrough="overview-connections"
      >
        {cards.map(([name, item]) => (
          <section
            key={name}
            className="rounded-lg border border-slate-200 bg-white p-5"
          >
            <h2 className="mb-4 text-sm font-semibold">{name}</h2>
            <Status item={item} />
          </section>
        ))}
      </div>
      <section
        className="mt-8 overflow-hidden rounded-lg border border-slate-200 bg-white"
        data-walkthrough="overview-services"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <h2 className="font-semibold">Service health</h2>
          <p className="text-sm text-slate-600">
            {status ? `Overall: ${status.status}` : "Overall: unknown"}
          </p>
        </div>
        <ul className="divide-y divide-slate-100">
          {services.map(([name, label]) => (
            <li
              key={name}
              className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"
            >
              <span className="text-sm">{label}</span>
              <Status item={status?.services[name]} />
            </li>
          ))}
        </ul>
      </section>
      <div className="mt-6 flex flex-wrap justify-between gap-3 text-sm leading-6 text-slate-600">
        {status && (
          <p>
            Checked{" "}
            <time dateTime={status.checked_at}>
              {new Date(status.checked_at)
                .toISOString()
                .replace("T", " ")
                .replace(/\.\d+Z$/, " UTC")}
            </time>
          </p>
        )}
      </div>
    </>
  );
}
