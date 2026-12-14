import { useState, type CSSProperties, type ReactNode } from "react";

export interface FilmLike {
  slug?: string | null;
  title: string;
  year?: number | null;
  rating?: number | null;
  liked?: boolean;
  poster_url?: string | null;
}

/** Fade-and-rise wrapper with an optional stagger delay. */
export function Reveal({
  children,
  delay = 0,
  className = "",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
}) {
  const style: CSSProperties = { animationDelay: `${delay}ms` };
  return (
    <div className={`animate-fade-up ${className}`} style={style}>
      {children}
    </div>
  );
}

export function SectionLabel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`label ${className}`}>{children}</div>;
}

/** A titled section: small uppercase label, hairline rule, then content. */
export function Section({
  title,
  action,
  children,
  className = "",
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={className}>
      <div className="mb-4 flex items-baseline justify-between gap-3">
        <SectionLabel>{title}</SectionLabel>
        {action}
      </div>
      <div className="rule mb-5" />
      {children}
    </section>
  );
}

export function Panel({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`panel p-5 ${className}`}>{children}</div>;
}

/** Shimmering placeholder block. */
export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div className={`relative overflow-hidden rounded bg-ink-panel2 ${className}`}>
      <span className="absolute inset-0 block w-full animate-shimmer bg-gradient-to-r from-transparent via-white/[0.05] to-transparent" />
    </div>
  );
}

export function Stars({ rating }: { rating: number | null | undefined }) {
  if (rating == null) return null;
  const full = Math.floor(rating);
  const half = rating - full >= 0.5;
  return (
    <span className="text-accent" aria-label={`${rating} out of 5`}>
      {"★".repeat(full)}
      {half ? "½" : ""}
    </span>
  );
}

export function Poster({
  src,
  alt,
  className = "",
}: {
  src?: string | null;
  alt: string;
  className?: string;
}) {
  const [loaded, setLoaded] = useState(false);
  if (!src) {
    return (
      <div className="flex h-full w-full items-center justify-center bg-ink-panel2 p-2 text-center text-[10px] leading-tight text-fg-faint">
        {alt}
      </div>
    );
  }
  return (
    <div className="relative h-full w-full overflow-hidden bg-ink-panel2">
      {!loaded && (
        <span className="absolute inset-0 block w-full animate-shimmer bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" />
      )}
      <img
        src={src}
        alt={alt}
        loading="lazy"
        onLoad={() => setLoaded(true)}
        onError={() => setLoaded(true)}
        className={`h-full w-full object-cover transition-opacity duration-500 ${
          loaded ? "opacity-100" : "opacity-0"
        } ${className}`}
      />
    </div>
  );
}

export function FilmTile({ film }: { film: FilmLike }) {
  const inner = (
    <>
      <div className="aspect-[2/3] overflow-hidden rounded-lg border border-ink-line bg-ink-panel2 transition-all duration-300 group-hover:-translate-y-1.5 group-hover:border-accent/60">
        <Poster src={film.poster_url} alt={film.title} />
      </div>
      <div className="mt-2 text-[11px] leading-tight">
        <div className="truncate text-fg-muted transition-colors group-hover:text-fg">
          {film.title}
        </div>
        <div className="flex items-center gap-1.5 text-fg-faint">
          {film.year && <span>{film.year}</span>}
          {film.rating != null && <Stars rating={film.rating} />}
        </div>
      </div>
    </>
  );
  if (film.slug) {
    return (
      <a
        href={`https://letterboxd.com/film/${film.slug}/`}
        target="_blank"
        rel="noreferrer"
        className="group block"
        title={film.title}
      >
        {inner}
      </a>
    );
  }
  return (
    <div className="group block" title={film.title}>
      {inner}
    </div>
  );
}

/** Horizontally scrolling row of film posters. */
export function FilmStrip({ films }: { films: FilmLike[] }) {
  return (
    <div className="-mx-1 flex gap-3 overflow-x-auto px-1 pb-3">
      {films.map((f, i) => (
        <div key={`${f.slug ?? f.title}-${i}`} className="w-24 shrink-0 sm:w-28">
          <FilmTile film={f} />
        </div>
      ))}
    </div>
  );
}

