"use client";

import { WalkthroughButton } from "@/components/walkthrough";
import { walkthroughs } from "@/lib/walkthroughs";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  caseRequest,
  timestamp,
  type CaseDetail,
  type Eligibility,
  type Message,
} from "@/lib/cases";

export function CaseWorkspace({ caseId }: { caseId: string }) {
  const [data, setData] = useState<CaseDetail | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [refresh, setRefresh] = useState(0);
  const [eligibility, setEligibility] = useState<Eligibility | null>(null);
  const [eligibilityError, setEligibilityError] = useState("");
  const [checking, setChecking] = useState(false);
  const [recipient, setRecipient] = useState("syn-provider-001");
  const [body, setBody] = useState("");
  const [recording, setRecording] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const [messageError, setMessageError] = useState("");
  const request = useRef<{ key: string; requestId: string } | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    caseRequest<CaseDetail>(`/${caseId}/context`, { signal: controller.signal })
      .then((context) => {
        setData(context);
        setLoading(false);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) {
          setError(
            cause instanceof Error ? cause.message : "Unable to load case.",
          );
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, [caseId, refresh]);

  function reloadCase() {
    setLoading(true);
    setError("");
    setRefresh((value) => value + 1);
  }

  async function checkEligibility() {
    setChecking(true);
    setEligibility(null);
    setEligibilityError("");
    try {
      setEligibility(
        await caseRequest<Eligibility>(`/${caseId}/eligibility`, {
          method: "POST",
        }),
      );
    } catch (cause) {
      setEligibilityError(
        cause instanceof Error ? cause.message : "Eligibility check failed.",
      );
    } finally {
      setChecking(false);
    }
  }

  async function recordMessage(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (recording) return;
    const key = JSON.stringify([caseId, recipient, body]);
    if (request.current?.key !== key)
      request.current = { key, requestId: crypto.randomUUID() };
    setRecording(true);
    setMessage(null);
    setMessageError("");
    try {
      setMessage(
        await caseRequest<Message>(`/${caseId}/messages`, {
          method: "POST",
          body: JSON.stringify({
            request_id: request.current.requestId,
            recipient_id: recipient,
            body,
          }),
        }),
      );
    } catch (cause) {
      const detail =
        cause instanceof Error
          ? cause.message
          : "Recording could not be confirmed.";
      setMessageError(
        detail + " Retry without changing the recipient or message.",
      );
    } finally {
      setRecording(false);
    }
  }

  const actionClass =
    "min-h-11 rounded-md bg-sky-800 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-950 disabled:opacity-50";
  return (
    <section>
      <Link
        href="/cases"
        className="inline-block min-h-11 py-2 text-sm text-sky-800 underline underline-offset-4"
      >
        Back to cases
      </Link>
      <div className="flex flex-wrap items-start justify-between gap-5">
        <h1 className="text-3xl font-semibold tracking-tight">
          {data?.patient.patient
            ? `${data.patient.patient.first_name} ${data.patient.patient.last_name}`
            : "Case detail"}
        </h1>
        <div className="page-heading-actions">
          <WalkthroughButton tour={walkthroughs.case} />
        </div>
      </div>
      <p className="mt-3 break-all font-mono text-sm text-slate-600">
        {caseId}
      </p>

      {loading ? (
        <p role="status" className="mt-8">
          Loading case…
        </p>
      ) : error ? (
        <div
          role="alert"
          className="mt-8 rounded-lg border border-amber-300 bg-amber-50 p-6"
        >
          <h2 className="font-semibold">Case could not be loaded</h2>
          <p className="mt-2">{error}</p>
          <button
            onClick={reloadCase}
            className="mt-4 min-h-11 rounded border border-slate-400 bg-white px-4"
          >
            Try again
          </button>
        </div>
      ) : (
        data && (
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <section
              className="rounded-lg border border-slate-200 bg-white p-6"
              data-walkthrough="case-patient"
            >
              <h2 className="text-lg font-semibold">Patient and case</h2>
              <dl className="mt-4 grid gap-3 text-sm">
                <div>
                  <dt className="text-slate-600">Patient ID</dt>
                  <dd>{data.case.patient_id}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">Case status</dt>
                  <dd className="capitalize">
                    {data.case.status.replaceAll("_", " ")}
                  </dd>
                </div>
                {data.patient.patient && (
                  <div>
                    <dt className="text-slate-600">Date of birth</dt>
                    <dd>{data.patient.patient.date_of_birth}</dd>
                  </div>
                )}
                <div>
                  <dt className="text-slate-600">Created</dt>
                  <dd>{timestamp(data.case.created_at)}</dd>
                </div>
                <div>
                  <dt className="text-slate-600">Updated</dt>
                  <dd>{timestamp(data.case.updated_at)}</dd>
                </div>
              </dl>
              {data.patient.status !== "available" && (
                <p role="status" className="mt-4 text-sm text-amber-900">
                  Patient information {data.patient.status.replaceAll("_", " ")}
                  . {data.patient.detail}
                </p>
              )}
            </section>
            <section
              className="rounded-lg border border-slate-200 bg-white p-6"
              data-walkthrough="case-documents"
            >
              <h2 className="text-lg font-semibold">Documents</h2>
              {data.documents.status !== "available" ? (
                <div role="status" className="mt-4 text-sm text-amber-900">
                  <p>
                    {data.documents.status === "not_found"
                      ? "No document record exists for this patient."
                      : "Document service unavailable."}{" "}
                    {data.documents.detail}
                  </p>
                  <button
                    onClick={reloadCase}
                    className="mt-3 min-h-11 rounded border border-amber-500 px-4"
                  >
                    Reload case information
                  </button>
                </div>
              ) : data.documents.documents?.length === 0 ? (
                <p className="mt-4 text-sm text-slate-600">
                  No documents are stored for this registered patient.
                </p>
              ) : (
                <ul className="mt-4 space-y-4">
                  {data.documents.documents?.map((document) => (
                    <li
                      key={document.document_id}
                      className="border-l-2 border-slate-200 pl-4"
                    >
                      <h3 className="font-medium">{document.title}</h3>
                      <p className="mt-1 text-xs text-slate-600">
                        {document.document_id}
                      </p>
                      <p className="mt-2 text-sm leading-6 text-slate-600">
                        {document.content}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section
              className="rounded-lg border border-slate-200 bg-white p-6"
              data-walkthrough="case-eligibility"
            >
              <h2 className="text-lg font-semibold">Eligibility</h2>
              <button
                onClick={checkEligibility}
                disabled={checking}
                aria-busy={checking}
                className={actionClass + " mt-4"}
              >
                {checking ? "Checking…" : "Check eligibility"}
              </button>
              {eligibilityError && (
                <p role="alert" className="mt-4 text-sm text-amber-900">
                  {eligibilityError}
                </p>
              )}
              {eligibility && (
                <div
                  role="status"
                  className="mt-5 border-t border-slate-200 pt-4"
                >
                  <p className="font-semibold capitalize">
                    {eligibility.eligibility}
                  </p>
                  <details className="mt-3 text-sm text-slate-600">
                    <summary className="cursor-pointer font-medium">
                      Result details
                    </summary>
                    <p className="mt-2 leading-6">{eligibility.message}</p>
                    {eligibility.fixture_version && (
                      <p className="mt-2 text-xs">
                        Source version: {eligibility.fixture_version}
                      </p>
                    )}
                  </details>
                </div>
              )}
            </section>
            <section
              className="rounded-lg border border-slate-200 bg-white p-6"
              data-walkthrough="case-message"
            >
              <h2 className="text-lg font-semibold">Record a message</h2>
              <form onSubmit={recordMessage} className="mt-4 space-y-4">
                <label className="block text-sm font-medium">
                  Recipient ID
                  <input
                    value={recipient}
                    onChange={(event) => {
                      setRecipient(event.target.value);
                      setMessage(null);
                    }}
                    pattern="syn-[a-z0-9][a-z0-9-]{0,63}"
                    maxLength={68}
                    required
                    disabled={recording}
                    className="mt-2 block min-h-11 w-full rounded border border-slate-400 px-3 font-normal"
                  />
                </label>
                <label className="block text-sm font-medium">
                  Message body
                  <textarea
                    value={body}
                    placeholder="Write a message…"
                    onChange={(event) => {
                      setBody(event.target.value);
                      setMessage(null);
                    }}
                    maxLength={2000}
                    required
                    rows={4}
                    disabled={recording}
                    className="mt-2 block w-full rounded border border-slate-400 p-3 font-normal"
                  />
                </label>
                <button
                  disabled={recording || message !== null}
                  aria-busy={recording}
                  className={actionClass}
                >
                  {recording
                    ? "Recording…"
                    : message
                      ? "Message recorded"
                      : "Record message"}
                </button>
              </form>
              {messageError && (
                <p role="alert" className="mt-4 text-sm text-amber-900">
                  {messageError}
                </p>
              )}
              {message && (
                <div
                  role="status"
                  className="mt-5 border-t border-slate-200 pt-4 text-sm"
                >
                  <p className="font-semibold">Message recorded</p>
                  <p className="mt-2 break-all font-mono text-xs">
                    Receipt: {message.message_id}
                  </p>
                  <p className="mt-2 text-slate-600">
                    Saved {timestamp(message.created_at)}
                  </p>
                </div>
              )}
            </section>
          </div>
        )
      )}
    </section>
  );
}
