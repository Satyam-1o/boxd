"""Content-based recommendations.

Builds an IDF-weighted taste vector from the films a user rated highly / liked,
gathers a candidate pool from TMDB (similar films, recommendations, and
genre/keyword discover queries), then ranks candidates by cosine similarity —
excluding anything the user has already watched.

Why IDF + cosine: raw overlap sums let one film with many labels dominate, and
treat generic labels ("based on novel or book") the same as specific ones
("Denis Villeneuve"). Weighting each label by its inverse document frequency
and cosine-normalising both vectors fixes both, so ranking reflects *how
specific* the shared signals are.
"""

from __future__ import annotations

import asyncio
import math
import random
from collections import Counter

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


def _labels(movie: TmdbMovie, people: bool = True) -> list[str]:
    """Feature labels for a movie, namespaced by dimension."""
    out = [f"g:{g}" for g in movie.genre_names]
    out += [f"k:{k}" for k in movie.keywords if k not in JUNK_KEYWORDS]
    if people:
        out += [f"d:{d}" for d in movie.directors]
        out += [f"c:{c}" for c in movie.cast]
    return out


def _unit(vec: dict[str, float]) -> dict[str, float]:
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm == 0:
        return {}
    return {k: v / norm for k, v in vec.items()}


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(v * b.get(k, 0.0) for k, v in a.items())


def quality(movie: TmdbMovie) -> float:
    va = (movie.vote_average or 0) / 10.0
    vc = movie.vote_count or 0
    conf = min(1.0, vc / 3000.0)
    return va * (0.5 + 0.5 * conf)


def popularity_penalty(movie: TmdbMovie) -> float:
    pop = movie.popularity or 0
    return math.log10(pop + 1) / 20.0  # 0 .. ~0.15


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
    watched_ids = {f.tmdb.tmdb_id for f in films if f.tmdb}

    # --- raw taste (used to steer discover queries) --------------------
    raw_genres: Counter[str] = Counter()
    raw_keywords: Counter[str] = Counter()
    for f in films:
        if not f.tmdb:
            continue
        w = _film_weight(f)
        if w <= 0:
            continue
        for g in f.tmdb.genre_names:
            raw_genres[g] += w
        for k in f.tmdb.keywords:
            if k not in JUNK_KEYWORDS:
                raw_keywords[k] += w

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

    # --- candidate pool: similar + recommendations for top seeds ---------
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

    # --- candidate pool: discover by favourite genres / keywords ---------
    top_genres = [g for g, _ in raw_genres.most_common(3)]
    top_keywords = [k for k, _ in raw_keywords.most_common(8)]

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
    async def resolve_watch(wf: WatchlistFilm) -> TmdbMovie | None:
        try:
            return await tmdb.search(wf.title, wf.year)
        except Exception:
            return None

    if watchlist:
        resolved = await asyncio.gather(*[resolve_watch(w) for w in watchlist[:20]])
        for m in resolved:
            if m and m.tmdb_id not in watched_ids:
                add(m, "watchlist")

    if not candidates:
        return []

    # --- IDF weights over the corpus (user films + candidates) -----------
    pool = list(candidates.values())
    df: Counter[str] = Counter()
    for f in films:
        if f.tmdb:
            df.update(set(_labels(f.tmdb)))
    for c in pool:
        df.update(set(_labels(c.movie)))
    n_docs = max(1, sum(1 for f in films if f.tmdb) + len(pool))

    def idf(label: str) -> float:
        return math.log((1 + n_docs) / (1 + df.get(label, 0))) + 1.0

    taste_raw: Counter[str] = Counter()
    for f in films:
        if not f.tmdb:
            continue
        w = _film_weight(f)
        if w <= 0:
            continue
        for label in _labels(f.tmdb):
            taste_raw[label] += w * idf(label)
    taste = _unit(dict(taste_raw))

    def candidate_vec(c: _Candidate) -> dict[str, float]:
        vec: dict[str, float] = {}
        for label in _labels(c.movie):
            vec[label] = idf(label)
        return _unit(vec)

    # --- stage 1: cheap genre-level cosine to pick who to enrich ---------
    pool.sort(
        key=lambda c: (
            0.75 * _cosine(taste, candidate_vec(c))
            + 0.3 * quality(c.movie)
            - popularity_penalty(c.movie)
        ),
        reverse=True,
    )
    refine = [c for c in pool if c.source != "watchlist"][:DETAIL_REFINE_LIMIT]

    async def refine_one(c: _Candidate) -> None:
        try:
            detail = await tmdb.details(c.movie.tmdb_id)
        except Exception:
            return
        if detail:
            c.movie = detail

    await asyncio.gather(*[refine_one(c) for c in refine])

    # --- stage 2: full cosine with keywords/people ----------------------
    def full_score(c: _Candidate) -> float:
        s = 0.85 * _cosine(taste, candidate_vec(c))
        s += 0.30 * quality(c.movie)
        s -= popularity_penalty(c.movie)
        if c.source == "watchlist":
            s += 0.15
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


