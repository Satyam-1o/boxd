import type { FilmCard, JobStatus, Recommendation } from "./types";

// Same-origin by default (Vite proxies /api to the backend in dev).
const API_BASE = import.meta.env.VITE_API_URL ?? "";

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function startAnalyze(profile: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile }),
  });
  return json<JobStatus>(res);
}

export async function startExportAnalyze(file: File): Promise<JobStatus> {
  const body = new FormData();
  body.append("file", file);
  const res = await fetch(`${API_BASE}/api/analyze/export`, {
    method: "POST",
    body,
  });
  return json<JobStatus>(res);
}

export async function getJob(jobId: string): Promise<JobStatus> {
  const res = await fetch(`${API_BASE}/api/analyze/${jobId}`);
  return json<JobStatus>(res);
}

export async function searchJobFilms(
  jobId: string,
  query: string,
): Promise<FilmCard[]> {
  const params = new URLSearchParams({ q: query, limit: "60" });
  const res = await fetch(
    `${API_BASE}/api/analyze/${jobId}/films?${params.toString()}`,
  );
  return json<FilmCard[]>(res);
}

export async function refreshRecommendations(
  jobId: string,
): Promise<Recommendation[]> {
  const seed = Math.floor(Math.random() * 1_000_000_000);
  const res = await fetch(
    `${API_BASE}/api/analyze/${jobId}/recommendations?seed=${seed}`,
    { method: "POST" },
  );
  const data = await json<{ recommendations: Recommendation[] }>(res);
  return data.recommendations;
}
