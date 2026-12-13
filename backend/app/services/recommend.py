"""Content-based recommendations.

Builds a taste vector from the films a user rated highly / liked, gathers a
candidate pool from TMDB (similar films, recommendations, and genre/keyword
discover queries), then scores and reranks candidates — excluding anything the
user has already watched.
"""

from __future__ import annotations

import asyncio
import random
from collections import Counter, defaultdict

from ..schemas import EnrichedFilm, Recommendation, TmdbMovie, WatchlistFilm
from .tmdb import JUNK_KEYWORDS, TmdbClient

SEED_LIMIT = 12
DETAIL_REFINE_LIMIT = 40
MAX_WATCHLIST_PICKS = 4


def _film_weight(film: EnrichedFilm) -> float:
    w = 0.0
    if film.rating is not None:
        w += film.rating - 2.5
    if film.liked:
        w += 1.5
    return w


def _normalize(weights: Counter) -> dict[str, float]:
    positive = {k: v for k, v in weights.items() if v > 0}
    norm = sum(v * v for v in positive.values()) ** 0.5
    if norm == 0:
        return {}
    return {k: v / norm for k, v in positive.items()}


def _build_taste(films: list[EnrichedFilm]) -> dict[str, dict[str, float]]:
    genres: Counter[str] = Counter()
    keywords: Counter[str] = Counter()
    directors: Counter[str] = Counter()
    cast: Counter[str] = Counter()
    for f in films:
        if not f.tmdb:
            continue
        w = _film_weight(f)
        if w <= 0:
            continue
        for g in f.tmdb.genre_names:
            genres[g] += w
        for k in f.tmdb.keywords:
            if k not in JUNK_KEYWORDS:
                keywords[k] += w
        for d in f.tmdb.directors:
            directors[d] += w
        for c in f.tmdb.cast:
            cast[c] += w
    return {
        "genres": _normalize(genres),
        "keywords": _normalize(keywords),
        "directors": _normalize(directors),
        "cast": _normalize(cast),
    }


def _seed_films(
    films: list[EnrichedFilm], rng: random.Random | None = None
) -> list[EnrichedFilm]:
    with_ids = [f for f in films if f.tmdb is not None]
    with_ids.sort(key=_film_weight, reverse=True)
    ranked = [f for f in with_ids if _film_weight(f) > 0] or with_ids
    pool = ranked[: SEED_LIMIT * 3]
    if rng is not None and len(pool) > SEED_LIMIT:
        return rng.sample(pool, SEED_LIMIT)
    return pool[:SEED_LIMIT]


class _Candidate:
    __slots__ = ("movie", "seeds", "source", "jitter")

    def __init__(self, movie: TmdbMovie, source: str):
        self.movie = movie
        self.seeds: set[str] = set()
        self.source = source
        self.jitter = 0.0


