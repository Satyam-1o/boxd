"""Relay + retry behaviour tests (no network)."""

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
    is_challenge_page,
    relay_target,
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
        "scraper_relay_url": "https://relay.test",
        "scraper_relay_key": "secret",
        "scraper_relay_attempts": 5,
        "letterboxd_concurrency": 1,
        "scraper_relay_concurrency": 1,
    }
    values.update(overrides)
    return Settings(**values)


def make_client(**overrides) -> LetterboxdClient:
    return LetterboxdClient(FakeCache(), make_settings(**overrides))


def no_sleep(monkeypatch, client: LetterboxdClient) -> None:
    async def _noop(attempt: int) -> None:
        return None

    monkeypatch.setattr(client, "_backoff", _noop)


def test_relay_target_encodes_target():
    url = relay_target(
        "https://relay.test", "secret", "https://letterboxd.com/dave/films/page/2/"
    )
    assert url.startswith("https://relay.test?key=secret&url=")
    assert "letterboxd.com%2Fdave%2Ffilms%2Fpage%2F2%2F" in url


def test_challenge_detection():
    assert is_challenge_page("<title>Just a moment...</title>")
    assert is_challenge_page("<div id='challenge-platform'></div>")
    assert not is_challenge_page("<html><title>Dave's films</title></html>")
    assert not is_challenge_page(None)


def test_retries_until_challenge_passes(monkeypatch):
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
    asyncio.run(client.aclose())


def test_gives_up_after_attempts(monkeypatch):
    client = make_client(scraper_relay_attempts=4)
    no_sleep(monkeypatch, client)
    calls = {"n": 0}

    async def always_blocked(url: str) -> tuple[int, str]:
        calls["n"] += 1
        return 403, "<title>Just a moment...</title>"

    monkeypatch.setattr(client, "_fetch_once", always_blocked)
    with pytest.raises(LetterboxdError):
        asyncio.run(client._get_text("/dave/films/page/9/"))
    assert calls["n"] == 4
    asyncio.run(client.aclose())


def test_success_is_cached(monkeypatch):
    client = make_client()
    no_sleep(monkeypatch, client)
    calls = {"n": 0}

    async def ok(url: str) -> tuple[int, str]:
        calls["n"] += 1
        return 200, "<html>page</html>"

    monkeypatch.setattr(client, "_fetch_once", ok)
    asyncio.run(client._get_text("/dave/films/page/3/"))
    asyncio.run(client._get_text("/dave/films/page/3/"))
    assert calls["n"] == 1
    asyncio.run(client.aclose())


def test_failed_pages_are_tolerated_with_warning(monkeypatch):
    client = make_client()

    async def fake_get(url: str, attempts: int | None = None) -> str:
        if url.endswith("page/2/"):
            raise LetterboxdError("blocked")
        return f"<html>{url}</html>"

    monkeypatch.setattr(client, "_get_text", fake_get)
    pages = asyncio.run(
        client._get_pages(["/a/", "/page/2/", "/c/"], "films")
    )
    assert pages[0] == "<html>/a/</html>"
    assert pages[1] is None
    assert pages[2] == "<html>/c/</html>"
    assert any("blocked 1 films page" in w for w in client.warnings)


def test_strict_films_pages_raise_when_blocked(monkeypatch):
    client = make_client()
    order: list[str] = []

    async def fake_get(url: str, attempts: int | None = None) -> str:
        order.append(url)
        if url.endswith("page/2/"):
            raise LetterboxdBlocked("blocked")
        return f"<html>{url}</html>"

    monkeypatch.setattr(client, "_get_text", fake_get)
    with pytest.raises(LetterboxdBlocked):
        asyncio.run(client._get_pages(["/page/2/", "/page/3/"], "films", strict=True))
    # must stop at the first blocked page
    assert order == ["/page/2/"]


def test_blocked_translates_to_export_hint(monkeypatch):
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


def test_backoff_pauses_after_failure_streak(monkeypatch):
    client = make_client()
    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr("app.services.letterboxd.asyncio.sleep", fake_sleep)
    for i in range(5):
        asyncio.run(client._backoff(i))
    assert len(slept) == 5
    # later retries in a failure streak wait longer than the first
    assert slept[-1] > slept[0]
    assert slept[-1] >= 4.0
