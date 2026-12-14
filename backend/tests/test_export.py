"""Tests for Letterboxd data-export parsing (no network)."""

from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.export import ExportError, parse_export  # noqa: E402

WATCHED = """Date,Name,Year,LetterboxdURI
2024-01-02,Inception,2010,https://letterboxd.com/film/inception/
2024-01-03,Parasite,2019,https://letterboxd.com/film/parasite-2019/
2024-01-04,Arrival,2016,https://letterboxd.com/film/arrival/
"""

RATINGS = """Date,Name,Year,LetterboxdURI,Rating
2024-01-02,Inception,2010,https://letterboxd.com/film/inception/,5.0
2024-01-03,Parasite,2019,https://letterboxd.com/film/parasite-2019/,4.5
"""

DIARY = """Date,Name,Year,LetterboxdURI,Rating,Rewatch,Tags,WatchedDate
2024-01-02,Inception,2010,https://letterboxd.com/film/inception/,5.0,No,,"2024-01-02"
2024-02-10,Arrival,2016,https://letterboxd.com/film/arrival/,,Yes,,
"""

LIKES = """Date,Name,Year,LetterboxdURI
2024-01-02,Inception,2010,https://letterboxd.com/film/inception/
"""

WATCHLIST = """Date,Name,Year,LetterboxdURI
2024-03-01,The Zone of Interest,2023,https://letterboxd.com/film/the-zone-of-interest/
"""

PROFILE = """Date Joined,Username,Given Name,Family Name,Email Address,Location,Website,Twitter,Letterboxd Bio,Pronoun,Pronouns
2011-12-11,dave,David,Chen,,,https://example.com,,Loves cinema,,
"""


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, body in files.items():
            archive.writestr(name, body)
    return buffer.getvalue()


def test_parses_full_export():
    data = _zip(
        {
            "watched.csv": WATCHED,
            "ratings.csv": RATINGS,
            "diary.csv": DIARY,
            "likes/films.csv": LIKES,
            "watchlist.csv": WATCHLIST,
            "profile.csv": PROFILE,
        }
    )
    library = parse_export(data)

    assert {f.title for f in library.films} == {"Inception", "Parasite", "Arrival"}
    by_slug = {f.slug: f for f in library.films}
    assert by_slug["inception"].rating == 5.0
    assert by_slug["inception"].liked is True
    assert by_slug["parasite-2019"].rating == 4.5
    assert by_slug["parasite-2019"].liked is False
    assert by_slug["arrival"].rating is None
    assert by_slug["arrival"].year == 2016

    assert len(library.diary) == 2
    # sorted newest first, WatchedDate used when present
    assert library.diary[0].title == "Arrival"
    assert library.diary[0].watched_date.isoformat() == "2024-02-10"
    assert library.diary[0].rewatch is True
    assert library.diary[1].rating == 5.0

    assert [w.title for w in library.watchlist] == ["The Zone of Interest"]
    assert library.username == "dave"
    assert library.display_name == "David Chen"
    assert library.member_since == "12/11/2011"
    assert library.bio == "Loves cinema"


def test_rated_film_missing_from_watched_is_kept():
    data = _zip({"ratings.csv": RATINGS})
    library = parse_export(data)
    assert len(library.films) == 2
    assert {f.rating for f in library.films} == {5.0, 4.5}


def test_single_csv_upload():
    library = parse_export(WATCHED.encode("utf-8"))
    assert len(library.films) == 3


def test_rejects_unknown_file():
    with pytest.raises(ExportError):
        parse_export(b"hello world, not a csv export")


def test_rejects_empty_zip():
    with pytest.raises(ExportError):
        parse_export(_zip({"notes.txt": "nothing here"}))
