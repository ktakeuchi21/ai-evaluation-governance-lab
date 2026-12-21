"use client";

import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import Link from "next/link";
import { useEffect, useState } from "react";
import { caseRequest, timestamp, type CasePage } from "@/lib/cases";

export function CasesList() {
  const [data, setData] = useState<CasePage | null>(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(true);
  const [offset, setOffset] = useState(0);
  const [refresh, setRefresh] = useState(0);
  const limit = 10;

  useEffect(() => {
    const controller = new AbortController();
    caseRequest<CasePage>(`?limit=${limit}&offset=${offset}`, {
      signal: controller.signal,
    })
      .then((page) => {
        setData(page);
        setPending(false);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(
            cause instanceof Error ? cause.message : "Unable to load cases.",
          );
          setPending(false);
        }
      });
    return () => controller.abort();
  }, [offset, refresh]);

  function loadPage(nextOffset = offset) {
    setPending(true);
    setError("");
    setOffset(nextOffset);
    setRefresh((value) => value + 1);
  }

  return (
    <section aria-busy={pending}>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <h1 className="text-3xl font-semibold tracking-tight">Cases</h1>
        <div className="page-heading-actions">
          <WalkthroughButton tour={walkthroughs.cases} />
        </div>
      </div>
      {pending ? (
        <p
          role="status"
          className="mt-8 rounded-lg border border-slate-200 bg-white p-6"
        >
          Loading cases…
        </p>
      ) : error ? (
        <div
          role="alert"
          className="mt-8 rounded-lg border border-amber-300 bg-amber-50 p-6"
        >
          <h2 className="font-semibold">Cases could not be loaded</h2>
          <p className="mt-2">{error}</p>
          <button
            onClick={() => loadPage()}
            className="mt-4 min-h-11 rounded border border-slate-400 bg-white px-4"
          >
            Try again
          </button>
        </div>
      ) : (
        data && (
          <>
            {data.items.length === 0 ? (
              <div className="mt-8 rounded-lg border border-dashed border-slate-300 bg-white p-8">
                <h2 className="font-semibold">
                  {data.total === 0 ? "No cases yet" : "No cases on this page"}
                </h2>
                {data.total > 0 && (
                  <p className="mt-2 text-slate-600">
                    Go to the previous page.
                  </p>
                )}
              </div>
            ) : (
              <ul
                className="mt-8 divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white"
                data-walkthrough="cases-list"
              >
                {data.items.map(({ case: item, patient }, index) => (
                  <li key={item.case_id} className="p-5">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <Link
                          href={`/cases/${item.case_id}`}
                          className="inline-block min-h-11 py-2 font-semibold text-sky-800 underline decoration-sky-300 underline-offset-4 hover:text-sky-950"
                        >
                          {patient.patient
                            ? `${patient.patient.first_name} ${patient.patient.last_name}`
                            : item.patient_id}
                        </Link>
                        <p className="break-all font-mono text-xs text-slate-600">
                          {item.case_id}
                        </p>
                      </div>
                      <span
                        className="rounded border border-slate-300 px-3 py-1 text-sm capitalize"
                        data-walkthrough={
                          index === 0 ? "cases-status" : undefined
                        }
                      >
                        {item.status.replaceAll("_", " ")}
                      </span>
                    </div>
                    <p className="mt-3 text-sm text-slate-600">
                      Patient {item.patient_id} · Created{" "}
                      {timestamp(item.created_at)} · Updated{" "}
                      {timestamp(item.updated_at)}
                    </p>
                    {patient.status !== "available" && (
                      <p className="mt-2 text-sm text-amber-900">
                        Patient information{" "}
                        {patient.status.replaceAll("_", " ")}. {patient.detail}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            )}
            <nav
              aria-label="Case pagination"
              data-walkthrough="cases-pagination"
              className="mt-5 flex flex-wrap items-center justify-between gap-4 text-sm"
            >
              <p>
                {data.total} cases
                {data.items.length > 0
                  ? ` · Showing ${offset + 1}–${offset + data.items.length}`
                  : ""}
              </p>
              <div className="flex gap-3">
                <button
                  disabled={offset === 0}
                  onClick={() => loadPage(Math.max(0, offset - limit))}
                  className="min-h-11 rounded border border-slate-300 bg-white px-4 disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  disabled={offset + limit >= data.total}
                  onClick={() => loadPage(offset + limit)}
                  className="min-h-11 rounded border border-slate-300 bg-white px-4 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </nav>
          </>
        )
      )}
    </section>
  );
}
