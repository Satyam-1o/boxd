"""Compute the statistics dashboard payload from scraped + enriched data."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean

from ..schemas import (
    CountItem,
    DayCount,
    DiaryEntry,
    EnrichedFilm,
    FunStat,
    ProfileHeader,
    RatingBucket,
    StatsResult,
    WatchlistFilm,
)
from .tmdb import JUNK_KEYWORDS


def _decade(year: int | None) -> str | None:
    if not year:
        return None
    return f"{(year // 10) * 10}s"


def _count_items(
    counter: Counter,
    ratings_by_label: dict[str, list[float]],
    posters: dict[str, str] | None = None,
    tmdb_ids: dict[str, int] | None = None,
    limit: int | None = None,
) -> list[CountItem]:
    items: list[CountItem] = []
    for label, count in counter.most_common(limit):
        ratings = ratings_by_label.get(label) or []
        items.append(
            CountItem(
                label=label,
                count=count,
                avg_rating=round(mean(ratings), 2) if ratings else None,
                poster_url=(posters or {}).get(label),
                tmdb_id=(tmdb_ids or {}).get(label),
            )
        )
    return items


def _aggregate_people(
    films: list[EnrichedFilm], names_attr: str, images_attr: str
) -> tuple[Counter, dict[str, list[float]], dict[str, str]]:
    counter: Counter[str] = Counter()
    ratings: dict[str, list[float]] = defaultdict(list)
    images: dict[str, str] = {}
    for f in films:
        if f.tmdb is None:
            continue
        names = getattr(f.tmdb, names_attr) or []
        imgs = getattr(f.tmdb, images_attr) or {}
        for name in names:
            if not name:
                continue
            counter[name] += 1
            if f.rating is not None:
                ratings[name].append(f.rating)
            if name not in images and name in imgs:
                images[name] = imgs[name]
    return counter, ratings, images


def _people_items(
    counter: Counter,
    ratings_by_label: dict[str, list[float]],
    images: dict[str, str],
    limit: int | None = None,
) -> list[CountItem]:
    items: list[CountItem] = []
    for label, count in counter.most_common(limit):
        ratings = ratings_by_label.get(label) or []
        items.append(
            CountItem(
                label=label,
                count=count,
                avg_rating=round(mean(ratings), 2) if ratings else None,
                poster_url=images.get(label),
            )
        )
    return items


def compute_stats(
    profile: ProfileHeader,
    films: list[EnrichedFilm],
    diary: list[DiaryEntry],
    watchlist: list[WatchlistFilm],
    enrichment_used: bool,
) -> StatsResult:
    rated = [f for f in films if f.rating is not None]
    liked = [f for f in films if f.liked]
    enriched = [f for f in films if f.tmdb is not None]

    # --- rating distribution -------------------------------------------
    dist_counter: Counter[float] = Counter()
    for f in rated:
        dist_counter[f.rating] += 1
    rating_distribution = [
        RatingBucket(rating=round(0.5 * i, 1), count=dist_counter.get(round(0.5 * i, 1), 0))
        for i in range(1, 11)
    ]

    most_common_rating = dist_counter.most_common(1)[0][0] if dist_counter else None
    avg_rating = round(mean(f.rating for f in rated), 2) if rated else None

    # --- decades (all films) -------------------------------------------
    decade_counter: Counter[str] = Counter()
    decade_ratings: dict[str, list[float]] = defaultdict(list)
    for f in films:
        d = _decade(f.year)
        if not d:
            continue
        decade_counter[d] += 1
        if f.rating is not None:
            decade_ratings[d].append(f.rating)
    by_decade = sorted(
        _count_items(decade_counter, decade_ratings),
        key=lambda c: c.label,
    )

    # --- genre / director / actor / language / country / keyword -------
    def aggregate(selector) -> tuple[Counter, dict[str, list[float]], dict[str, int], dict[str, str]]:
        counter: Counter[str] = Counter()
        ratings: dict[str, list[float]] = defaultdict(list)
        ids: dict[str, int] = {}
        posters: dict[str, str] = {}
        for f in enriched:
            labels = selector(f)
            for label in labels:
                if not label:
                    continue
                counter[label] += 1
                if f.rating is not None:
                    ratings[label].append(f.rating)
                if label not in ids and f.tmdb:
                    ids[label] = f.tmdb.tmdb_id
                    if f.tmdb.poster_path:
                        posters[label] = f.tmdb.poster_url
        return counter, ratings, ids, posters

    g_c, g_r, g_id, g_p = aggregate(lambda f: list(f.tmdb.genre_names))
    top_genres = _count_items(g_c, g_r, g_p, g_id, limit=12)
    # genres ranked by average rating, requiring a minimum sample
    qualified = [
        (label, round(mean(vals), 2), len(vals))
        for label, vals in g_r.items()
        if len(vals) >= 3
    ]
    qualified.sort(key=lambda t: (-t[1], -t[2]))
    top_genres_by_rating = [
        CountItem(label=lbl, count=n, avg_rating=avg, poster_url=g_p.get(lbl), tmdb_id=g_id.get(lbl))
        for lbl, avg, n in qualified[:10]
    ]

    top_directors = _people_items(*_aggregate_people(enriched, "directors", "director_images"), limit=12)

    top_actors = _people_items(*_aggregate_people(enriched, "cast", "cast_images"), limit=12)

    l_c, l_r, l_id, l_p = aggregate(lambda f: [f.tmdb.original_language] if f.tmdb.original_language else [])
    top_languages = _count_items(l_c, l_r, l_p, l_id, limit=10)

    co_c, co_r, co_id, co_p = aggregate(lambda f: list(f.tmdb.countries))
    top_countries = _count_items(co_c, co_r, co_p, co_id, limit=10)

    k_c, k_r, k_id, k_p = aggregate(
        lambda f: [k for k in f.tmdb.keywords if k not in JUNK_KEYWORDS]
    )
    top_keywords = _count_items(k_c, k_r, k_p, k_id, limit=15)

    # --- runtime --------------------------------------------------------
    runtimes = [f.tmdb.runtime for f in enriched if f.tmdb and f.tmdb.runtime]
    total_hours = round(sum(runtimes) / 60, 1) if runtimes else None

    # --- diary-derived --------------------------------------------------
    dates = [d.watched_date for d in diary if d.watched_date]
    watches_by_year_counter: Counter[str] = Counter()
    watches_by_month_counter: Counter[str] = Counter()
    day_counter: Counter[str] = Counter()
    for d in dates:
        watches_by_year_counter[str(d.year)] += 1
        watches_by_month_counter[f"{d.year}-{d.month:02d}"] += 1
        day_counter[d.isoformat()] += 1
    watches_by_year = sorted(
        [CountItem(label=k, count=v) for k, v in watches_by_year_counter.items()],
        key=lambda c: c.label,
    )
    watches_by_month = sorted(
        [CountItem(label=k, count=v) for k, v in watches_by_month_counter.items()],
        key=lambda c: c.label,
    )

    longest_streak = _longest_streak(set(dates))
    busiest = day_counter.most_common(1)
    busiest_day = CountItem(label=busiest[0][0], count=busiest[0][1]) if busiest else None
    rewatch_count = sum(1 for d in diary if d.rewatch)
    watch_days = [
        DayCount(date=day, count=count) for day, count in sorted(day_counter.items())
    ]

    # --- fun stats ------------------------------------------------------
    fun_stats = _fun_stats(films, enriched, rated, diary, avg_rating)

    return StatsResult(
        films_watched=profile.films or len(films),
        films_analyzed=len(films),
        rated_count=len(rated),
        liked_count=len(liked),
        watchlist_count=len(watchlist),
        avg_rating=avg_rating,
        most_common_rating=most_common_rating,
        total_hours=total_hours,
        enrichment_used=enrichment_used and bool(enriched),
        rating_distribution=rating_distribution,
        watches_by_year=watches_by_year,
        watches_by_month=watches_by_month,
        by_decade=by_decade,
        top_genres=top_genres,
        top_genres_by_rating=top_genres_by_rating,
        top_directors=top_directors,
        top_actors=top_actors,
        top_languages=top_languages,
        top_countries=top_countries,
        top_keywords=top_keywords,
        rewatch_count=rewatch_count,
        longest_streak=longest_streak,
        busiest_day=busiest_day,
        watching_since=min(dates) if dates else None,
        watch_days=watch_days,
        fun_stats=fun_stats,
    )


def _longest_streak(days: set[date]) -> int:
    if not days:
        return 0
    best = 0
    for day in days:
        if day - timedelta(days=1) in days:
            continue  # not a streak start
        length = 1
        cur = day
        while cur + timedelta(days=1) in days:
            cur += timedelta(days=1)
            length += 1
        best = max(best, length)
    return best


def _fun_stats(
    films: list[EnrichedFilm],
    enriched: list[EnrichedFilm],
    rated: list[EnrichedFilm],
    diary: list[DiaryEntry],
    avg_rating: float | None,
) -> list[FunStat]:
    out: list[FunStat] = []

    # Contrarian: biggest positive/negative gap vs TMDB audience
    gaps = [
        (f, f.rating - f.tmdb.vote_average)
        for f in rated
        if f.tmdb and f.tmdb.vote_average
    ]
    if gaps:
        best = max(gaps, key=lambda t: t[1])
        worst = min(gaps, key=lambda t: t[1])
        if best[1] > 0.3:
            out.append(
                FunStat(
                    label="Guilty pleasure",
                    value=f"{best[0].title} ({best[0].year})",
                    detail=f"You rated it {best[0].rating:g}★ vs a {best[1] and best[0].tmdb.vote_average:.1f} TMDB average",
                    poster_url=best[0].tmdb.poster_url,
                )
            )
        if worst[1] < -0.3:
            out.append(
                FunStat(
                    label="Critically acclaimed, not for you",
                    value=f"{worst[0].title} ({worst[0].year})",
                    detail=f"You rated it {worst[0].rating:g}★ vs a {worst[0].tmdb.vote_average:.1f} TMDB average",
                    poster_url=worst[0].tmdb.poster_url,
                )
            )

    # Most obscure loved film (low vote_count, high rating)
    obscure = [
        f for f in enriched
        if f.tmdb and f.tmdb.vote_count is not None and f.rating and f.rating >= 3.5
    ]
    if obscure:
        deep = min(obscure, key=lambda f: f.tmdb.vote_count)
        out.append(
            FunStat(
                label="Deep cut",
                value=f"{deep.title} ({deep.year})",
                detail=f"Only {deep.tmdb.vote_count:,} TMDB votes — a real hidden gem",
                poster_url=deep.tmdb.poster_url,
            )
        )

    # Longest film
    with_runtime = [f for f in enriched if f.tmdb and f.tmdb.runtime]
    if with_runtime:
        longest = max(with_runtime, key=lambda f: f.tmdb.runtime)
        hrs, mins = divmod(longest.tmdb.runtime, 60)
        out.append(
            FunStat(
                label="Longest film",
                value=f"{longest.title} ({longest.year})",
                detail=f"{hrs}h {mins:02d}m of your life",
                poster_url=longest.tmdb.poster_url,
            )
        )

    # Most rewatched (from diary)
    diary_counter: Counter[int] = Counter(
        d.letterboxd_id for d in diary if d.letterboxd_id
    )
    if diary_counter:
        top_id, count = diary_counter.most_common(1)[0]
        if count >= 2:
            match = next((f for f in films if f.letterboxd_id == top_id), None)
            if match:
                out.append(
                    FunStat(
                        label="Comfort film",
                        value=f"{match.title} ({match.year})",
                        detail=f"Logged in your diary {count} times",
                    )
                )

    return out
