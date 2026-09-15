import type { components } from "./schema";

export type CasePage = components["schemas"]["CasePage"];
export type CaseDetail = components["schemas"]["CaseDetail"];
export type Eligibility = components["schemas"]["EligibilityResponse"];
export type Message = components["schemas"]["MessageRecord"];

export async function caseRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await fetch(`/api/cases${path}`, {
    ...options,
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const data = await response.json();
  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "The request could not be completed.",
    );
  }
  return data as T;
}

export function timestamp(value: string) {
  return new Date(value).toLocaleString();
}
