"""Pydantic models shared across services and the HTTP API."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------
# Letterboxd raw-ish data
# --------------------------------------------------------------------------
class WatchedFilm(BaseModel):
    letterboxd_id: int | None = None
    slug: str
    title: str
    year: int | None = None
    rating: float | None = None  # 0.5 .. 5.0
    liked: bool = False


class WatchlistFilm(BaseModel):
    letterboxd_id: int | None = None
    slug: str
    title: str
    year: int | None = None


class DiaryEntry(BaseModel):
    letterboxd_id: int | None = None
    slug: str | None = None
    title: str | None = None
    year: int | None = None
    rating: float | None = None
    liked: bool = False
    rewatch: bool = False
    watched_date: date | None = None


class ProfileHeader(BaseModel):
    username: str
    display_name: str | None = None
    avatar_url: str | None = None
    films: int | None = None
    this_year: int | None = None
    lists: int | None = None
    followers: int | None = None
    following: int | None = None
    bio: str | None = None
    member_since: str | None = None
    favorite_films: list[WatchlistFilm] = Field(default_factory=list)


# --------------------------------------------------------------------------
# TMDB enrichment
# --------------------------------------------------------------------------
class TmdbMovie(BaseModel):
    tmdb_id: int
    title: str | None = None
    year: int | None = None
    release_date: str | None = None
    overview: str | None = None
    genre_ids: list[int] = Field(default_factory=list)
    genre_names: list[str] = Field(default_factory=list)
    vote_average: float | None = None
    vote_count: int | None = None
    popularity: float | None = None
    poster_path: str | None = None
    backdrop_path: str | None = None
    runtime: int | None = None
    original_language: str | None = None
    countries: list[str] = Field(default_factory=list)
    directors: list[str] = Field(default_factory=list)
    cast: list[str] = Field(default_factory=list)
    director_images: dict[str, str] = Field(default_factory=dict)
    cast_images: dict[str, str] = Field(default_factory=dict)
    keywords: list[str] = Field(default_factory=list)

    @property
    def poster_url(self) -> str | None:
        return TMDB_IMAGE_BASE + self.poster_path if self.poster_path else None


TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"
TMDB_PROFILE_BASE = "https://image.tmdb.org/t/p/w185"


class EnrichedFilm(WatchedFilm):
    tmdb: TmdbMovie | None = None


class FilmCard(BaseModel):
    """Lightweight film row for the poster gallery in the UI."""

    slug: str
    title: str
    year: int | None = None
    rating: float | None = None
    liked: bool = False
    poster_url: str | None = None


class DiaryLog(BaseModel):
    """A single dated watch entry, for the click-a-day heatmap detail."""

    date: str  # ISO yyyy-mm-dd
    slug: str | None = None
    title: str
    year: int | None = None
    rating: float | None = None
    liked: bool = False
    rewatch: bool = False
    poster_url: str | None = None


# --------------------------------------------------------------------------
# Stats
# --------------------------------------------------------------------------
class CountItem(BaseModel):
    label: str
    count: int
    avg_rating: float | None = None
    tmdb_id: int | None = None
    poster_url: str | None = None


class RatingBucket(BaseModel):
    rating: float
    count: int


class FunStat(BaseModel):
    label: str
    value: str
    detail: str | None = None
    poster_url: str | None = None


class DayCount(BaseModel):
    date: str  # ISO yyyy-mm-dd
    count: int


class StatsResult(BaseModel):
    # totals
    films_watched: int
    films_analyzed: int
    rated_count: int
    liked_count: int
    watchlist_count: int
    avg_rating: float | None = None
    most_common_rating: float | None = None
    total_hours: float | None = None
    enrichment_used: bool = False

    # distributions
    rating_distribution: list[RatingBucket] = Field(default_factory=list)
    watches_by_year: list[CountItem] = Field(default_factory=list)
    watches_by_month: list[CountItem] = Field(default_factory=list)  # "2024-07"
    by_decade: list[CountItem] = Field(default_factory=list)
    top_genres: list[CountItem] = Field(default_factory=list)
    top_genres_by_rating: list[CountItem] = Field(default_factory=list)
    top_directors: list[CountItem] = Field(default_factory=list)
    top_actors: list[CountItem] = Field(default_factory=list)
    top_languages: list[CountItem] = Field(default_factory=list)
    top_countries: list[CountItem] = Field(default_factory=list)
    top_keywords: list[CountItem] = Field(default_factory=list)

    # diary derived
    rewatch_count: int = 0
    longest_streak: int = 0
    busiest_day: CountItem | None = None
    watching_since: date | None = None
    watch_days: list[DayCount] = Field(default_factory=list)
    fun_stats: list[FunStat] = Field(default_factory=list)


# --------------------------------------------------------------------------
# Recommendations
# --------------------------------------------------------------------------
class Recommendation(BaseModel):
    tmdb_id: int
    title: str
    year: int | None = None
    poster_url: str | None = None
    overview: str | None = None
    tmdb_rating: float | None = None
    match_score: float
    reason: str
    source: Literal["similar", "discover", "watchlist", "blindspot"]


class RecommendationRefresh(BaseModel):
    recommendations: list[Recommendation] = Field(default_factory=list)


# --------------------------------------------------------------------------
# API payload
# --------------------------------------------------------------------------
class ProfileSummary(BaseModel):
    username: str
    display_name: str | None = None
    avatar_url: str | None = None
    profile_url: str
    bio: str | None = None
    member_since: str | None = None
    films: int | None = None
    this_year: int | None = None
    followers: int | None = None
    following: int | None = None


class AnalyzeResult(BaseModel):
    profile: ProfileSummary
    stats: StatsResult
    favorite_films: list[FilmCard] = Field(default_factory=list)
    diary: list[DiaryLog] = Field(default_factory=list)
    five_star: list[FilmCard] = Field(default_factory=list)
    comfort: list[FilmCard] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    blind_spots: list[Recommendation] = Field(default_factory=list)
    recommendations_available: bool = False
    recommendations_note: str | None = None
    favorites_source: Literal["profile", "inferred"] = "inferred"
    warnings: list[str] = Field(default_factory=list)


class Stage(BaseModel):
    key: str
    label: str


class JobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "running", "done", "error"]
    stage: str | None = None
    stage_label: str | None = None
    progress: float = 0.0
    error: str | None = None
    result: AnalyzeResult | None = None
    warnings: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    profile: str = Field(..., description="Letterboxd profile URL or username")
