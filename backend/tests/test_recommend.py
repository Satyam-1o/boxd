"""Exercise the recommendation engine with a fake TMDB client (no network)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas import EnrichedFilm, TmdbMovie, WatchlistFilm  # noqa: E402
from app.services.recommend import recommend  # noqa: E402


def movie(tmdb_id, title, year, genres, genre_ids, va=7.5, vc=1000, pop=10.0,
          directors=(), keywords=(), cast=()):
    return TmdbMovie(
        tmdb_id=tmdb_id, title=title, year=year,
        genre_names=list(genres), genre_ids=list(genre_ids),
        vote_average=va, vote_count=vc, popularity=pop,
        directors=list(directors), keywords=list(keywords), cast=list(cast),
        overview=f"{title} overview",
    )


class FakeTmdb:
    def __init__(self):
        self.catalog = {
            3: movie(3, "Arrival", 2016, ["Science Fiction", "Drama"], [878, 18], keywords=["alien", "time"], directors=["Denis Villeneuve"]),
            4: movie(4, "Blade Runner 2049", 2017, ["Science Fiction"], [878], keywords=["dystopia"], directors=["Denis Villeneuve"]),
            5: movie(5, "Moon", 2009, ["Science Fiction"], [878], va=7.0, vc=800, keywords=["space", "alien"]),
            6: movie(6, "Watchlisted Flick", 2020, ["Drama"], [18], va=6.9, vc=300),
        }

    async def recommendations(self, tid, page=1):
        return [self.catalog[3]] if tid == 1 else []

    async def similar(self, tid, page=1):
        return [self.catalog[4]] if tid == 1 else []

    async def discover(self, params):
        return [self.catalog[5]]

    async def search(self, title, year):
        return self.catalog[6]

    async def details(self, tid):
        return self.catalog.get(tid)

    async def _get(self, path, params=None):
        if path == "/search/keyword":
            return {"results": [{"id": 100 + i}]}
        return {"results": []}


def seed(tmdb_id, title, year, rating, liked, genres, gids):
    return EnrichedFilm(
        slug=title.lower().replace(" ", "-"), title=title, year=year,
        rating=rating, liked=liked,
        tmdb=movie(tmdb_id, title, year, genres, gids, directors=["Denis Villeneuve"]),
    )


def test_recommend_engine():
    films = [
        seed(1, "Inception", 2010, 5.0, True, ["Science Fiction", "Action"], [878, 28]),
        seed(2, "Interstellar", 2014, 4.5, True, ["Science Fiction"], [878]),
    ]
    watchlist = [WatchlistFilm(slug="watchlisted-flick", title="Watchlisted Flick", year=2020)]
    recs = asyncio.run(recommend(films, watchlist, FakeTmdb()))

    ids = {r.tmdb_id for r in recs}
    assert recs, "expected recommendations"
    assert 1 not in ids and 2 not in ids, "must exclude already-watched films"
    assert {3, 4, 5}.issubset(ids), "expected candidates from all pools"
    assert 6 in ids, "expected watchlist candidate"
    assert all(r.match_score >= 60 for r in recs)
    assert all(r.reason for r in recs)
    wl = [r for r in recs if r.source == "watchlist"]
    assert wl and wl[0].reason == "Already on your watchlist"
    # ordering should be monotonic by score
    scores = [r.match_score for r in recs]
    assert scores == sorted(scores, reverse=True)


if __name__ == "__main__":
    test_recommend_engine()
    print("recommend engine OK")
