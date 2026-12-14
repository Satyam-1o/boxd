import { Poster, Reveal, Section } from "./ui";
import { ShareWrapped } from "./Wrapped";
import type { AnalyzeResult, FilmCard } from "../types";

export function ProfileHeader({
  result,
  favorites,
}: {
  result: AnalyzeResult;
  favorites: FilmCard[];
}) {
  const { profile, stats } = result;
  const base = profile.username ? `https://letterboxd.com/${profile.username}/` : null;
  const links: [string, string][] = base
    ? [
        ["profile", profile.profile_url || base],
        ["diary", base + "diary/"],
        ["films", base + "films/"],
        ["watchlist", base + "watchlist/"],
      ]
    : [];

  return (
    <Reveal>
      <header className="flex flex-col gap-6 pt-14 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-5">
          {profile.avatar_url && (
            <img
              src={profile.avatar_url}
              alt={profile.display_name ?? profile.username}
              className="h-20 w-20 rounded-xl border border-ink-line object-cover"
            />
          )}
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-3xl font-semibold tracking-tight text-fg sm:text-4xl">
                {profile.display_name ?? profile.username}
              </h1>
              <ShareWrapped result={result} favorites={favorites} />
            </div>
            <p className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-fg-muted">
              {profile.username && (
                <>
                  <span>@{profile.username}</span>
                  <span className="text-fg-faint">·</span>
                </>
              )}
              <span>{(profile.films ?? stats.films_watched).toLocaleString()} films</span>
              {profile.member_since && (
                <>
                  <span className="text-fg-faint">·</span>
                  <span className="text-fg-faint">since {profile.member_since}</span>
                </>
              )}
            </p>
          </div>
        </div>
        <nav className="flex flex-wrap gap-x-6 gap-y-2 sm:pt-2">
          {links.map(([label, href]) => (
            <a
              key={label}
              href={href}
              target="_blank"
              rel="noreferrer"
              className="text-[13px] lowercase text-fg-muted transition-colors hover:text-fg"
            >
              {label}
            </a>
          ))}
        </nav>
      </header>
    </Reveal>
  );
}

export function FavoriteFilms({
  films,
  source = "profile",
  onEdit,
}: {
  films: FilmCard[];
  source?: "profile" | "inferred" | "custom";
  onEdit?: () => void;
}) {
  if (!films.length) return null;
  const badge =
    source === "custom" ? "your picks" : source === "inferred" ? "inferred" : "top 4";
  return (
    <Section
      title="favorite films"
      action={
        <span className="flex items-center gap-3 text-[11px] text-fg-faint">
          {badge}
          {onEdit && (
            <button
              type="button"
              onClick={onEdit}
              className="text-fg-muted transition-colors hover:text-accent"
            >
              edit
            </button>
          )}
        </span>
      }
    >
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {films.slice(0, 4).map((f, i) => (
          <Reveal key={f.slug} delay={i * 70}>
            <a
              href={`https://letterboxd.com/film/${f.slug}/`}
              target="_blank"
              rel="noreferrer"
              className="group block"
              title={f.title}
            >
              <div className="aspect-[2/3] overflow-hidden rounded-lg border border-ink-line transition-all duration-300 group-hover:-translate-y-1.5 group-hover:border-accent/60">
                <Poster src={f.poster_url} alt={f.title} />
              </div>
              <div className="mt-2 truncate text-[11px] text-fg-muted transition-colors group-hover:text-fg">
                {f.title}
              </div>
            </a>
          </Reveal>
        ))}
      </div>
      {source !== "profile" && (
        <p className="mt-3 text-[11px] text-fg-faint">
          {source === "custom" ? (
            "saved on this device and in your wrapped card."
          ) : (
            <>
              letterboxd exports don't include pinned favourites — these are
              inferred.{" "}
              {onEdit && (
                <button
                  type="button"
                  onClick={onEdit}
                  className="text-fg-muted underline decoration-ink-line2 underline-offset-2 transition-colors hover:text-accent"
                >
                  pick your own
                </button>
              )}
            </>
          )}
        </p>
      )}
    </Section>
  );
}
