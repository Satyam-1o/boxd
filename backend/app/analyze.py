"""End-to-end analysis pipeline: scrape -> enrich -> stats -> recommend."""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable
from datetime import date
from typing import Literal

from .cache import Cache
from .config import Settings
from .schemas import (
    AnalyzeResult,
    DiaryEntry,
    DiaryLog,
    EnrichedFilm,
    FilmCard,
    ProfileHeader,
    ProfileSummary,
    WatchlistFilm,
    WatchedFilm,
)
from .services.export import ExportedLibrary
from .services.letterboxd import (
    LetterboxdBlocked,
    LetterboxdClient,
    LetterboxdError,
    username_from_input,
)
from .services.recommend import blind_spots as build_blind_spots
from .services.recommend import recommend as build_recommendations
from .services.stats import compute_stats
from .services.tmdb import TmdbClient, TmdbDisabled

ProgressFn = Callable[[str, str, float], None]
AssetsFn = Callable[[list[EnrichedFilm], list[WatchlistFilm]], None]


def _noop(stage: str, label: str, progress: float) -> None:  # pragma: no cover
    pass


def _weight(film: WatchedFilm) -> float:
    w = 0.0
    if film.rating is not None:
        w += film.rating
    if film.liked:
        w += 3.0
    return w


def _select_for_enrichment(films: list[WatchedFilm], cap: int) -> list[WatchedFilm]:
    """Prefer taste-defining films first, then fill with the rest.

    ``cap <= 0`` means "enrich every film".
    """
    priority = [f for f in films if f.liked or (f.rating is not None and f.rating >= 3.5)]
    priority_ids = {id(f) for f in priority}
    priority.sort(key=_weight, reverse=True)
    rest = [f for f in films if id(f) not in priority_ids]
    ordered = priority + rest
    if cap and cap > 0:
        return ordered[:cap]
    return ordered


async def _enrich(
    films: list[WatchedFilm],
    rss_hint: dict[str, int],
    tmdb: TmdbClient,
    settings: Settings,
    warnings: list[str],
    on_progress: ProgressFn,
) -> list[EnrichedFilm]:
    selected = _select_for_enrichment(films, settings.enrich_cap)
    if settings.enrich_cap and len(selected) < len(films):
        warnings.append(
            f"Enriched metadata for the top {len(selected):,} of {len(films):,} films "
            "to keep things fast. Stats marked 'approximate' use this subset."
        )
    total = max(1, len(selected))
    done = 0

    async def resolve(film: WatchedFilm) -> EnrichedFilm:
        nonlocal done
        movie = None
        tid = rss_hint.get(film.slug)
        try:
            if tid:
                movie = await tmdb.details(tid)
            if movie is None:
                movie = await tmdb.search(film.title, film.year)
        except Exception:
            movie = None
        done += 1
        if done % 10 == 0 or done == total:
            on_progress("enrich", "Analyzing film metadata", done / total * 0.7)
        return EnrichedFilm(**film.model_dump(), tmdb=movie)

    enriched = await asyncio.gather(*[resolve(f) for f in selected])

    # Second pass: full details (credits + keywords) for the top taste films.
    wanted = [f for f in enriched if f.tmdb is not None]
    wanted.sort(key=lambda f: _weight(f), reverse=True)
    need_details = [f for f in wanted if f.tmdb.runtime is None][: settings.detail_cap]

    async def detail(film: EnrichedFilm) -> None:
        nonlocal done
        try:
            full = await tmdb.details(film.tmdb.tmdb_id)
            if full:
                film.tmdb = full
        except Exception:
            pass
        done += 1
        if done % 10 == 0 or done == total:
            on_progress("enrich", "Analyzing film metadata", 0.7 + 0.3 * min(1.0, done / total))

    if need_details:
        await asyncio.gather(*[detail(f) for f in need_details])

    # include un-enriched films too (so totals stay accurate), without metadata
    enriched_slugs = {f.slug for f in enriched}
    for f in films:
        if f.slug not in enriched_slugs:
            enriched.append(EnrichedFilm(**f.model_dump(), tmdb=None))
    return enriched


