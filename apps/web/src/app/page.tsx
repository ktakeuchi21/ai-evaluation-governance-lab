import { RefreshButton } from "@/components/refresh-button";
import { getSystemStatus, type ComponentStatus } from "@/lib/status";

export const dynamic = "force-dynamic";

const labels = {
  healthy: "Healthy",
  unavailable: "Unavailable",
  disabled: "Disabled",
  configured_not_connected: "Configured · not connected",
  mock: "Local mock",
  not_implemented: "Adapter not implemented",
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
    ["AI provider", status?.ai_provider],
    ["Databricks", status?.databricks],
    ["MLflow", status?.mlflow],
  ] as const;
  const serviceNames = [
    "orchestrator",
    "payer-simulator",
    "ehr-simulator",
    "document-simulator",
    "communications-simulator",
  ];
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <div>
          <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-sky-800">
            Synthetic sandbox · Milestone 2
          </p>
          <h1 className="text-3xl font-semibold tracking-tight">
            System overview
          </h1>
          <p className="mt-3 max-w-2xl leading-7 text-slate-600">
            Service readiness for the synthetic healthcare sandbox.
          </p>
        </div>
        <RefreshButton />
      </div>
      {!status && (
        <div
          role="status"
          className="mt-6 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900"
        >
          The orchestrator could not be reached. Start the backend services,
          then refresh to check their status.
        </div>
      )}
      <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map(([name, item]) => (
          <section
            key={name}
            className="rounded-lg border border-slate-200 bg-white p-5"
          >
            <h2 className="mb-4 text-sm font-semibold">{name}</h2>
            <Status item={item} />
            <p className="mt-3 text-sm leading-6 text-slate-600">
              {item?.detail ?? "Waiting for an orchestrator status response."}
            </p>
          </section>
        ))}
      </div>
      <section className="mt-8 overflow-hidden rounded-lg border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <h2 className="font-semibold">Service health</h2>
          <p className="text-sm text-slate-600">
            {status ? `Environment: ${status.status}` : "Environment: unknown"}
          </p>
        </div>
        <ul className="divide-y divide-slate-100">
          {serviceNames.map((name) => (
            <li
              key={name}
              className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"
            >
              <span className="text-sm">{name.replaceAll("-", " ")}</span>
              <Status item={status?.services[name]} />
            </li>
          ))}
        </ul>
      </section>
      <div className="mt-6 flex flex-wrap justify-between gap-3 text-sm leading-6 text-slate-600">
        <p>
          Agent execution, evaluation, and approval workflows are planned for
          later milestones.
        </p>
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
