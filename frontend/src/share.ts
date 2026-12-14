import type { AnalyzeResult, FilmCard } from "./types";

/** Everything the Wrapped card needs, decoupled from the full analysis. */
export interface WrappedView {
  username: string;
  displayName?: string | null;
  memberSince?: string | null;
  films: number;
  avgRating?: number | null;
  hours?: number | null;
  liked?: number | null;
  streak?: number | null;
  topGenre?: string | null;
  topDirector?: string | null;
  topActor?: string | null;
  year: number;
  thisYear: number;
  posters: { url?: string | null; title: string }[];
}

export function buildWrappedView(
  result: AnalyzeResult,
  favorites: FilmCard[] = result.favorite_films,
): WrappedView {
  const { profile, stats } = result;
  const year = new Date().getFullYear();
  const thisYear =
    stats.watches_by_year.find((y) => y.label === String(year))?.count ??
    profile.this_year ??
    0;
  return {
    username: profile.username,
    displayName: profile.display_name,
    memberSince: profile.member_since,
    films: stats.films_watched,
    avgRating: stats.avg_rating,
    hours: stats.total_hours,
    liked: stats.liked_count,
    streak: stats.longest_streak,
    topGenre: stats.top_genres[0]?.label,
    topDirector: stats.top_directors[0]?.label,
    topActor: stats.top_actors[0]?.label,
    year,
    thisYear,
    posters: favorites.slice(0, 4).map((f) => ({ url: f.poster_url, title: f.title })),
  };
}

function toBase64(input: string): string {
  const bytes = new TextEncoder().encode(input);
  let binary = "";
  for (const b of bytes) binary += String.fromCharCode(b);
  return btoa(binary);
}

function fromBase64(input: string): string {
  const binary = atob(input);
  const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(bytes);
}

export function encodeWrapped(view: WrappedView): string {
  const compact = {
    u: view.username,
    n: view.displayName ?? undefined,
    m: view.memberSince ?? undefined,
    f: view.films,
    r: view.avgRating ?? undefined,
    h: view.hours ?? undefined,
    l: view.liked ?? undefined,
    s: view.streak ?? undefined,
    g: view.topGenre ?? undefined,
    d: view.topDirector ?? undefined,
    a: view.topActor ?? undefined,
    y: view.year,
    t: view.thisYear,
    p: view.posters.map((p) => [p.url ?? null, p.title]),
  };
  const b64 = toBase64(JSON.stringify(compact));
  return b64.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function decodeWrapped(code: string): WrappedView | null {
  try {
    const padded = code.replace(/-/g, "+").replace(/_/g, "/");
    const withPad = padded + "=".repeat((4 - (padded.length % 4)) % 4);
    const data = JSON.parse(fromBase64(withPad));
    if (!data || typeof data.u !== "string") return null;
    return {
      username: data.u,
      displayName: data.n ?? null,
      memberSince: data.m ?? null,
      films: data.f ?? 0,
      avgRating: data.r ?? null,
      hours: data.h ?? null,
      liked: data.l ?? null,
      streak: data.s ?? null,
      topGenre: data.g ?? null,
      topDirector: data.d ?? null,
      topActor: data.a ?? null,
      year: data.y ?? new Date().getFullYear(),
      thisYear: data.t ?? 0,
      posters: Array.isArray(data.p)
        ? data.p.map((pair: [string | null, string]) => ({ url: pair[0], title: pair[1] }))
        : [],
    };
  } catch {
    return null;
  }
}

export function readWrappedFromLocation(): WrappedView | null {
  if (typeof window === "undefined") return null;
  const q = new URLSearchParams(window.location.search).get("w");
  if (q) {
    const v = decodeWrapped(q);
    if (v) return v;
  }
  const match = window.location.hash.match(/wrapped=([^&]+)/);
  return match ? decodeWrapped(match[1]) : null;
}

export function wrappedLink(view: WrappedView): string {
  // Points at the backend OG page, which serves link-preview tags and then
  // redirects into the app.
  const base = window.location.origin;
  return `${base}/w?w=${encodeWrapped(view)}`;
}