_BLOCKED_HINT = (
    "Letterboxd is blocking this connection with a Cloudflare challenge (HTTP 403), "
    "so your profile can't be read right now. Upload your Letterboxd data export "
    "instead — it is instant and covers every film you've logged (Letterboxd → "
    "Settings → Data → Export)."
)


def _tmdb_client(
    cache: Cache, settings: Settings, warnings: list[str]
) -> TmdbClient | None:
    if not settings.tmdb_enabled:
        warnings.append(
            "No TMDB_API_KEY configured — showing core stats only without "
            "genre/director breakdowns or recommendations."
        )
        return None
    try:
        return TmdbClient(cache, settings)
    except TmdbDisabled:
        return None


async def _build_result(
    *,
    username: str,
    profile: ProfileHeader,
    films: list[WatchedFilm],
    diary: list[DiaryEntry],
    watchlist: list[WatchlistFilm],
    tmdb: TmdbClient | None,
    settings: Settings,
    warnings: list[str],
    on_progress: ProgressFn,
    on_assets: AssetsFn | None,
    rss_hint: dict[str, int] | None = None,
) -> AnalyzeResult:
    """Shared tail of the pipeline: enrich → stats → recommend → payload."""
    if profile.films is None and films:
        profile.films = len(films)
    if profile.this_year is None:
        current_year = date.today().year
        profile.this_year = sum(
            1
            for d in diary
            if d.watched_date and d.watched_date.year == current_year
        )

    enriched: list[EnrichedFilm]
    if tmdb and films:
        on_progress("enrich", "Analyzing film metadata", 0.4)
        enriched = await _enrich(
            films, rss_hint or {}, tmdb, settings, warnings, on_progress
        )
    else:
        enriched = [EnrichedFilm(**f.model_dump(), tmdb=None) for f in films]

    on_progress("stats", "Crunching your stats", 0.85)
    stats = compute_stats(profile, enriched, diary, watchlist, enrichment_used=bool(tmdb))

    recommendations = []
    blind: list = []
    note = None
    if tmdb and enriched:
        on_progress("recommend", "Finding films you'll love", 0.92)
        try:
            recommendations = await build_recommendations(enriched, watchlist, tmdb)
            blind = await build_blind_spots(
                enriched, tmdb, {r.tmdb_id for r in recommendations}
            )
        except Exception as exc:  # keep the dashboard even if recs fail
            note = f"Recommendation engine error: {exc}"
    elif not tmdb:
        note = "Add a TMDB API key to unlock personalized recommendations."

    on_progress("done", "Done", 1.0)

    if on_assets is not None:
        on_assets(enriched, watchlist)

    def card(f: EnrichedFilm) -> FilmCard:
        return FilmCard(
            slug=f.slug,
            title=f.title,
            year=f.year,
            rating=f.rating,
            liked=f.liked,
            poster_url=f.tmdb.poster_url if f.tmdb else None,
        )

    by_slug = {f.slug: f for f in enriched}
    favorite_cards: list[FilmCard] = []
    for w in profile.favorite_films:
        f = by_slug.get(w.slug)
        favorite_cards.append(
            card(f) if f else FilmCard(slug=w.slug, title=w.title, year=w.year)
        )
    favorites_source: Literal["profile", "inferred"] = (
        "profile" if favorite_cards else "inferred"
    )
    if not favorite_cards:
        top = sorted(
            [f for f in enriched if _weight(f) > 0], key=_weight, reverse=True
        )[:4]
        favorite_cards = [card(f) for f in top]

    diary_logs: list[DiaryLog] = []
    for d in diary:
        if d.watched_date is None:
            continue
        f = by_slug.get(d.slug) if d.slug else None
        diary_logs.append(
            DiaryLog(
                date=d.watched_date.isoformat(),
                slug=d.slug or (f.slug if f else None),
                title=d.title or (f.title if f else "Untitled"),
                year=d.year if d.year is not None else (f.year if f else None),
                rating=d.rating if d.rating is not None else (f.rating if f else None),
                liked=d.liked or (f.liked if f else False),
                rewatch=d.rewatch,
                poster_url=f.tmdb.poster_url if (f and f.tmdb) else None,
            )
        )
    diary_logs.sort(key=lambda x: x.date, reverse=True)

    five_star_cards = [
        card(f)
        for f in sorted(
            (f for f in enriched if f.rating == 5.0),
            key=lambda f: (
                1 if (f.tmdb and f.tmdb.poster_path) else 0,
                f.year or 0,
            ),
            reverse=True,
        )
    ][:60]

    slug_counts = Counter(d.slug for d in diary if d.slug)
    rewatch_slugs = {d.slug for d in diary if d.rewatch and d.slug}
    comfort_cards: list[FilmCard] = [
        card(f)
        for f in sorted(
            (
                f
                for f in enriched
                if slug_counts.get(f.slug, 0) > 1 or f.slug in rewatch_slugs
            ),
            key=lambda f: (slug_counts.get(f.slug, 0), f.slug in rewatch_slugs),
            reverse=True,
        )[:8]
    ]

    return AnalyzeResult(
        profile=ProfileSummary(
            username=username,
            display_name=profile.display_name,
            avatar_url=profile.avatar_url,
            profile_url=f"https://letterboxd.com/{username}/" if username else "",
            bio=profile.bio,
            member_since=profile.member_since,
            films=profile.films,
            this_year=profile.this_year,
            followers=profile.followers,
            following=profile.following,
        ),
        stats=stats,
        favorite_films=favorite_cards,
        diary=diary_logs,
        five_star=five_star_cards,
        comfort=comfort_cards,
        recommendations=recommendations,
        blind_spots=blind,
        recommendations_available=bool(recommendations),
        recommendations_note=note,
        favorites_source=favorites_source,
        warnings=warnings,
    )


