import "server-only";
import type { components } from "./schema";

export type SystemStatus = components["schemas"]["SystemStatus"];
export type ComponentStatus = components["schemas"]["ComponentStatus"];

export async function getSystemStatus(): Promise<SystemStatus | null> {
  try {
    const origin = process.env.ORCHESTRATOR_URL || "http://127.0.0.1:8000";
    const response = await fetch(`${origin.replace(/\/$/, "")}/system/status`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return null;
    return (await response.json()) as SystemStatus;
  } catch {
    return null;
  }
}
