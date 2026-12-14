"""Application configuration, loaded from environment / .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
FIXTURES_DIR = BASE_DIR / "tests" / "fixtures"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- External services -------------------------------------------------
    # Free key from https://www.themoviedb.org/settings/api
    tmdb_api_key: str | None = None

    # --- Letterboxd scraping ----------------------------------------------
    # Concurrent in-flight requests to letterboxd.com. Keep this modest and
    # respectful; results are cached on disk so repeat runs are cheap.
    letterboxd_concurrency: int = 2
    letterboxd_timeout: float = 30.0
    # Max list pages to walk per section (72 items/page for /films/).
    # Defaults are high so *every* logged film is captured.
    max_pages: int = 200
    diary_max_pages: int = 60

    # --- Letterboxd relay (Cloudflare Worker) ------------------------------
    # Cloudflare challenges datacenter IPs (AWS) with a JS/managed challenge,
    # so scraping directly fails there. When these are set, page requests go
    # through a relay that fetches from Cloudflare's own network, which passes
    # most of the time. Retries absorb the rest.
    scraper_relay_url: str | None = None
    scraper_relay_key: str | None = None
    # Fail fast when the relay is in a bad state: retries rarely turn a hard
    # challenge into a pass, and a 4-minute wait before the export hint is bad.
    scraper_relay_attempts: int = 6
    scraper_relay_concurrency: int = 1
    # Minimum spacing between relay requests. Cloudflare's worker egress gets
    # challenged for minutes if hammered, so pace requests and back off.
    scraper_relay_interval: float = 1.2

    # --- TMDB enrichment ---------------------------------------------------
    # How many watched films to resolve/enrich with TMDB metadata.
    # 0 = enrich every film (slower, but posters/stats cover the full library).
    enrich_cap: int = 0
    # How many of the most taste-defining films get full credits+keywords.
    detail_cap: int = 300
    tmdb_concurrency: int = 8

    # --- Caching -----------------------------------------------------------
    cache_db: str = str(BASE_DIR / "cache.sqlite3")
    cache_ttl_hours: int = 12
    tmdb_cache_ttl_hours: int = 24 * 30  # movie metadata rarely changes

    # --- HTTP --------------------------------------------------------------
    # Public origin of the frontend, used for share-link redirects and OG tags.
    public_app_url: str = "http://localhost:5173"

    # Directory of the built frontend to serve in production. If unset, the
    # backend looks for ./static (Docker) then ../frontend/dist (local build).
    static_dir: str | None = None

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def tmdb_enabled(self) -> bool:
        return bool(self.tmdb_api_key)

    @property
    def resolved_static_dir(self) -> Path | None:
        candidates: list[Path] = []
        if self.static_dir:
            candidates.append(Path(self.static_dir))
        candidates.append(BASE_DIR / "static")  # Docker image location
        candidates.append(BASE_DIR.parent / "frontend" / "dist")  # local build
        for candidate in candidates:
            if candidate.exists() and (candidate / "index.html").exists():
                return candidate
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
