"""Validate the TMDB client's request/response handling with a mock transport."""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.cache import Cache  # noqa: E402
from app.config import Settings  # noqa: E402
from app.services.tmdb import TmdbClient  # noqa: E402

SEARCH = {
    "page": 1,
    "results": [
        {
            "id": 27205,
            "title": "Inception",
            "overview": "A thief who steals corporate secrets...",
            "release_date": "2010-07-16",
            "poster_path": "/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg",
            "backdrop_path": "/s3TBrRGB1iav7gFOCNx3H31MoES.jpg",
            "genre_ids": [28, 878, 12],
            "vote_average": 8.4,
            "vote_count": 34000,
            "popularity": 120.5,
        }
    ],
}

DETAILS = {
    "id": 27205,
    "title": "Inception",
    "overview": "A thief...",
    "release_date": "2010-07-16",
    "poster_path": "/oYu.jpg",
    "backdrop_path": "/s3T.jpg",
    "genres": [{"id": 28, "name": "Action"}, {"id": 878, "name": "Science Fiction"}],
    "runtime": 148,
    "original_language": "en",
    "production_countries": [{"iso_3166_1": "US", "name": "United States of America"}],
    "vote_average": 8.4,
    "vote_count": 34000,
    "popularity": 120.5,
    "credits": {
        "cast": [{"name": "Leonardo DiCaprio", "order": 0}, {"name": "Elliot Page", "order": 1}],
        "crew": [{"job": "Director", "name": "Christopher Nolan"}],
    },
    "keywords": {"keywords": [{"name": "dream"}, {"name": "heist"}]},
}


def handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/search/movie"):
        return httpx.Response(200, json=SEARCH)
    if path.endswith("/recommendations"):
        return httpx.Response(200, json={"results": SEARCH["results"]})
    if path.endswith("/similar"):
        return httpx.Response(200, json={"results": []})
    if path.endswith("/discover/movie"):
        return httpx.Response(200, json={"results": SEARCH["results"]})
    if path.endswith("/search/keyword"):
        return httpx.Response(200, json={"results": [{"id": 42, "name": "dream"}]})
    if "/movie/" in path:
        return httpx.Response(200, json=DETAILS)
    return httpx.Response(404, json={"status_message": "not found"})


def make_client() -> TmdbClient:
    cache = Cache(tempfile.mktemp(suffix=".sqlite3"))
    settings = Settings(tmdb_api_key="0123456789abcdef0123456789abcdef")
    client = TmdbClient(cache, settings)
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="https://api.themoviedb.org/3"
    )
    return client


def test_search_and_details():
    async def run():
        c = make_client()
        mv = await c.search("Inception", 2010)
        assert mv is not None
        assert mv.tmdb_id == 27205
        assert mv.year == 2010
        assert "Science Fiction" in mv.genre_names
        assert mv.poster_url and mv.poster_url.endswith("/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg")

        full = await c.details(27205)
        assert full.runtime == 148
        assert full.directors == ["Christopher Nolan"]
        assert "Leonardo DiCaprio" in full.cast
        assert full.keywords == ["dream", "heist"]
        assert full.countries == ["United States of America"]
        await c.aclose()

    asyncio.run(run())


def test_recommendations_and_discover():
    async def run():
        c = make_client()
        recs = await c.recommendations(27205)
        assert recs and recs[0].tmdb_id == 27205
        disc = await c.discover({"with_genres": "878", "sort_by": "popularity.desc"})
        assert disc and disc[0].title == "Inception"
        kw = await c._get("/search/keyword", {"query": "dream"})
        assert kw["results"][0]["id"] == 42
        await c.aclose()

    asyncio.run(run())


if __name__ == "__main__":
    test_search_and_details()
    test_recommendations_and_discover()
    print("tmdb client OK")
