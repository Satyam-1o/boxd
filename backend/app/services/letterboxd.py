"""Letterboxd scraper.

Uses the public profile pages plus the official RSS feed. All HTTP responses
are cached on disk (see :mod:`app.cache`) so repeat lookups are cheap and we
stay polite to letterboxd.com.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
import xml.etree.ElementTree as ET
from datetime import date
from urllib.parse import urlencode

import cloudscraper
import httpx
from selectolax.lexbor import LexborHTMLParser

from ..cache import Cache
from ..config import Settings
from ..schemas import DiaryEntry, ProfileHeader, WatchedFilm, WatchlistFilm

BASE = "https://letterboxd.com"

_USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_TITLE_YEAR_RE = re.compile(r"^(?P<title>.*?)\s*\((?P<year>\d{4})\)\s*$")
_DATE_HREF_RE = re.compile(r"/for/(\d{4})/(\d{2})/(\d{2})/")


class LetterboxdError(Exception):
    """Base error for scraping problems."""


class LetterboxdBlocked(LetterboxdError):
    """Cloudflare challenged/blocked the request after all retries."""


class ProfileNotFound(LetterboxdError):
    pass


class ProfilePrivate(LetterboxdError):
    pass


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def username_from_input(raw: str) -> str:
    """Accept a full URL, ``letterboxd.com/user`` or a bare username."""
    value = (raw or "").strip()
    if not value:
        raise LetterboxdError("Please enter a Letterboxd profile or username.")
    value = value.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    # strip scheme + host
    value = re.sub(r"^https?://", "", value, flags=re.I)
    value = re.sub(r"^(www\.)?letterboxd\.com/", "", value, flags=re.I)
    # now value may be "user" or "user/films" etc — take first segment
    value = value.split("/", 1)[0]
    if not _USERNAME_RE.match(value):
        raise LetterboxdError(f"'{raw}' does not look like a Letterboxd username.")
    return value


def _clean(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _split_title_year(name: str) -> tuple[str, int | None]:
    m = _TITLE_YEAR_RE.match(name.strip())
    if m:
        return m.group("title").strip(), int(m.group("year"))
    return name.strip(), None


def _parse_viewingdata(node) -> tuple[float | None, bool]:
    rating: float | None = None
    liked = False
    for span in node.css("span"):
        cls = span.attributes.get("class") or ""
        m = re.search(r"rated-(\d+)", cls)
        if m:
            rating = int(m.group(1)) / 2
        if "icon-liked" in cls or "liked" in cls.split():
            liked = True
    return rating, liked


def _letterboxd_id(uid: str | None) -> int | None:
    if uid and ":" in uid:
        num = uid.split(":", 1)[1]
        if num.isdigit():
            return int(num)
    return None


def _max_page(doc, pattern: re.Pattern[str]) -> int:
    pages = [1]
    for a in doc.css("a"):
        href = a.attributes.get("href") or ""
        m = pattern.search(href)
        if m:
            pages.append(int(m.group(1)))
    return max(pages)


# --------------------------------------------------------------------------
# Page parsers (kept pure so they are easy to test with HTML fixtures)
# --------------------------------------------------------------------------
def parse_films_page(html: str) -> list[WatchedFilm]:
    doc = LexborHTMLParser(html)
    viewing: dict[str, object] = {}
    for p in doc.css("p.poster-viewingdata"):
        uid = p.attributes.get("data-item-uid")
        if uid:
            viewing[uid] = p

    films: list[WatchedFilm] = []
    for poster in doc.css('div.react-component[data-component-class="LazyPoster"]'):
        raw_ident = poster.attributes.get("data-postered-identifier")
        if not raw_ident:
            continue
        try:
            ident = json.loads(raw_ident)
        except json.JSONDecodeError:
            continue
        uid = ident.get("uid")
        if not uid or not str(uid).startswith("film:"):
            continue
        slug = poster.attributes.get("data-item-slug")
        if not slug:
            continue
        title, year = _split_title_year(poster.attributes.get("data-item-name") or "")
        rating, liked = (None, False)
        node = viewing.get(uid)
        if node is not None:
            rating, liked = _parse_viewingdata(node)
        films.append(
            WatchedFilm(
                letterboxd_id=_letterboxd_id(uid),
                slug=slug,
                title=title,
                year=year,
                rating=rating,
                liked=liked,
            )
        )
    return films


def parse_watchlist_page(html: str) -> list[WatchlistFilm]:
    doc = LexborHTMLParser(html)
    out: list[WatchlistFilm] = []
    for poster in doc.css('div.react-component[data-component-class="LazyPoster"]'):
        raw_ident = poster.attributes.get("data-postered-identifier")
        if not raw_ident:
            continue
        try:
            ident = json.loads(raw_ident)
        except json.JSONDecodeError:
            continue
        uid = ident.get("uid")
        if not uid or not str(uid).startswith("film:"):
            continue
        slug = poster.attributes.get("data-item-slug")
        if not slug:
            continue
        title, year = _split_title_year(poster.attributes.get("data-item-name") or "")
        out.append(
            WatchlistFilm(
                letterboxd_id=_letterboxd_id(uid),
                slug=slug,
                title=title,
                year=year,
            )
        )
    return out


def parse_diary_page(html: str) -> list[DiaryEntry]:
    doc = LexborHTMLParser(html)
    entries: list[DiaryEntry] = []
    for row in doc.css("tr.diary-entry-row"):
        uid = row.attributes.get("data-production-uid")
        lb_id = _letterboxd_id(uid)

        watched: date | None = None
        for a in row.css("a"):
            href = a.attributes.get("href") or ""
            m = _DATE_HREF_RE.search(href)
            if m:
                try:
                    watched = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
                except ValueError:
                    watched = None
                break

        slug = None
        title = None
        year = None
        poster = row.css_first('div.react-component[data-component-class="LazyPoster"]')
        if poster is not None:
            slug = poster.attributes.get("data-item-slug")
            title, year = _split_title_year(poster.attributes.get("data-item-name") or "")
        if not slug:
            for a in row.css("a"):
                href = a.attributes.get("href") or ""
                m = re.search(r"/film/([^/]+)/", href)
                if m:
                    slug = m.group(1)
                    break
        prod = row.css_first("td.col-production")
        if title is None and prod is not None:
            img = prod.css_first("img")
            title = _clean(img.attributes.get("alt")) if img is not None else None
        if title is None and prod is not None:
            title = _clean(prod.text())
        if year is None:
            year_cell = row.css_first("td.col-releaseyear")
            if year_cell is not None:
                ytxt = _clean(year_cell.text())
                if ytxt.isdigit():
                    year = int(ytxt)

        rating, liked = (None, False)
        rating_cell = row.css_first("td.col-rating")
        if rating_cell is not None:
            for span in rating_cell.css("span"):
                cls = span.attributes.get("class") or ""
                m = re.search(r"rated-(\d+)", cls)
                if m:
                    rating = int(m.group(1)) / 2
        if row.css_first("td.col-like span.icon-liked") is not None:
            liked = True

        rewatch = False
        rewatch_cell = row.css_first("td.col-rewatch")
        if rewatch_cell is not None:
            # letterboxd marks non-rewatches with 'icon-status-off'
            cls = rewatch_cell.attributes.get("class") or ""
            rewatch = "icon-status-off" not in cls

        entries.append(
            DiaryEntry(
                letterboxd_id=lb_id,
                slug=slug,
                title=title,
                year=year,
                rating=rating,
                liked=liked,
                rewatch=rewatch,
                watched_date=watched,
            )
        )
    return entries


def parse_favorite_films(html: str) -> list[WatchlistFilm]:
    doc = LexborHTMLParser(html)
    section = doc.css_first("section#favourites")
    if section is None:
        return []
    out: list[WatchlistFilm] = []
    for poster in section.css('div.react-component[data-component-class="LazyPoster"]'):
        slug = poster.attributes.get("data-item-slug")
        if not slug:
            continue
        title, year = _split_title_year(poster.attributes.get("data-item-name") or "")
        out.append(WatchlistFilm(slug=slug, title=title, year=year))
    return out


def parse_profile(html: str) -> ProfileHeader:
    doc = LexborHTMLParser(html)
    stats: dict[str, str] = {}
    for h4 in doc.css("h4.profile-statistic"):
        value_el = h4.css_first("span.value")
        def_el = h4.css_first("span.definition")
        if value_el is None or def_el is None:
            continue
        stats[_clean(def_el.text()).lower()] = _clean(value_el.text())

    def _num(key: str) -> int | None:
        raw = stats.get(key)
        if not raw:
            return None
        digits = re.sub(r"[^\d]", "", raw)
        return int(digits) if digits else None

    avatar = None
    avatar_el = doc.css_first(".profile-avatar img, img.avatar, .avatar img")
    if avatar_el is not None:
        avatar = avatar_el.attributes.get("src")
    if not avatar:
        og_img = doc.css_first('meta[property="og:image"]')
        if og_img is not None:
            src = og_img.attributes.get("content")
            # og:image for the profile is the avatar
            if src and "gravatar" in src:
                avatar = src

    display_name = None
    name_el = (
        doc.css_first("h1.person-display-name .label")
        or doc.css_first(".displayname .label")
        or doc.css_first(".profile-name")
    )
    if name_el is not None:
        display_name = _clean(name_el.text()) or None

    # Bio + "Member since" live in the og:description meta tag, e.g.
    # "... 2,627 films watched. Favorites: A (2000), B (2001). Bio: Member since 12/11/2011 ..."
    bio = None
    member_since = None
    og_desc = doc.css_first('meta[property="og:description"]')
    desc = og_desc.attributes.get("content") if og_desc is not None else None
    if desc:
        m = re.search(r"Bio:\s*(.*)$", desc, re.S)
        if m:
            bio = _clean(m.group(1))[:1000] or None
        m2 = re.search(r"Member since\s+([0-9/]+)", desc)
        if m2:
            member_since = m2.group(1)

    return ProfileHeader(
        username="",
        display_name=display_name,
        avatar_url=avatar,
        films=_num("films"),
        this_year=_num("this year"),
        lists=_num("lists"),
        followers=_num("followers"),
        following=_num("following"),
        bio=bio,
        member_since=member_since,
        favorite_films=parse_favorite_films(html),
    )


def _is_private(html: str) -> bool:
    low = html.lower()
    return "this profile is private" in low or "profile is private" in low


# Cloudflare serves these instead of the page when it challenges a request.
_CHALLENGE_MARKERS = (
    "just a moment",
    "challenge-platform",
    "cf-challenge",
    "attention required",
    "checking your browser",
    "enable javascript and cookies to continue",
)


def is_challenge_page(text: str | None) -> bool:
    """True when a response is a Cloudflare challenge rather than real HTML."""
    if not text:
        return False
    head = text[:4000].lower()
    return any(marker in head for marker in _CHALLENGE_MARKERS)


def relay_target(relay_url: str, key: str, target: str) -> str:
    """Build ``relay?key=…&url=<encoded target>`` for the Cloudflare Worker."""
    params = {"key": key, "url": target}
    joiner = "&" if "?" in relay_url else "?"
    return f"{relay_url}{joiner}{urlencode(params)}"


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------
class LetterboxdClient:
    def __init__(
        self,
        cache: Cache,
        settings: Settings,
        warnings: list[str] | None = None,
    ) -> None:
        self.cache = cache
        self.settings = settings
        self.warnings: list[str] = warnings if warnings is not None else []
        self._relay_url = (settings.scraper_relay_url or "").strip() or None
        self._relay_key = settings.scraper_relay_key or ""
        self._relay_attempts = max(1, settings.scraper_relay_attempts)
        self._relay_interval = max(0.0, settings.scraper_relay_interval)
        self._relay_next_at = 0.0
        self._relay_fail_streak = 0
        self._sem = asyncio.Semaphore(max(1, settings.letterboxd_concurrency))
        self._page_cache_ttl = settings.cache_ttl_hours * 3600

        if self._relay_url:
            # Requests go through a Cloudflare Worker, which fetches from
            # Cloudflare's network and passes most challenges; retries absorb
            # the rest. No local challenge-solving client needed.
            self._scraper = None
            self._relay = httpx.AsyncClient(
                timeout=settings.letterboxd_timeout, follow_redirects=True
            )
            self._relay_sem: asyncio.Semaphore | None = asyncio.Semaphore(
                max(1, settings.scraper_relay_concurrency)
            )
        else:
            self._relay = None
            self._relay_sem = None
            # cloudscraper solves Cloudflare's JS challenge — AWS/datacenter IPs
            # get a "Just a moment..." 403 that plain HTTP clients (even with
            # browser TLS fingerprints) cannot pass.
            self._scraper = cloudscraper.create_scraper(
                browser={
                    "browser": "chrome",
                    "platform": "linux",
                    "desktop": True,
                    "mobile": False,
                }
            )

    async def aclose(self) -> None:
        if self._scraper is not None:
            self._scraper.close()
        if self._relay is not None:
            await self._relay.aclose()

    async def _fetch_once(self, url: str) -> tuple[int, str]:
        if self._relay is not None:
            target = relay_target(self._relay_url, self._relay_key, f"{BASE}{url}")
            assert self._relay_sem is not None
            async with self._relay_sem:
                loop = asyncio.get_running_loop()
                wait = self._relay_next_at - loop.time()
                if wait > 0:
                    await asyncio.sleep(wait)
                self._relay_next_at = loop.time() + self._relay_interval
                resp = await self._relay.get(target)
            return resp.status_code, resp.text

        assert self._scraper is not None
        async with self._sem:
            resp = await asyncio.to_thread(
                self._scraper.get,
                f"{BASE}{url}",
                timeout=self.settings.letterboxd_timeout,
            )
        return resp.status_code, resp.text

    async def _backoff(self, attempt: int) -> None:
        if self._relay is not None:
            # Rapid retries get the Worker's egress challenged even harder, so
            # back off progressively and pause when we see a streak of blocks.
            self._relay_fail_streak += 1
            delay = min(4.0, 0.8 * (1.5 ** min(attempt, 8)))
            if self._relay_fail_streak >= 4:
                delay += min(10.0, 3.0 * (self._relay_fail_streak - 3))
            delay += random.uniform(0.0, 0.3)
        else:
            delay = 1.5 * (attempt + 1)
        await asyncio.sleep(delay)

    async def _get_text(self, url: str, attempts: int | None = None) -> str | None:
        key = f"lb:{url}"
        cached = self.cache.get(key)
        if cached is not None:
            return cached

        limit = attempts or (
            self._relay_attempts if self._relay is not None else 3
        )
        last_exc: LetterboxdError | None = None
        for attempt in range(max(1, limit)):
            try:
                status, text = await self._fetch_once(url)
            except Exception as exc:  # noqa: BLE001
                last_exc = LetterboxdError(f"request failed for {url}: {exc}")
                await self._backoff(attempt)
                continue
            if status == 404:
                return None
            if status == 200:
                if self._relay is not None and is_challenge_page(text):
                    last_exc = LetterboxdBlocked(
                        f"letterboxd.com served a bot challenge (HTTP 403) for {url}"
                    )
                    await self._backoff(attempt)
                    continue
                self.cache.set(key, text, ttl=self._page_cache_ttl)
                self._relay_fail_streak = 0
                return text
            if status in (403, 429, 503):
                last_exc = LetterboxdBlocked(
                    f"letterboxd.com returned HTTP {status} for {url}"
                )
                await self._backoff(attempt)
                continue
            raise LetterboxdError(f"letterboxd.com returned HTTP {status} for {url}")
        if last_exc:
            raise last_exc
        return None

    async def _get_pages(
        self, urls: list[str], label: str, *, strict: bool = False
    ) -> list[str | None]:
        """Fetch pages (paced), tolerating the occasional blocked page."""
        if strict:
            # Fail fast: don't burn time on later pages when one is blocked.
            pages: list[str | None] = []
            for url in urls:
                try:
                    pages.append(await self._get_text(url))
                except LetterboxdBlocked as exc:
                    raise LetterboxdBlocked(
                        f"Letterboxd's bot protection blocked a {label} page "
                        f"after retrying ({url})."
                    ) from exc
            return pages

        results = await asyncio.gather(
            *[self._get_text(url) for url in urls], return_exceptions=True
        )
        pages = []
        failed = 0
        for result in results:
            if isinstance(result, BaseException):
                failed += 1
                pages.append(None)
            else:
                pages.append(result)
        if failed:
            self.warnings.append(
                f"Letterboxd's bot protection blocked {failed} {label} page(s); "
                "stats use the pages we could read."
            )
        return pages

    async def _fallback_profile(self, username: str) -> ProfileHeader:
        """Build a header from RSS when the profile root is blocked."""
        display = None
        try:
            rss = await self._get_text(f"/{username}/rss/")
        except LetterboxdError:
            rss = None
        if rss:
            m = re.search(r"<channel>.*?<title>(.*?)</title>", rss, re.S)
            if m:
                display = _clean(re.sub(r"^Letterboxd\s*-\s*", "", m.group(1))) or None
        return ProfileHeader(username=username, display_name=display)

    # -- profile ---------------------------------------------------------
    async def get_profile(self, username: str) -> ProfileHeader:
        try:
            html = await self._get_text(
                f"/{username}/",
                attempts=3 if self._relay is not None else None,
            )
        except LetterboxdError:
            return await self._fallback_profile(username)
        if html is None or "Not Found" in html[:2000] and "profile" not in html.lower():
            raise ProfileNotFound(f"Letterboxd user '{username}' was not found.")
        title = re.search(r"<title>(.*?)</title>", html, re.S)
        if title and "Not Found" in title.group(1):
            raise ProfileNotFound(f"Letterboxd user '{username}' was not found.")
        if _is_private(html):
            raise ProfilePrivate(
                f"'{username}' has a private profile. Only public profiles can be analyzed."
            )
        profile = parse_profile(html)
        if not profile.display_name and profile.films is None and not profile.favorite_films:
            # Sometimes the relay returns an interstitial that isn't a real page.
            return await self._fallback_profile(username)
        profile.username = username
        return profile

    # -- films -----------------------------------------------------------
    async def get_films(self, username: str, on_page=None) -> list[WatchedFilm]:
        first = await self._get_text(f"/{username}/films/")
        if first is None:
            raise ProfileNotFound(f"Could not read films for '{username}'.")
        films = parse_films_page(first)
        doc = LexborHTMLParser(first)
        total_pages = _max_page(doc, re.compile(r"/films/page/(\d+)/"))
        pages = min(total_pages, self.settings.max_pages)
        if on_page:
            on_page(1, pages)
        if pages <= 1:
            return films
        results = await self._get_pages(
            [f"/{username}/films/page/{n}/" for n in range(2, pages + 1)],
            "films",
            strict=True,
        )
        for idx, html in enumerate(results, start=2):
            if html:
                films.extend(parse_films_page(html))
            if on_page:
                on_page(idx, pages)
        # dedupe by slug
        seen: set[str] = set()
        unique: list[WatchedFilm] = []
        for f in films:
            if f.slug in seen:
                continue
            seen.add(f.slug)
            unique.append(f)
        return unique

    # -- watchlist -------------------------------------------------------
    async def get_watchlist(self, username: str) -> list[WatchlistFilm]:
        try:
            first = await self._get_text(f"/{username}/watchlist/")
        except LetterboxdError:
            self.warnings.append("Couldn't read your watchlist — skipping it.")
            return []
        if first is None:
            return []
        items = parse_watchlist_page(first)
        doc = LexborHTMLParser(first)
        total_pages = _max_page(doc, re.compile(r"/watchlist/page/(\d+)/"))
        pages = min(total_pages, self.settings.max_pages)
        if pages > 1:
            results = await self._get_pages(
                [
                    f"/{username}/watchlist/page/{n}/"
                    for n in range(2, pages + 1)
                ],
                "watchlist",
            )
            for html in results:
                if html:
                    items.extend(parse_watchlist_page(html))
        seen: set[str] = set()
        unique: list[WatchlistFilm] = []
        for f in items:
            if f.slug in seen:
                continue
            seen.add(f.slug)
            unique.append(f)
        return unique

    # -- diary -----------------------------------------------------------
    async def get_diary(self, username: str) -> list[DiaryEntry]:
        try:
            first = await self._get_text(f"/{username}/diary/")
        except LetterboxdError:
            self.warnings.append("Couldn't read your diary — skipping it.")
            return []
        if first is None:
            return []
        entries = parse_diary_page(first)
        doc = LexborHTMLParser(first)
        total_pages = _max_page(doc, re.compile(r"/diary/films/page/(\d+)/"))
        pages = min(total_pages, self.settings.diary_max_pages)
        if pages > 1:
            results = await self._get_pages(
                [f"/{username}/diary/films/page/{n}/" for n in range(2, pages + 1)],
                "diary",
            )
            for html in results:
                if html:
                    entries.extend(parse_diary_page(html))
        return entries

    # -- rss -------------------------------------------------------------
    async def get_rss(self, username: str) -> tuple[list[dict], dict[str, int]]:
        """Return (entries, slug -> tmdb_id) from the official RSS feed."""
        try:
            text = await self._get_text(
                f"/{username}/rss/",
                attempts=3 if self._relay is not None else None,
            )
        except LetterboxdError:
            return [], {}
        if not text:
            return [], {}
        try:
            root = ET.fromstring(text)
        except ET.ParseError:
            return [], {}
        ns = {
            "letterboxd": "https://letterboxd.com",
            "tmdb": "https://themoviedb.org",
        }
        entries: list[dict] = []
        tmdb_ids: dict[str, int] = {}
        for item in root.iter("item"):
            link = (item.findtext("link") or "").strip()
            slug = None
            m = re.search(r"/film/([^/]+)/", link)
            if m:
                slug = m.group(1)
            tmdb_el = item.find("tmdb:movieId", ns)
            tmdb_id = None
            if tmdb_el is not None and (tmdb_el.text or "").strip().isdigit():
                tmdb_id = int(tmdb_el.text.strip())
            if slug and tmdb_id:
                tmdb_ids[slug] = tmdb_id
            entries.append(
                {
                    "title": _clean(item.findtext("letterboxd:filmTitle", namespaces=ns)),
                    "year": item.findtext("letterboxd:filmYear", namespaces=ns),
                    "rating": item.findtext("letterboxd:memberRating", namespaces=ns),
                    "liked": (item.findtext("letterboxd:memberLike", namespaces=ns) == "Yes"),
                    "watched_date": item.findtext(
                        "letterboxd:watchedDate", namespaces=ns
                    ),
                    "tmdb_id": tmdb_id,
                    "slug": slug,
                }
            )
        return entries, tmdb_ids