export function PersonTile({
  name,
  image,
  sub,
}: {
  name: string;
  image?: string | null;
  sub?: string;
}) {
  const initials = name
    .split(" ")
    .map((w) => w[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return (
    <div className="group">
      <div className="relative aspect-[2/3] overflow-hidden rounded-lg border border-ink-line bg-ink-panel2 transition-all duration-300 group-hover:-translate-y-1.5 group-hover:border-accent/60">
        {image ? (
          <Poster src={image} alt={name} />
        ) : (
          <div className="grid h-full w-full place-items-center text-2xl text-fg-faint">
            {initials}
          </div>
        )}
      </div>
      <div className="mt-2 truncate text-[12px] text-fg">{name}</div>
      {sub && <div className="truncate text-[11px] text-fg-faint">{sub}</div>}
    </div>
  );
}

/** Label on the left, value on the right — used in stat-sidebars. */
export function StatLine({
  label,
  value,
  accent = false,
}: {
  label: string;
  value: ReactNode;
  accent?: boolean;
}) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-ink-line py-2.5 last:border-0">
      <span className="shrink-0 text-fg-muted">{label}</span>
      <span
        className={`min-w-0 truncate text-right tabular-nums ${
          accent ? "text-accent" : "text-fg"
        }`}
        title={typeof value === "string" ? value : undefined}
      >
        {value}
      </span>
    </div>
  );
}

export function BarList({
  items,
  showRating = false,
}: {
  items: { label: string; count: number; avg_rating?: number | null }[];
  showRating?: boolean;
}) {
  const top = Math.max(1, ...items.map((i) => i.count));
  return (
    <ul className="space-y-2.5">
      {items.map((item) => (
        <li key={item.label}>
          <div className="flex items-baseline justify-between gap-2 text-[13px]">
            <span className="truncate text-fg-muted transition-colors hover:text-fg">
              {item.label}
            </span>
            <span className="shrink-0 tabular-nums text-fg-faint">
              {item.count}
              {showRating && item.avg_rating != null && (
                <span className="ml-2 text-accent">
                  {item.avg_rating.toFixed(2)}
                </span>
              )}
            </span>
          </div>
          <div className="mt-1.5 h-px w-full bg-ink-line">
            <div
              className="h-px origin-left bg-accent/80 animate-grow-x"
              style={{ width: `${(item.count / top) * 100}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Numbered mono list, à la "01 realtime sync". */
export function RankList({
  items,
  showRating = false,
}: {
  items: { label: string; count: number; avg_rating?: number | null }[];
  showRating?: boolean;
}) {
  return (
    <ol className="space-y-2">
      {items.map((item, i) => (
        <li key={item.label} className="flex items-baseline gap-3 text-[13px]">
          <span className="tabular-nums text-fg-faint">
            {String(i + 1).padStart(2, "0")}
          </span>
          <span className="flex-1 truncate text-fg">{item.label}</span>
          <span className="tabular-nums text-fg-faint">
            {item.count}
            {showRating && item.avg_rating != null && (
              <span className="ml-2 text-accent">{item.avg_rating.toFixed(2)}</span>
            )}
          </span>
        </li>
      ))}
    </ol>
  );
}

export function Pill({
  children,
  dot = false,
  tone = "muted",
}: {
  children: ReactNode;
  dot?: boolean;
  tone?: "muted" | "green" | "accent";
}) {
  const dotColor =
    tone === "green" ? "bg-accent-green" : tone === "accent" ? "bg-accent" : "bg-fg-faint";
  return (
    <span className="pill">
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${dotColor}`} />}
      {children}
    </span>
  );
}

const SOURCE_TONE: Record<string, { dot: string; label: string }> = {
  similar: { dot: "bg-accent", label: "like your favourites" },
  discover: { dot: "bg-accent-green", label: "new discovery" },
  watchlist: { dot: "bg-accent-rust", label: "watchlist" },
  blindspot: { dot: "bg-accent", label: "acclaimed & unseen" },
};

export function SourceBadge({ source }: { source: string }) {
  const t = SOURCE_TONE[source] ?? { dot: "bg-fg-faint", label: source };
  return (
    <span className="inline-flex items-center gap-1.5 text-[11px] text-fg-faint">
      <span className={`h-1.5 w-1.5 rounded-full ${t.dot}`} />
      {t.label}
    </span>
  );
}
