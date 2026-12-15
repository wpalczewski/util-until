import type { components } from "./api-types";

export type MatchOut = components["schemas"]["MatchOut"];
export type RoundSummary = components["schemas"]["RoundSummary"];
export type RoundDetailOut = components["schemas"]["RoundDetailOut"];
export type PlayerOut = components["schemas"]["PlayerOut"];
export type GrenadeOut = components["schemas"]["GrenadeOut"];
export type EventOut = components["schemas"]["EventOut"];
export type TickPlayerOut = components["schemas"]["TickPlayerOut"];

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body?.detail === "string" ? body.detail : res.statusText;
    throw new Error(`${res.status}: ${detail}`);
  }
  return (await res.json()) as T;
}

export function listMatches(): Promise<MatchOut[]> {
  return apiFetch<MatchOut[]>("/matches", { cache: "no-store" });
}

export function uploadDemo(file: File): Promise<MatchOut> {
  const form = new FormData();
  form.append("file", file);
  return apiFetch<MatchOut>("/matches", { method: "POST", body: form });
}

export function listRounds(matchId: string): Promise<RoundSummary[]> {
  return apiFetch<RoundSummary[]>(`/matches/${matchId}/rounds`, { cache: "no-store" });
}

export function getRoundDetail(matchId: string, roundNumber: number): Promise<RoundDetailOut> {
  return apiFetch<RoundDetailOut>(`/matches/${matchId}/rounds/${roundNumber}`, {
    cache: "no-store",
  });
}
