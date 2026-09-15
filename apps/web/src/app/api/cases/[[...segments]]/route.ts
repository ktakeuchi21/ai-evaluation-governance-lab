import "server-only";
import type { NextRequest } from "next/server";

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const json = (body: unknown, status = 200) =>
  Response.json(body, { status, headers: { "Cache-Control": "no-store" } });

async function proxy(
  request: NextRequest,
  context: { params: Promise<{ segments?: string[] }> },
) {
  const { segments = [] } = await context.params;
  const [caseId, action, messageId] = segments;
  const allowed =
    (segments.length === 0 && ["GET", "POST"].includes(request.method)) ||
    (segments.length === 1 && uuid.test(caseId) && request.method === "GET") ||
    (segments.length === 2 &&
      uuid.test(caseId) &&
      ((action === "context" && request.method === "GET") ||
        (["eligibility", "messages"].includes(action) &&
          request.method === "POST"))) ||
    (segments.length === 3 &&
      uuid.test(caseId) &&
      action === "messages" &&
      uuid.test(messageId) &&
      request.method === "GET");
  if (!allowed) return json({ detail: "Unknown case operation." }, 404);

  let body: string | undefined;
  if (request.method === "POST") {
    const origin = request.headers.get("origin");
    // NextURL normalizes loopback IPs to localhost. Preserve the browser's Host
    // header when checking origin; distinct loopback hostnames are not interchangeable.
    const requestOrigin = new URL(request.url);
    requestOrigin.host = request.headers.get("host") || requestOrigin.host;
    if (origin && origin !== requestOrigin.origin) {
      return json({ detail: "Cross-origin writes are not allowed." }, 403);
    }
    if (action !== "eligibility") {
      if (
        !request.headers.get("content-type")?.startsWith("application/json")
      ) {
        return json({ detail: "Use an application/json request." }, 415);
      }
      const reader = request.body?.getReader();
      const chunks: Uint8Array[] = [];
      let size = 0;
      if (reader) {
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          size += value.length;
          if (size > 16384) {
            await reader.cancel();
            return json({ detail: "Request body is too large." }, 413);
          }
          chunks.push(value);
        }
      }
      body = Buffer.concat(chunks).toString("utf8");
    }
  }

  const origin = process.env.ORCHESTRATOR_URL || "http://127.0.0.1:8000";
  const url = new URL(
    `${origin.replace(/\/$/, "")}/cases${segments.length ? "/" + segments.join("/") : ""}`,
  );
  if (segments.length === 0 && request.method === "GET") {
    for (const key of ["limit", "offset"]) {
      const value = request.nextUrl.searchParams.get(key);
      if (value !== null) url.searchParams.set(key, value);
    }
  }
  try {
    const response = await fetch(url, {
      method: request.method,
      body,
      cache: "no-store",
      headers:
        body !== undefined ? { "Content-Type": "application/json" } : undefined,
      signal: AbortSignal.timeout(10000),
    });
    return json(await response.json(), response.status);
  } catch {
    return json(
      {
        detail:
          "The orchestrator is unavailable. Check the backend and try again.",
      },
      503,
    );
  }
}

export const GET = proxy;
export const POST = proxy;