def _pretty(label: str) -> str:
    kind, _, name = label.partition(":")
    if kind == "d":
        return f"director {name}"
    if kind == "c":
        return name
    return name


def _reason(c: _Candidate, taste: dict[str, float]) -> str:
    if c.source == "watchlist":
        return "Already on your watchlist"
    m = c.movie
    matches = sorted(
        ((taste[lab], lab) for lab in _labels(m) if lab in taste),
        reverse=True,
    )
    if matches:
        labels = [_pretty(lab) for _, lab in matches[:2]]
        return "Plays to your love of " + " and ".join(labels)
    genres = [g for g in m.genre_names]
    if genres:
        return "Matches your taste in " + " & ".join(genres[:2])
    if c.seeds:
        return f"Similar to {sorted(c.seeds)[0]}"
    return "Recommended for you"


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


async def blind_spots(
    films: list[EnrichedFilm],
    tmdb: TmdbClient,
    exclude_ids: set[int] | None = None,
    limit: int = 12,
) -> list[Recommendation]:
    """Acclaimed, highly-rated films in the user's top genres they haven't seen."""
    from .tmdb import GENRES

    watched = {f.tmdb.tmdb_id for f in films if f.tmdb}
    exclude = exclude_ids or set()

    raw_genres: Counter[str] = Counter()
    for f in films:
        if not f.tmdb:
            continue
        w = _film_weight(f)
        if w <= 0:
            continue
        for g in f.tmdb.genre_names:
            raw_genres[g] += w
    top = [g for g, _ in raw_genres.most_common(3)]
    name_to_id = {name: gid for gid, name in GENRES.items()}
    genre_ids = [str(name_to_id[g]) for g in top if g in name_to_id]
    if not genre_ids:
        return []

    results: list[TmdbMovie] = []
    pages = await asyncio.gather(
        *[
            tmdb.discover(
                {
                    "with_genres": "|".join(genre_ids),
                    "sort_by": "vote_average.desc",
                    "vote_count.gte": 2500,
                    "vote_average.gte": 7.0,
                    "include_adult": "false",
                    "page": page,
                }
            )
            for page in range(1, 6)
        ],
        return_exceptions=True,
    )
    for res in pages:
        if not isinstance(res, Exception):
            results.extend(res)

    genre_label = top[0] if top else "film"

    # Bayesian average so widely-acclaimed films beat niche high-score ones.
    prior_count, prior_mean = 10000.0, 7.0

    def bayes(m: TmdbMovie) -> float:
        v = m.vote_count or 0
        r = m.vote_average or 0.0
        return (v * r + prior_count * prior_mean) / (v + prior_count)

    uniq: dict[int, TmdbMovie] = {}
    for m in results:
        if (
            m.tmdb_id in watched
            or m.tmdb_id in exclude
            or not m.vote_average
            or m.vote_count is None
        ):
            continue
        uniq[m.tmdb_id] = m

    ranked = sorted(uniq.values(), key=bayes, reverse=True)

    out: list[Recommendation] = []
    for m in ranked[:limit]:
        out.append(
            Recommendation(
                tmdb_id=m.tmdb_id,
                title=m.title or "Untitled",
                year=m.year,
                poster_url=m.poster_url,
                overview=m.overview,
                tmdb_rating=round(m.vote_average, 1),
                match_score=round(min(99.0, bayes(m) * 10), 1),
                reason=f"Acclaimed {genre_label} you haven't seen",
                source="blindspot",
            )
        )
    return out
