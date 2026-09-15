"use client";
export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section role="alert">
      <h1 className="text-2xl font-semibold">This page could not load</h1>
      <button onClick={reset} className="mt-4 min-h-11 rounded border px-4">
        Try again
      </button>
    </section>
  );
}