async def analyze(
    profile_input: str,
    cache: Cache,
    settings: Settings,
    on_progress: ProgressFn = _noop,
    on_assets: AssetsFn | None = None,
) -> AnalyzeResult:
    warnings: list[str] = []
    username = username_from_input(profile_input)

    lb = LetterboxdClient(cache, settings, warnings)
    tmdb = _tmdb_client(cache, settings, warnings)

    try:
        try:
            on_progress("profile", "Fetching profile", 0.03)
            profile = await lb.get_profile(username)

            on_progress("library", "Reading your film library", 0.10)
            films = await lb.get_films(username)

            on_progress("diary", "Reading your diary", 0.25)
            diary = await lb.get_diary(username)

            on_progress("watchlist", "Reading your watchlist", 0.32)
            watchlist: list[WatchlistFilm] = await lb.get_watchlist(username)

            on_progress("rss", "Reading recent activity", 0.36)
            _, rss_hint = await lb.get_rss(username)
        except LetterboxdBlocked as exc:
            raise LetterboxdError(_BLOCKED_HINT) from exc
        except LetterboxdError as exc:
            if "403" in str(exc):
                raise LetterboxdError(_BLOCKED_HINT) from exc
            raise

        return await _build_result(
            username=username,
            profile=profile,
            films=films,
            diary=diary,
            watchlist=watchlist,
            tmdb=tmdb,
            settings=settings,
            warnings=warnings,
            on_progress=on_progress,
            on_assets=on_assets,
            rss_hint=rss_hint,
        )
    finally:
        await lb.aclose()
        if tmdb:
            await tmdb.aclose()


async def analyze_export(
    library: ExportedLibrary,
    cache: Cache,
    settings: Settings,
    on_progress: ProgressFn = _noop,
    on_assets: AssetsFn | None = None,
) -> AnalyzeResult:
    """Analyze a parsed Letterboxd data export — no scraping involved."""
    warnings: list[str] = []
    tmdb = _tmdb_client(cache, settings, warnings)
    username = (library.username or "").strip()
    profile = ProfileHeader(
        username=username,
        display_name=library.display_name,
        bio=library.bio,
        member_since=library.member_since,
        films=len(library.films),
        favorite_films=library.favorites,
    )
    try:
        on_progress("import", "Reading your data export", 0.06)
        on_progress("diary", "Reading your diary", 0.18)
        on_progress("watchlist", "Reading your watchlist", 0.3)
        return await _build_result(
            username=username,
            profile=profile,
            films=library.films,
            diary=library.diary,
            watchlist=library.watchlist,
            tmdb=tmdb,
            settings=settings,
            warnings=warnings,
            on_progress=on_progress,
            on_assets=on_assets,
        )
    finally:
        if tmdb:
            await tmdb.aclose()
