"""Parse a Letterboxd data export.

Letterboxd → Settings → Data → Export produces a ZIP with CSVs such as
``watched.csv``, ``ratings.csv``, ``diary.csv``, ``watchlist.csv`` and
``likes/films.csv``. Importing it sidesteps scraping entirely, is complete
(every logged film, not just the pages a scraper can reach) and is friendly to
Letterboxd's terms of service.

The parser is deliberately forgiving: CSVs are matched by file name, columns
are looked up case-insensitively, and anything unparseable is skipped rather
than failing the whole import.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date

from ..schemas import DiaryEntry, WatchlistFilm, WatchedFilm

MAX_UNCOMPRESSED_BYTES = 200 * 1024 * 1024

_FILM_HREF_RE = re.compile(r"/film/([^/?#]+)")
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


class ExportError(Exception):
    """Raised when an upload is not a usable Letterboxd export."""


@dataclass
class ExportedLibrary:
    films: list[WatchedFilm] = field(default_factory=list)
    diary: list[DiaryEntry] = field(default_factory=list)
    watchlist: list[WatchlistFilm] = field(default_factory=list)
    # Only present in some exports; used to restore the profile's pinned four.
    favorites: list[WatchlistFilm] = field(default_factory=list)
    username: str | None = None
    display_name: str | None = None
    bio: str | None = None
    member_since: str | None = None


# --------------------------------------------------------------------------
# Field helpers
# --------------------------------------------------------------------------
def _row_get(row: dict[str, str], *names: str) -> str:
    """Case/space-insensitive column lookup."""
    wanted = {n.lower().replace(" ", "") for n in names}
    for key, value in row.items():
        if key is None:
            continue
        if key.lower().replace(" ", "") in wanted:
            return (value or "").strip()
    return ""


def _slug(uri: str, title: str) -> str:
    match = _FILM_HREF_RE.search(uri or "")
    if match:
        return match.group(1)
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "").lower()).strip("-")
    return slug or "film"


def _year(value: str) -> int | None:
    value = (value or "").strip()[:4]
    return int(value) if value.isdigit() else None


def _rating(value: str) -> float | None:
    try:
        rating = float((value or "").strip())
    except ValueError:
        return None
    return rating if 0.5 <= rating <= 5.0 else None


def _date(value: str) -> date | None:
    match = _DATE_RE.match((value or "").strip())
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def _truthy(value: str) -> bool:
    return (value or "").strip().lower() in {"yes", "true", "1", "y"}


# --------------------------------------------------------------------------
# CSV / ZIP plumbing
# --------------------------------------------------------------------------
def _read_csv(raw: bytes) -> list[dict[str, str]]:
    text = raw.decode("utf-8-sig", errors="replace")
    return [
        {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        for row in csv.DictReader(io.StringIO(text))
        if any((v or "").strip() for v in row.values())
    ]


def _find(name: str, suffix: str) -> bool:
    """Match ``profile.csv`` as well as nested ``likes/films.csv``."""
    lower = name.lower()
    return lower == suffix.lower() or lower.endswith("/" + suffix.lower())


def _sheets(files: dict[str, bytes], suffix: str) -> list[list[dict[str, str]]]:
    return [_read_csv(raw) for name, raw in files.items() if _find(name, suffix)]


def _rows(files: dict[str, bytes], *suffixes: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for suffix in suffixes:
        for sheet in _sheets(files, suffix):
            out.extend(sheet)
    return out


def parse_export(data: bytes) -> ExportedLibrary:
    """Parse a Letterboxd export ZIP (or a single CSV) into a library."""
    if not data:
        raise ExportError("The uploaded file is empty.")

    if zipfile.is_zipfile(io.BytesIO(data)):
        files = _read_zip(data)
    else:
        files = _read_plain(data)

    watched = _rows(files, "watched.csv", "watched.csv.txt")
    ratings = _rows(files, "ratings.csv")
    reviews = _rows(files, "reviews.csv")
    diary_rows = _rows(files, "diary.csv")
    watchlist_rows = _rows(files, "watchlist.csv")
    favorite_rows = _rows(files, "favorites.csv", "likes/favorites.csv")
    liked_rows = _rows(files, "likes/films.csv") or _rows(files, "liked.csv")

    if not watched and not ratings and not diary_rows:
        raise ExportError(
            "That file doesn't look like a Letterboxd export. Download it from "
            "Letterboxd → Settings → Data → Export and upload the .zip."
        )

    library = ExportedLibrary()
    films: dict[str, WatchedFilm] = {}

    def add_film(row: dict[str, str]) -> WatchedFilm | None:
        title = _row_get(row, "Name", "Title")
        if not title:
            return None
        slug = _slug(_row_get(row, "LetterboxdURI", "LetterboxdUri", "URI"), title)
        film = films.get(slug)
        if film is None:
            film = WatchedFilm(slug=slug, title=title, year=_year(_row_get(row, "Year")))
            films[slug] = film
        else:
            if film.year is None:
                film.year = _year(_row_get(row, "Year"))
        return film

    for row in watched:
        add_film(row)

    # Ratings (and reviewed ratings) attach to watched films; a rated film that
    # somehow isn't in watched.csv still counts as watched.
    for row in [*ratings, *reviews]:
        film = add_film(row)
        if film is None:
            continue
        rating = _rating(_row_get(row, "Rating"))
        if rating is not None:
            film.rating = rating

    liked_slugs: set[str] = set()
    for row in liked_rows:
        film = add_film(row)
        if film is not None:
            film.liked = True
            liked_slugs.add(film.slug)

    entry_dates: set[tuple[str, str]] = set()
    for row in diary_rows:
        film_slug = _slug(
            _row_get(row, "LetterboxdURI", "LetterboxdUri", "URI"),
            _row_get(row, "Name", "Title"),
        )
        watched_date = _date(_row_get(row, "WatchedDate", "Watched Date")) or _date(
            _row_get(row, "Date")
        )
        if watched_date is None:
            continue
        title = _row_get(row, "Name", "Title") or (films.get(film_slug).title if films.get(film_slug) else "")
        if not title:
            continue
        key = (film_slug, watched_date.isoformat())
        if key in entry_dates:
            continue
        entry_dates.add(key)
        library.diary.append(
            DiaryEntry(
                slug=film_slug,
                title=title,
                year=_year(_row_get(row, "Year")),
                rating=_rating(_row_get(row, "Rating")),
                liked=film_slug in liked_slugs,
                rewatch=_truthy(_row_get(row, "Rewatch")),
                watched_date=watched_date,
            )
        )

    library.diary.sort(key=lambda entry: entry.watched_date or date.min, reverse=True)

    for row in watchlist_rows:
        title = _row_get(row, "Name", "Title")
        if not title:
            continue
        library.watchlist.append(
            WatchlistFilm(
                slug=_slug(_row_get(row, "LetterboxdURI", "LetterboxdUri", "URI"), title),
                title=title,
                year=_year(_row_get(row, "Year")),
            )
        )

    for row in favorite_rows:
        title = _row_get(row, "Name", "Title")
        if not title:
            continue
        library.favorites.append(
            WatchlistFilm(
                slug=_slug(_row_get(row, "LetterboxdURI", "LetterboxdUri", "URI"), title),
                title=title,
                year=_year(_row_get(row, "Year")),
            )
        )

    profile = next(iter(_rows(files, "profile.csv")), None)
    if profile:
        library.username = _row_get(profile, "Username") or None
        given = _row_get(profile, "GivenName", "Given Name")
        family = _row_get(profile, "FamilyName", "Family Name")
        library.display_name = " ".join(part for part in (given, family) if part) or None
        library.bio = _row_get(profile, "LetterboxdBio", "Letterboxd Bio") or None
        joined = _date(_row_get(profile, "DateJoined", "Date Joined"))
        if joined:
            library.member_since = joined.strftime("%m/%d/%Y")

    library.films = list(films.values())
    return library


def _read_zip(data: bytes) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if not name.lower().endswith((".csv", ".txt")):
                continue
            total += info.file_size
            if total > MAX_UNCOMPRESSED_BYTES:
                raise ExportError("The export is too large to process (over 200 MB).")
            try:
                files[name] = archive.read(info)
            except (RuntimeError, zipfile.BadZipFile):
                continue
    if not files:
        raise ExportError(
            "No CSV files found in that ZIP. Upload the .zip Letterboxd gives "
            "you from Settings → Data → Export."
        )
    return files


def _read_plain(data: bytes) -> dict[str, bytes]:
    """Accept a lone watched/diary/ratings CSV for convenience."""
    head = data[:2048].decode("utf-8-sig", errors="replace").lower()
    if "letterboxduri" not in head and "name" not in head:
        raise ExportError(
            "Upload the .zip from Letterboxd → Settings → Data → Export "
            "(a single CSV works too)."
        )
    if "watcheddate" in head or "rewatch" in head:
        return {"diary.csv": data}
    if "rating" in head and "watched" not in head:
        return {"ratings.csv": data}
    return {"watched.csv": data}
