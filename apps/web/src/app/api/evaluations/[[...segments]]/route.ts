import "server-only";
import type { NextRequest } from "next/server";

type Context = { params: Promise<{ segments?: string[] }> };
const id = "[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}";
const readRoutes = new RegExp(
  `^(config|health|runs|runs/${id}|runs/${id}/reviews|runs/${id}/cases/case-prep-[0-9]{2}|datasets/case-prep-(?:holdout-)?v1|jobs/${id})$`,
);
const writeRoutes = {
  POST: new RegExp(`^(jobs|jobs/${id}/cancel)$`),
  PUT: new RegExp(`^runs/${id}/cases/case-prep-[0-9]{2}/review$`),
};
const error = (detail: string, status: number) =>
  Response.json(
    { detail },
    { status, headers: { "Cache-Control": "no-store" } },
  );

async function proxy(request: NextRequest, context: Context) {
  // The proxy is a local-only boundary too: same-origin alone permits DNS rebinding.
  let localHost: URL;
  try {
    localHost = new URL(`http://${request.headers.get("host") || ""}`);
  } catch {
    return error("This evaluation workspace is local only.", 403);
  }
  if (
    !["127.0.0.1", "localhost", "[::1]"].includes(localHost.hostname) ||
    localHost.username ||
    localHost.password
  )
    return error("This evaluation workspace is local only.", 403);
  const path = (await context.params).segments?.join("/") ?? "";
  const method = request.method;
  const allowed =
    method === "GET"
      ? readRoutes.test(path)
      : writeRoutes[method as keyof typeof writeRoutes]?.test(path);
  if (!allowed || request.nextUrl.search)
    return error("Evaluation route not found.", 404);
  if (method !== "GET") {
    const expectedOrigin = new URL(request.url);
    expectedOrigin.host = request.headers.get("host") || expectedOrigin.host;
    if (
      request.headers.get("origin") !== expectedOrigin.origin ||
      request.headers.get("sec-fetch-site") === "cross-site"
    )
      return error("Use this application to submit evaluation actions.", 403);
    if (!request.headers.get("content-type")?.startsWith("application/json"))
      return error("A JSON request is required.", 415);
  }
  let body: string | undefined;
  if (method !== "GET") {
    const reader = request.body?.getReader();
    const chunks: Uint8Array[] = [];
    let length = 0;
    if (reader) {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        length += value.byteLength;
        if (length > 16384) {
          await reader.cancel();
          return error("This request is too large.", 413);
        }
        chunks.push(value);
      }
    }
    body = Buffer.concat(chunks).toString("utf8");
    if (body) {
      try {
        JSON.parse(body);
      } catch {
        return error("A valid JSON request is required.", 400);
      }
    }
  }
  try {
    const base = new URL(
      process.env.EVALUATION_SERVICE_URL || "http://127.0.0.1:8005",
    );
    if (
      !["http:", "https:"].includes(base.protocol) ||
      base.username ||
      base.password ||
      base.search ||
      base.hash
    )
      return error("Evaluation service configuration is invalid.", 503);
    const response = await fetch(new URL(`/${path}`, base), {
      method,
      body: body || undefined,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(15000),
      headers: {
        "Content-Type": "application/json",
        ...(method !== "GET"
          ? { "X-Evaluation-Local": "1", Origin: base.origin }
          : {}),
      },
    });
    if (!response.ok) {
      const safe: Record<number, string> = {
        400: "Check the request and try again.",
        403: "This action is disabled by the local evaluation service.",
        404: "This run or case is not available.",
        409: "Another run is active, or this request conflicts with a previous action. Refresh and try again.",
        422: "Check the selected dataset, limits, and review fields.",
        503: "The evaluation service is not ready. Check its local configuration and try again.",
      };
      return error(
        safe[response.status] ||
          "The evaluation service could not complete this request.",
        response.status >= 500 ? 503 : response.status,
      );
    }
    return Response.json(await response.json(), {
      status: response.status,
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return error(
      "The evaluation service is unavailable. Start it locally and try again.",
      503,
    );
  }
}
export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
