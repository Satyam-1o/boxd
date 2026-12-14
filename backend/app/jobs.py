"""In-memory background job tracking for analysis runs."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field

from .analyze import analyze, analyze_export
from .cache import Cache
from .config import Settings
from .schemas import AnalyzeResult, EnrichedFilm, Recommendation, WatchlistFilm
from .services.export import ExportedLibrary
from .services.recommend import recommend
from .services.tmdb import TmdbClient

STAGE_LABELS = {
    "queued": "Queued",
    "import": "Reading your data export",
    "profile": "Fetching profile",
    "library": "Reading your film library",
    "diary": "Reading your diary",
    "watchlist": "Reading your watchlist",
    "rss": "Reading recent activity",
    "enrich": "Analyzing film metadata",
    "stats": "Crunching your stats",
    "recommend": "Finding films you'll love",
    "done": "Done",
}


@dataclass
class Job:
    id: str
    profile_input: str
    status: str = "queued"
    stage: str = "queued"
    progress: float = 0.0
    error: str | None = None
    result: AnalyzeResult | None = None
    warnings: list[str] = field(default_factory=list)
    # kept so recommendations can be re-rolled without re-scraping
    enriched: list[EnrichedFilm] | None = None
    watchlist: list[WatchlistFilm] | None = None
    # set for jobs started from an uploaded Letterboxd export
    library: ExportedLibrary | None = None


class JobManager:
    def __init__(self, cache: Cache, settings: Settings) -> None:
        self.cache = cache
        self.settings = settings
        self._jobs: dict[str, Job] = {}

    def create(self, profile_input: str) -> Job:
        job = Job(id=uuid.uuid4().hex, profile_input=profile_input)
        self._jobs[job.id] = job
        return job

    def create_export(self, library: ExportedLibrary) -> Job:
        label = library.username or "letterboxd export"
        job = Job(id=uuid.uuid4().hex, profile_input=label, library=library)
        self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    async def run(self, job_id: str) -> None:
        job = self._jobs.get(job_id)
        if job is None:
            return
        job.status = "running"

        def on_progress(stage: str, label: str, progress: float) -> None:
            job.stage = stage
            job.progress = max(job.progress, progress)

        def on_assets(enriched, watchlist) -> None:
            job.enriched = enriched
            job.watchlist = watchlist

        try:
            if job.library is not None:
                result = await analyze_export(
                    job.library,
                    self.cache,
                    self.settings,
                    on_progress,
                    on_assets,
                )
            else:
                result = await analyze(
                    job.profile_input, self.cache, self.settings, on_progress, on_assets
                )
            job.result = result
            job.status = "done"
            job.stage = "done"
            job.progress = 1.0
        except Exception as exc:  # surface a friendly message to the client
            job.status = "error"
            job.error = str(exc) or exc.__class__.__name__

    async def refresh_recommendations(
        self, job_id: str, seed: int | None = None
    ) -> list[Recommendation] | None:
        """Re-roll recommendations for a finished job (same taste, new picks)."""
        job = self._jobs.get(job_id)
        if job is None or job.enriched is None or not self.settings.tmdb_enabled:
            return None
        tmdb = TmdbClient(self.cache, self.settings)
        try:
            return await recommend(
                job.enriched, job.watchlist or [], tmdb, limit=10, seed=seed
            )
        finally:
            await tmdb.aclose()

    def prune(self, keep: int = 50) -> None:
        if len(self._jobs) <= keep:
            return
        for key in list(self._jobs.keys())[: len(self._jobs) - keep]:
            self._jobs.pop(key, None)


def spawn(job_manager: JobManager, job_id: str) -> asyncio.Task:
    return asyncio.create_task(job_manager.run(job_id))
