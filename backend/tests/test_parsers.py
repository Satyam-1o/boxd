"""Parser tests against saved Letterboxd HTML fixtures (no network)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.letterboxd import (  # noqa: E402
    LetterboxdError,
    parse_diary_page,
    parse_films_page,
    parse_profile,
    username_from_input,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class TestUsernameFromInput:
    def test_bare_username(self):
        assert username_from_input("dave") == "dave"

    def test_full_url(self):
        assert username_from_input("https://letterboxd.com/dave/") == "dave"

    def test_url_with_subpath(self):
        assert username_from_input("letterboxd.com/dave/films/") == "dave"

    def test_empty_raises(self):
        with pytest.raises(LetterboxdError):
            username_from_input("")

    def test_garbage_raises(self):
        with pytest.raises(LetterboxdError):
            username_from_input("https://example.com/foo bar")


def test_parse_films_page():
    films = parse_films_page(_fixture("films.html"))
    assert len(films) >= 60
    with_rating = [f for f in films if f.rating is not None]
    with_like = [f for f in films if f.liked]
    assert with_rating, "expected some rated films"
    assert with_like, "expected some liked films"
    assert all(f.slug for f in films)

    sample = films[0]
    assert sample.title
    assert sample.letterboxd_id is not None
    assert 0.5 <= max(f.rating or 0 for f in with_rating) <= 5.0


def test_parse_profile():
    profile = parse_profile(_fixture("profile.html"))
    assert profile.films == 2627
    assert profile.this_year == 155
    assert profile.avatar_url
    assert profile.display_name == "Dave Vis"
    assert len(profile.favorite_films) == 4
    assert profile.favorite_films[0].slug == "high-and-low"
    assert profile.favorite_films[0].year == 1963
    assert profile.member_since == "12/11/2011"
    assert profile.bio and "Member since" in profile.bio


def test_parse_diary_page():
    entries = parse_diary_page(_fixture("diary.html"))
    assert len(entries) == 50
    with_date = [e for e in entries if e.watched_date]
    assert with_date, "expected dated diary entries"
    assert any(e.rating for e in entries)
    assert any(e.slug for e in entries), "expected film slugs on diary rows"
    assert any(e.title for e in entries)
    assert any(e.rewatch for e in entries), "expected some rewatch flags"
