"""Scraper-client tests (no network)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.services.letterboxd import (  # noqa: E402
    LetterboxdBlocked,
    LetterboxdClient,
    LetterboxdError,
)


class FakeCache:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.data.get(key)

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        self.data[key] = value


def make_settings(**overrides) -> Settings:
    values = {
        "tmdb_api_key": None,
        "letterboxd_concurrency": 1,
    }
    values.update(overrides)
    return Settings(**values)


def make_client(**overrides) -> LetterboxdClient:
    return LetterboxdClient(FakeCache(), make_settings(**overrides))


def no_sleep(monkeypatch, client: LetterboxdClient) -> None:
    async def _noop(attempt: int) -> None:
        return None

    monkeypatch.setattr(client, "_backoff", _noop)


def test_retries_until_pass_and_caches(monkeypatch):
    client = make_client()
    no_sleep(monkeypatch, client)
    calls = {"n": 0}

    async def fake_fetch(url: str) -> tuple[int, str]:
        calls["n"] += 1
        if calls["n"] < 3:
            return 403, "<html><title>Just a moment...</title></html>"
        return 200, "<html>real page</html>"

    monkeypatch.setattr(client, "_fetch_once", fake_fetch)
    text = asyncio.run(client._get_text("/dave/films/page/2/"))
    assert text == "<html>real page</html>"
    assert calls["n"] == 3

    # second read comes from the cache
    assert asyncio.run(client._get_text("/dave/films/page/2/")) == text
    assert calls["n"] == 3
    asyncio.run(client.aclose())


def test_raises_blocked_after_attempts(monkeypatch):
    client = make_client()
    no_sleep(monkeypatch, client)
    calls = {"n": 0}

    async def always_blocked(url: str) -> tuple[int, str]:
        calls["n"] += 1
        return 403, "<title>Just a moment...</title>"

    monkeypatch.setattr(client, "_fetch_once", always_blocked)
    with pytest.raises(LetterboxdBlocked):
        asyncio.run(client._get_text("/dave/films/page/9/", attempts=4))
    assert calls["n"] == 4
    asyncio.run(client.aclose())


def test_strict_pages_stop_at_first_blocked(monkeypatch):
    client = make_client()
    order: list[str] = []

    async def fake_get(url: str, attempts: int | None = None) -> str:
        order.append(url)
        if url.endswith("page/2/"):
            raise LetterboxdBlocked("blocked")
        return f"<html>{url}</html>"

    monkeypatch.setattr(client, "_get_text", fake_get)
    with pytest.raises(LetterboxdBlocked):
        asyncio.run(
            client._get_pages(["/page/2/", "/page/3/"], "films", strict=True)
        )
    assert order == ["/page/2/"]


def test_partial_pages_warn_but_continue(monkeypatch):
    client = make_client()

    async def fake_get(url: str, attempts: int | None = None) -> str:
        if url.endswith("page/2/"):
            raise LetterboxdBlocked("blocked")
        return f"<html>{url}</html>"

    monkeypatch.setattr(client, "_get_text", fake_get)
    pages = asyncio.run(client._get_pages(["/page/1/", "/page/2/"], "diary"))
    assert pages == ["<html>/page/1/</html>", None]
    assert any("blocked 1 diary page" in warning for warning in client.warnings)


def test_blocked_analysis_points_at_export(monkeypatch):
    from app import analyze as analyze_mod

    class FakeClient:
        def __init__(self, cache, settings, warnings):
            pass

        async def get_profile(self, username):
            raise LetterboxdBlocked("blocked")

        async def aclose(self):
            pass

    monkeypatch.setattr(analyze_mod, "LetterboxdClient", FakeClient)
    monkeypatch.setattr(analyze_mod, "_tmdb_client", lambda *a, **k: None)
    with pytest.raises(LetterboxdError) as info:
        asyncio.run(
            analyze_mod.analyze(
                "dave", cache=FakeCache(), settings=make_settings(tmdb_api_key=None)
            )
        )
    assert "data export" in str(info.value).lower()
