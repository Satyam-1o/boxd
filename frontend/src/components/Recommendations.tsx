import { Poster, Reveal, Section, SourceBadge } from "./ui";
import type { Recommendation } from "../types";

export function Recommendations({
  items,
  available,
  note,
}: {
  items: Recommendation[];
  available: boolean;
  note?: string | null;
}) {
  if (!available) {
    return (
      <Section title="recommended for you" className="mt-16">
        <p className="text-sm text-fg-muted">
          {note ?? "recommendations are not available right now."}
        </p>
      </Section>
    );
  }

  return (
    <Section
      title="recommended for you"
      className="mt-16"
      action={<span className="text-[11px] text-fg-faint">{items.length} picks · unseen</span>}
    >
      <div className="grid grid-cols-2 gap-x-4 gap-y-6 sm:grid-cols-3 lg:grid-cols-5">
        {items.map((r, i) => (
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
