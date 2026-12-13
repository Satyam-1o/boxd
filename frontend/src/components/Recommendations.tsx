import { useState } from "react";
import { refreshRecommendations } from "../api";
import { Poster, Reveal, Section, SourceBadge } from "./ui";
import type { Recommendation } from "../types";

export function Recommendations({
  items,
  available,
  note,
  jobId,
}: {
  items: Recommendation[];
  available: boolean;
  note?: string | null;
  jobId?: string;
}) {
  const [recs, setRecs] = useState<Recommendation[]>(items);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!available) {
    return (
      <Section title="recommended for you" className="mt-16">
        <p className="text-sm text-fg-muted">
          {note ?? "recommendations are not available right now."}
        </p>
      </Section>
    );
  }

  const refresh = async () => {
    if (!jobId || loading) return;
    setLoading(true);
    setError(null);
    try {
      const next = await refreshRecommendations(jobId);
      if (next.length) setRecs(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "couldn't refresh");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Section
      title="recommended for you"
      className="mt-16"
      action={
        <div className="flex items-center gap-3">
          <span className="text-[11px] text-fg-faint">{recs.length} picks · unseen</span>
          <button
            type="button"
            onClick={refresh}
            disabled={loading || !jobId}
            className="inline-flex items-center gap-1.5 rounded border border-ink-line px-2.5 py-1 text-[11px] text-fg-muted transition-colors hover:border-accent/60 hover:text-fg disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span className={loading ? "animate-spin" : ""}>↻</span>
            {loading ? "refreshing…" : "refresh"}
          </button>
        </div>
      }
    >
      {error && (
        <p className="mb-4 rounded-lg border border-accent-rust/40 bg-accent-rust/10 px-3 py-2 text-xs text-accent-rust">
          {error}
        </p>
      )}
      <div
        className={`grid grid-cols-2 gap-x-4 gap-y-6 transition-opacity duration-300 sm:grid-cols-3 lg:grid-cols-5 ${
          loading ? "opacity-40" : "opacity-100"
        }`}
      >
        {recs.map((r, i) => (
          <Reveal key={r.tmdb_id} delay={Math.min(i, 20) * 25}>
            <article className="group">
              <div className="relative aspect-[2/3] overflow-hidden rounded-lg border border-ink-line bg-ink-panel2 transition-all duration-300 group-hover:-translate-y-1.5 group-hover:border-accent/60">
                <Poster src={r.poster_url} alt={r.title} />
                <span className="absolute right-2 top-2 rounded bg-black/70 px-1.5 py-0.5 text-[10px] tabular-nums text-accent backdrop-blur">
                  {Math.round(r.match_score)}%
                </span>
              </div>
              <div className="mt-2">
                <h4 className="truncate text-[12px] text-fg">{r.title}</h4>
                <div className="flex items-center gap-2 text-[11px] text-fg-faint">
                  {r.year && <span>{r.year}</span>}
                  {r.tmdb_rating != null && <span className="text-accent">{r.tmdb_rating}★</span>}
                </div>
                <div className="mt-1">
                  <SourceBadge source={r.source} />
                </div>
                <p className="mt-1 line-clamp-2 text-[11px] text-fg-muted">{r.reason}</p>
              </div>
            </article>
          </Reveal>
        ))}
      </div>
      {note && <p className="mt-4 text-xs text-fg-faint">{note}</p>}
    </Section>
  );
}
