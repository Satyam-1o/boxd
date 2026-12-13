import { CountBars, RatingHistogram } from "./Charts";
import { Heatmap } from "./Heatmap";
import { FavoriteFilms, ProfileHeader } from "./ProfileHero";
import { BarList, Panel, PersonTile, RankList, Reveal, Section, StatLine } from "./ui";
import type { AnalyzeResult, CountItem } from "../types";

const n = (v: number | null | undefined) => (v == null ? "—" : v.toLocaleString());

export function Dashboard({ result }: { result: AnalyzeResult }) {
  const { profile, stats } = result;
  const empty = (msg: string) => <p className="text-sm text-fg-faint">{msg}</p>;

  const peopleRow = (items: CountItem[]) => (
    <div className="grid grid-cols-4 gap-3">
      {items.slice(0, 4).map((p) => (
        <PersonTile
          key={p.label}
          name={p.label}
          image={p.poster_url}
          sub={`${p.count} films`}
        />
      ))}
    </div>
  );

  return (
    <div className="mx-auto max-w-6xl px-6">
      <ProfileHeader result={result} />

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

          <FavoriteFilms films={result.favorite_films} />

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
                {stats.top_genres.length
                  ? <BarList items={stats.top_genres} showRating />
                  : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">genres you rate highest</p>
                {stats.top_genres_by_rating.length
                  ? <BarList items={stats.top_genres_by_rating} showRating />
                  : empty("—")}
              </div>
              <div>
                <p className="mb-3 text-[11px] text-fg-faint">directors</p>
                {stats.top_directors.length
                  ? <BarList items={stats.top_directors} showRating />
                  : empty("—")}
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
                <StatLine
                  label="longest streak"
                  value={stats.longest_streak ? `${stats.longest_streak}d` : "—"}
                />
                <StatLine label="following" value={n(profile.following)} />
                <StatLine label="followers" value={n(profile.followers)} />
              </div>
            </Section>
          </Reveal>

          {stats.fun_stats.length > 0 && (
            <Reveal delay={180}>
              <Section title="fun facts">
                <ul className="space-y-5">
                  {stats.fun_stats.map((f) => (
                    <li key={f.label} className="flex gap-3">
                      {f.poster_url && (
                        <img
                          src={f.poster_url}
                          alt={f.value}
                          loading="lazy"
                          className="h-16 w-11 shrink-0 rounded border border-ink-line object-cover"
                        />
                      )}
                      <div className="min-w-0">
                        <div className="text-[11px] text-fg-faint">{f.label}</div>
                        <div className="truncate text-sm text-fg">{f.value}</div>
                        {f.detail && <div className="text-xs text-fg-muted">{f.detail}</div>}
                      </div>
                    </li>
                  ))}
                </ul>
              </Section>
            </Reveal>
          )}
        </aside>
      </div>
    </div>
  );
}