async def recommend(
    films: list[EnrichedFilm],
    watchlist: list[WatchlistFilm],
    tmdb: TmdbClient,
    limit: int = 10,
    seed: int | None = None,
) -> list[Recommendation]:
    rng = random.Random(seed)
    taste = _build_taste(films)
    watched_ids = {f.tmdb.tmdb_id for f in films if f.tmdb}
    seeds = _seed_films(films, rng if seed is not None else None)

    candidates: dict[int, _Candidate] = {}

    def add(movie: TmdbMovie, source: str, seed_title: str | None = None) -> None:
        if movie.tmdb_id in watched_ids:
            return
        c = candidates.get(movie.tmdb_id)
        if c is None:
            c = _Candidate(movie, source)
            candidates[movie.tmdb_id] = c
        if seed_title:
            c.seeds.add(seed_title)

    # --- candidate pool: similar + recommendations for top seeds --------
    async def seed_pool(film: EnrichedFilm) -> None:
        tid = film.tmdb.tmdb_id
        try:
            recs, sim = await asyncio.gather(
                tmdb.recommendations(tid), tmdb.similar(tid)
            )
        except Exception:
            return
        for m in recs:
            add(m, "similar", film.title)
        for m in sim:
            add(m, "similar", film.title)

    if seeds:
        await asyncio.gather(*[seed_pool(f) for f in seeds])

    # --- candidate pool: discover by favourite genres / keywords --------
    top_genres = [g for g, _ in sorted(taste["genres"].items(), key=lambda kv: kv[1], reverse=True)][:3]
    top_keywords = [k for k, _ in sorted(taste["keywords"].items(), key=lambda kv: kv[1], reverse=True)][:8]

    from .tmdb import GENRES

    name_to_id = {name: gid for gid, name in GENRES.items()}
    genre_ids = [str(name_to_id[g]) for g in top_genres if g in name_to_id]

    discover_tasks = []
    if genre_ids:
        discover_tasks.append(
            {
                "with_genres": "|".join(genre_ids),
                "sort_by": "popularity.desc",
                "vote_count.gte": 400,
                "vote_average.gte": 6.5,
                "include_adult": "false",
                "page": rng.randint(1, 3),
            }
        )
        discover_tasks.append(
            {
                "with_genres": "|".join(genre_ids),
                "sort_by": "vote_average.desc",
                "vote_count.gte": 250,
                "vote_average.gte": 7.0,
                "include_adult": "false",
                "page": rng.randint(1, 3),
            }
        )
    if top_keywords:
        kw_ids = await _keywords_to_ids(tmdb, top_keywords)
        if kw_ids:
            discover_tasks.append(
                {
                    "with_keywords": "|".join(str(i) for i in kw_ids),
                    "sort_by": "vote_average.desc",
                    "vote_count.gte": 200,
                    "include_adult": "false",
                    "page": rng.randint(1, 3),
                }
            )

    discover_results = await asyncio.gather(
        *[tmdb.discover(p) for p in discover_tasks], return_exceptions=True
    )
    for res in discover_results:
        if isinstance(res, Exception):
            continue
        for m in res:
            add(m, "discover")

    # --- watchlist candidates -------------------------------------------
    watchlist_candidates: list[TmdbMovie] = []

    async def resolve_watch(wf: WatchlistFilm) -> TmdbMovie | None:
        try:
            return await tmdb.search(wf.title, wf.year)
        except Exception:
            return None

    if watchlist:
        resolved = await asyncio.gather(
            *[resolve_watch(w) for w in watchlist[:20]]
        )
        for m in resolved:
            if m and m.tmdb_id not in watched_ids:
                watchlist_candidates.append(m)
                add(m, "watchlist")

    if not candidates:
        return []

    # --- stage 1 scoring: genre / quality / popularity ------------------
    def genre_sim(movie: TmdbMovie) -> float:
        return sum(taste["genres"].get(g, 0.0) for g in movie.genre_names)

    def quality(movie: TmdbMovie) -> float:
        va = (movie.vote_average or 0) / 10.0
        vc = movie.vote_count or 0
        conf = min(1.0, vc / 3000.0)
        return va * (0.5 + 0.5 * conf)

    def popularity_penalty(movie: TmdbMovie) -> float:
        import math

        pop = movie.popularity or 0
        return math.log10(pop + 1) / 20.0  # 0 .. ~0.15

    pool = list(candidates.values())
    stage1 = sorted(
        pool,
        key=lambda c: (
            0.6 * genre_sim(c.movie)
            + 0.3 * quality(c.movie)
            - popularity_penalty(c.movie)
            + (0.25 if c.source == "watchlist" else 0)
        ),
        reverse=True,
    )
    refine = [c for c in stage1 if c.source != "watchlist"][:DETAIL_REFINE_LIMIT]

    # --- enrich top candidates with details for keyword/director signals -
    async def refine_one(c: _Candidate) -> None:
        try:
            detail = await tmdb.details(c.movie.tmdb_id)
        except Exception:
            return
        if detail:
            c.movie = detail

    await asyncio.gather(*[refine_one(c) for c in refine])

    # --- stage 2 scoring ------------------------------------------------
    def full_score(c: _Candidate) -> float:
        m = c.movie
        s = 0.0
        s += 0.55 * sum(taste["genres"].get(g, 0.0) for g in m.genre_names)
        s += 0.20 * sum(taste["keywords"].get(k, 0.0) for k in m.keywords)
        s += 0.15 * sum(taste["directors"].get(d, 0.0) for d in m.directors)
        s += 0.10 * sum(taste["cast"].get(a, 0.0) for a in m.cast)
        s += 0.35 * quality(m)
        s -= popularity_penalty(m)
        if c.source == "watchlist":
            s += 0.3
        return s

    for c in pool:
        c.jitter = rng.uniform(-0.06, 0.06)
    ranked = sorted(pool, key=lambda c: full_score(c) * (1 + c.jitter), reverse=True)
    top: list[_Candidate] = []
    watchlist_picks = 0
    for c in ranked:
        if c.source == "watchlist":
            if watchlist_picks >= MAX_WATCHLIST_PICKS:
                continue
            watchlist_picks += 1
        top.append(c)
        if len(top) >= limit:
            break

    # min-max normalize match score for display
    scores = [full_score(c) for c in top]
    lo, hi = (min(scores), max(scores)) if scores else (0.0, 1.0)

    def norm_score(v: float) -> float:
        if hi - lo < 1e-9:
            return 80.0
        return round(60 + 40 * (v - lo) / (hi - lo), 1)

    out: list[Recommendation] = []
    for c in top:
        m = c.movie
        out.append(
            Recommendation(
                tmdb_id=m.tmdb_id,
                title=m.title or "Untitled",
                year=m.year,
                poster_url=m.poster_url,
                overview=m.overview,
                tmdb_rating=round(m.vote_average, 1) if m.vote_average else None,
                match_score=norm_score(full_score(c)),
                reason=_reason(c, taste),
                source=c.source,  # type: ignore[arg-type]
            )
        )
    return out


def _reason(c: _Candidate, taste: dict[str, dict[str, float]]) -> str:
    if c.source == "watchlist":
        return "Already on your watchlist"
    m = c.movie
    # best overlapping keywords / directors
    matches: list[tuple[float, str]] = []
    for k in m.keywords:
        if k in taste["keywords"] and k not in JUNK_KEYWORDS:
            matches.append((taste["keywords"][k], k))
    for d in m.directors:
        if d in taste["directors"]:
            matches.append((taste["directors"][d] * 1.2, f"director {d}"))
    matches.sort(reverse=True)
    if matches:
        top = [label for _, label in matches[:2]]
        return "Plays to your love of " + " and ".join(top)
    genres = [g for g in m.genre_names if g in taste["genres"]]
    if genres:
        return "Matches your taste in " + " & ".join(genres[:2])
    if c.seeds:
        seed = sorted(c.seeds)[0]
        return f"Similar to {seed}"
    return "Recommended for you"


async def _keywords_to_ids(tmdb: TmdbClient, keywords: list[str]) -> list[int]:
    async def lookup(kw: str) -> int | None:
        try:
            data = await tmdb._get("/search/keyword", {"query": kw})
        except Exception:
            return None
        results = data.get("results") or []
        return results[0]["id"] if results else None

    ids = await asyncio.gather(*[lookup(k) for k in keywords])
    return [i for i in ids if i]
