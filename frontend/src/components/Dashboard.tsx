import { useState } from "react";
import { CountBars, RatingHistogram } from "./Charts";
import { Heatmap } from "./Heatmap";
import { FavoritePicker } from "./FavoritePicker";
import { FavoriteFilms, ProfileHeader } from "./ProfileHero";
import {
  BarList,
  FilmStrip,
  Panel,
  PersonTile,
  RankList,
  Reveal,
  Section,
  StatLine,
} from "./ui";
import type { AnalyzeResult, CountItem, FilmCard } from "../types";

const n = (v: number | null | undefined) => (v == null ? "—" : v.toLocaleString());
const MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];

function monthLabel(iso: string): string {
  const [y, m] = iso.split("-").map(Number);
  return `${MONTHS[m - 1]} ${y}`;
}

function maxBy(items: CountItem[]): CountItem | null {
  if (!items.length) return null;
  return items.reduce((a, b) => (b.count > a.count ? b : a));
}

export function Dashboard({
  result,
  jobId,
}: {
  result: AnalyzeResult;
  jobId?: string;
}) {
  const { profile, stats } = result;
  const empty = (msg: string) => <p className="text-sm text-fg-faint">{msg}</p>;

  // Pinned favourites chosen by the user (kept locally; exports don't carry them).
  const storageKey = `boxd:favs:${profile.username || "you"}`;
  const [customFavorites, setCustomFavorites] = useState<FilmCard[] | null>(() => {
    try {
      const raw = window.localStorage.getItem(storageKey);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (
        Array.isArray(parsed) &&
        parsed.length > 0 &&
        parsed.every((f) => f && typeof f.slug === "string" && typeof f.title === "string")
      ) {
        return parsed.slice(0, 4) as FilmCard[];
      }
    } catch {
      /* ignore corrupt storage */
    }
    return null;
  });
  const [picking, setPicking] = useState(false);
  const favorites = customFavorites ?? result.favorite_films;
  const favoritesSource: "profile" | "inferred" | "custom" = customFavorites
    ? "custom"
    : (result.favorites_source ?? "inferred");

  const saveFavorites = (films: FilmCard[]) => {
    setCustomFavorites(films);
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(films));
    } catch {
      /* storage full or blocked — keep in memory */
    }
    setPicking(false);
  };

  const resetFavorites = () => {
    setCustomFavorites(null);
    try {
      window.localStorage.removeItem(storageKey);
    } catch {
      /* ignore */
    }
    setPicking(false);
  };

  const today = new Date();
  const recentlyWatched = [...result.diary]
    .sort((a, b) => (a.date < b.date ? 1 : -1))
    .slice(0, 14);

  const onThisDay = result.diary.filter((d) => {
    const [y, m, day] = d.date.split("-").map(Number);
    return m - 1 === today.getMonth() && day === today.getDate() && y !== today.getFullYear();
  });
  const [showAllOtd, setShowAllOtd] = useState(false);
  const otdShown = showAllOtd ? onThisDay : onThisDay.slice(0, 6);

  const busiestMonth = maxBy(stats.watches_by_month);
  const biggestYear = maxBy(stats.watches_by_year);
  const mostRewatched = result.comfort[0]?.title ?? null;

  const peopleRow = (items: CountItem[]) => (
    <div className="grid grid-cols-4 gap-3">
      {items.slice(0, 4).map((p) => (
        <PersonTile key={p.label} name={p.label} image={p.poster_url} sub={`${p.count} films`} />
      ))}
    </div>
  );

  return (
    <div className="mx-auto max-w-6xl px-6">
      <ProfileHeader result={result} favorites={favorites} />

      {result.warnings.map((w, i) => (
        <p
          key={i}
          className="mt-6 rounded-lg border border-accent-rust/30 bg-accent-rust/10 px-4 py-2 text-sm text-accent-rust"
        >
          {w}
        </p>
      ))}

      <div className="mt-14 grid grid-cols-1 gap-x-12 gap-y-14 lg:grid-cols-[minmax(0,1fr)_300px]">
        {/* ---------------- main column ---------------- */}
        <div className="space-y-14">
          {profile.bio && (
            <Section title="bio">
              <p className="whitespace-pre-line text-fg-muted">{profile.bio}</p>
            </Section>
          )}

          <FavoriteFilms
            films={favorites}
            source={favoritesSource}
            onEdit={jobId ? () => setPicking(true) : undefined}
          />

          {recentlyWatched.length > 0 && (
            <Section
              title="recently watched"
              action={<span className="text-[11px] text-fg-faint">from your diary</span>}
            >
              <FilmStrip films={recentlyWatched} />
            </Section>
          )}

          {onThisDay.length > 0 && (
            <Section
              title="on this day"
              action={<span className="text-[11px] text-fg-faint">{onThisDay.length} films</span>}
            >
              <ul className="space-y-3">
                {otdShown.map((d, i) => (
                  <li key={i} className="flex items-center gap-3 text-[13px]">
                    <span className="w-12 shrink-0 tabular-nums text-fg-faint">
                      {d.date.slice(0, 4)}
                    </span>
                    <a
                      href={d.slug ? `https://letterboxd.com/film/${d.slug}/` : undefined}
                      target="_blank"
                      rel="noreferrer"
                      className="truncate text-fg transition-colors hover:text-accent"
                    >
                      {d.title}
                    </a>
                    {d.rating != null && (
                      <span className="shrink-0 text-[11px] text-accent">{d.rating}★</span>
                    )}
                  </li>
                ))}
              </ul>
              {onThisDay.length > 6 && (
                <button
                  onClick={() => setShowAllOtd((v) => !v)}
                  className="mt-3 text-[12px] text-fg-muted transition-colors hover:text-fg"
                >
                  {showAllOtd ? "show less" : `show ${onThisDay.length - 6} more`}
                </button>
              )}
            </Section>
          )}

          <Section title="watch activity">
            <Panel>
              <Heatmap days={stats.watch_days} entries={result.diary} />
            </Panel>
          </Section>

          <Section title="your top 4">
            <div className="space-y-10">
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">genres</p>
                {stats.top_genres.length
                  ? <div className="max-w-md"><RankList items={stats.top_genres.slice(0, 4)} showRating /></div>
                  : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">directors</p>
                {stats.top_directors.length ? peopleRow(stats.top_directors) : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">actors</p>
                {stats.top_actors.length ? peopleRow(stats.top_actors) : empty("—")}
              </div>
            </div>
          </Section>

          {result.five_star.length > 0 && (
            <Section
              title="five stars"
              action={<span className="text-[11px] text-fg-faint">{result.five_star.length} films</span>}
            >
              <FilmStrip films={result.five_star} />
            </Section>
          )}

          {result.comfort.length > 0 && (
            <Section title="comfort films" action={<span className="text-[11px] text-fg-faint">most rewatched</span>}>
              <FilmStrip films={result.comfort} />
            </Section>
          )}

          <Section title="watching activity">
            <div className="grid gap-4 sm:grid-cols-2">
              <Panel>
                <p className="mb-4 text-[11px] text-fg-faint">ratings</p>
                {stats.rated_count > 0
                  ? <RatingHistogram data={stats.rating_distribution} />
                  : empty("no ratings yet")}
              </Panel>
              <Panel>
                <p className="mb-4 text-[11px] text-fg-faint">films per year</p>
                {stats.watches_by_year.length
                  ? <CountBars data={stats.watches_by_year} />
                  : empty("no diary entries")}
              </Panel>
              <Panel className="sm:col-span-2">
                <p className="mb-4 text-[11px] text-fg-faint">by release decade</p>
                {stats.by_decade.length
                  ? <CountBars data={stats.by_decade} color="#c1663f" />
                  : empty("not enough data")}
              </Panel>
            </div>
          </Section>

          <Section title="breakdowns">
            <div className="grid gap-10 sm:grid-cols-2">
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">top genres</p>
                {stats.top_genres.length ? <BarList items={stats.top_genres} showRating /> : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">genres you rate highest</p>
                {stats.top_genres_by_rating.length
                  ? <BarList items={stats.top_genres_by_rating} showRating />
                  : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">directors</p>
                {stats.top_directors.length ? <BarList items={stats.top_directors} showRating /> : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">actors</p>
                {stats.top_actors.length ? <BarList items={stats.top_actors} /> : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">languages</p>
                {stats.top_languages.length ? <BarList items={stats.top_languages} /> : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">themes</p>
                {stats.top_keywords.length ? <BarList items={stats.top_keywords} /> : empty("—")}
              </div>
            </div>
          </Section>
        </div>

        {/* ---------------- sidebar ---------------- */}
        <aside className="space-y-12">
          <Reveal delay={120}>
            <Section title="stats">
              <div className="text-sm">
                <StatLine label="films" value={n(stats.films_watched)} />
                <StatLine label="this year" value={n(profile.this_year)} />
                <StatLine
                  label="average rating"
                  value={stats.avg_rating != null ? `${stats.avg_rating}★` : "—"}
                  accent
                />
                <StatLine label="rated" value={n(stats.rated_count)} />
                <StatLine label="liked" value={n(stats.liked_count)} />
                <StatLine label="watchlist" value={n(stats.watchlist_count)} />
                <StatLine
                  label="hours watched"
                  value={stats.total_hours != null ? `${Math.round(stats.total_hours)}h` : "—"}
                />
              </div>
            </Section>
          </Reveal>

          <Reveal delay={160}>
            <Section title="records">
              <div className="text-sm">
                <StatLine
                  label="longest streak"
                  value={stats.longest_streak ? `${stats.longest_streak} days` : "—"}
                  accent
                />
                <StatLine
                  label="busiest day"
                  value={stats.busiest_day ? `${stats.busiest_day.count} · ${stats.busiest_day.label}` : "—"}
                />
                {busiestMonth && (
                  <StatLine label="busiest month" value={`${busiestMonth.count} · ${monthLabel(busiestMonth.label)}`} />
                )}
                {biggestYear && (
                  <StatLine label="biggest year" value={`${biggestYear.count} · ${biggestYear.label}`} />
                )}
                <StatLine label="most rewatched" value={mostRewatched ?? "—"} />
                <StatLine label="watching since" value={stats.watching_since ?? "—"} />
              </div>
            </Section>
          </Reveal>
        </aside>
      </div>

      {picking && jobId && (
        <FavoritePicker
          jobId={jobId}
          initial={favorites}
          onSave={saveFavorites}
          onReset={resetFavorites}
          onClose={() => setPicking(false)}
        />
      )}
    </div>
  );
}
