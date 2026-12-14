import { Poster, Reveal, Section, SourceBadge } from "./ui";
import type { Recommendation } from "../types";

/** Acclaimed, high-rated films in your favourite genres that you haven't seen. */
export function BlindSpots({ items }: { items: Recommendation[] }) {
  if (!items.length) return null;

  return (
    <Section
      title="blind spots"
      className="mt-16"
      action={<span className="text-[11px] text-fg-faint">acclaimed · unseen</span>}
    >
      <div className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 lg:grid-cols-6">
        {items.map((r, i) => (
          <Reveal key={r.tmdb_id} delay={Math.min(i, 18) * 25}>
            <article className="group">
              <div className="relative aspect-[2/3] overflow-hidden rounded-lg border border-ink-line bg-ink-panel2 transition-all duration-300 group-hover:-translate-y-1.5 group-hover:border-accent/60">
                <Poster src={r.poster_url} alt={r.title} />
                {r.tmdb_rating != null && (
                  <span className="absolute right-2 top-2 rounded bg-black/70 px-1.5 py-0.5 text-[10px] tabular-nums text-accent backdrop-blur">
                    {r.tmdb_rating}★
                  </span>
                )}
              </div>
              <div className="mt-2">
                <h4 className="truncate text-[12px] text-fg">
                  {r.title}
                  {r.year ? <span className="text-fg-faint"> ({r.year})</span> : null}
                </h4>
                <div className="mt-1">
                  <SourceBadge source={r.source} />
                </div>
              </div>
            </article>
          </Reveal>
        ))}
      </div>
    </Section>
  );
}