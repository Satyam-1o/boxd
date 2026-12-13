"""Thin async TMDB client with disk caching.

Supports both v3 API keys (``?api_key=``) and v4 read access tokens
(``Authorization: Bearer``); the shape of the supplied key is auto-detected.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from ..cache import Cache
from ..config import Settings
from ..schemas import TMDB_PROFILE_BASE, TmdbMovie

BASE = "https://api.themoviedb.org/3"

# TMDB movie genre ids are fixed; hardcode so we don't need a lookup call.
GENRES: dict[int, str] = {
    28: "Action",
    12: "Adventure",
    16: "Animation",
    35: "Comedy",
    80: "Crime",
    99: "Documentary",
    18: "Drama",
    10751: "Family",
    14: "Fantasy",
    36: "History",
    27: "Horror",
    10402: "Music",
    9648: "Mystery",
    10749: "Romance",
    878: "Science Fiction",
    10770: "TV Movie",
    53: "Thriller",
    10752: "War",
    37: "Western",
}


def genre_names(ids: list[int]) -> list[str]:
    return [GENRES[i] for i in ids if i in GENRES]


# TMDB keywords that are technical/meta noise and hurt taste matching.
JUNK_KEYWORDS: frozenset[str] = frozenset(
    {
        "aftercreditsstinger",
        "duringcreditsstinger",
        "3d animation",
        "imax",
        "woman director",
        "movie theater",
    }
)


class TmdbDisabled(Exception):
    pass


class TmdbClient:
    def __init__(self, cache: Cache, settings: Settings) -> None:
        if not settings.tmdb_api_key:
            raise TmdbDisabled("TMDB_API_KEY is not configured")
        self.cache = cache
        self.settings = settings
        self._key = settings.tmdb_api_key
        self._is_bearer = self._looks_like_bearer(self._key)
        self._sem = asyncio.Semaphore(max(1, settings.tmdb_concurrency))
        self._client = httpx.AsyncClient(base_url=BASE, timeout=30.0)
        self._ttl = settings.tmdb_cache_ttl_hours * 3600

    @staticmethod
    def _looks_like_bearer(key: str) -> bool:
        return key.count(".") == 2 and len(key) > 60

    async def aclose(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> dict:
        params = dict(params or {})
        cache_key = f"tmdb:{path}:{sorted(params.items())}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached
        headers = {}
        if self._is_bearer:
            headers["Authorization"] = f"Bearer {self._key}"
        else:
            params["api_key"] = self._key
        last: httpx.Response | None = None
        for attempt in range(4):
            async with self._sem:
                resp = await self._client.get(path, params=params, headers=headers)
            if resp.status_code == 429:
                last = resp
                await asyncio.sleep(1.0 * (attempt + 1))
                continue
            resp.raise_for_status()
            data = resp.json()
            self.cache.set(cache_key, data, ttl=self._ttl)
            return data
        if last is not None:
            last.raise_for_status()
        raise RuntimeError("unreachable")

    # -- builders --------------------------------------------------------
    @staticmethod
    def _from_search(item: dict) -> TmdbMovie:
        rd = item.get("release_date") or ""
        year = int(rd[:4]) if rd[:4].isdigit() else None
        gids = list(item.get("genre_ids") or [])
        return TmdbMovie(
            tmdb_id=item["id"],
            title=item.get("title") or item.get("name"),
            year=year,
            release_date=rd or None,
            overview=item.get("overview"),
            genre_ids=gids,
            genre_names=genre_names(gids),
            vote_average=item.get("vote_average"),
            vote_count=item.get("vote_count"),
            popularity=item.get("popularity"),
            poster_path=item.get("poster_path"),
            backdrop_path=item.get("backdrop_path"),
        )

    @staticmethod
    def _from_details(item: dict) -> TmdbMovie:
        rd = item.get("release_date") or ""
        year = int(rd[:4]) if rd[:4].isdigit() else None
        gids = [g["id"] for g in item.get("genres", [])]
        credits = item.get("credits") or {}
        crew = credits.get("crew") or []
        cast = credits.get("cast") or []
        kw = (item.get("keywords") or {}).get("keywords") or []
        director_images = {
            c["name"]: TMDB_PROFILE_BASE + c["profile_path"]
            for c in crew
            if c.get("job") == "Director" and c.get("profile_path")
        }
        cast_images = {
            c["name"]: TMDB_PROFILE_BASE + c["profile_path"]
            for c in cast[:12]
            if c.get("profile_path")
        }
        return TmdbMovie(
            tmdb_id=item["id"],
            title=item.get("title"),
            year=year,
            release_date=rd or None,
            overview=item.get("overview"),
            genre_ids=gids,
            genre_names=[g["name"] for g in item.get("genres", [])],
            vote_average=item.get("vote_average"),
            vote_count=item.get("vote_count"),
            popularity=item.get("popularity"),
            poster_path=item.get("poster_path"),
            backdrop_path=item.get("backdrop_path"),
            runtime=item.get("runtime"),
            original_language=item.get("original_language"),
            countries=[c.get("name") for c in item.get("production_countries", [])],
            directors=[c["name"] for c in crew if c.get("job") == "Director"],
            cast=[c["name"] for c in cast[:12]],
            director_images=director_images,
            cast_images=cast_images,
            keywords=[k["name"] for k in kw[:25]],
        )

    # -- API -------------------------------------------------------------
    async def search(self, title: str, year: int | None) -> TmdbMovie | None:
        params: dict[str, Any] = {"query": title, "include_adult": "false"}
        if year:
            params["year"] = year
        data = await self._get("/search/movie", params)
        results = data.get("results") or []
        if not results:
            return None
        # prefer an exact-ish year match
        if year:
            for item in results:
                rd = item.get("release_date") or ""
                if rd[:4] == str(year):
                    return self._from_search(item)
        return self._from_search(results[0])

    async def details(self, tmdb_id: int) -> TmdbMovie | None:
        data = await self._get(
            f"/movie/{tmdb_id}", {"append_to_response": "credits,keywords"}
        )
        if not data or data.get("success") is False:
            return None
        return self._from_details(data)

    async def recommendations(self, tmdb_id: int, page: int = 1) -> list[TmdbMovie]:
        data = await self._get(f"/movie/{tmdb_id}/recommendations", {"page": page})
        return [self._from_search(i) for i in data.get("results", [])]

    async def similar(self, tmdb_id: int, page: int = 1) -> list[TmdbMovie]:
        data = await self._get(f"/movie/{tmdb_id}/similar", {"page": page})
        return [self._from_search(i) for i in data.get("results", [])]

    async def discover(self, params: dict[str, Any]) -> list[TmdbMovie]:
        data = await self._get("/discover/movie", params)
        return [self._from_search(i) for i in data.get("results", [])]
