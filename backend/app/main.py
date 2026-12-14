"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager
from html import escape as html_escape
from urllib.parse import quote

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from .cache import get_cache
from .config import get_settings
from .jobs import STAGE_LABELS, JobManager, spawn
from .og import decode_wrapped, render_wrapped_og
from .schemas import AnalyzeRequest, FilmCard, JobStatus, RecommendationRefresh
from .services.export import ExportError, parse_export

settings = get_settings()
cache = get_cache(settings.cache_db, default_ttl=settings.cache_ttl_hours * 3600)
jobs = JobManager(cache, settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    cache.purge_expired()
    yield
    cache.close()


app = FastAPI(title="Boxd API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# The film gallery payload can be large; gzip keeps it snappy.
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "tmdb_configured": settings.tmdb_enabled,
    }


def _job_response(job) -> JobStatus:
    return JobStatus(
        job_id=job.id,
        status=job.status,
        stage=job.stage,
        stage_label=STAGE_LABELS.get(job.stage),
        progress=round(job.progress, 3),
        error=job.error,
        result=job.result,
        warnings=job.warnings,
    )


@app.post("/api/analyze", response_model=JobStatus)
async def start_analyze(payload: AnalyzeRequest) -> JobStatus:
    if not payload.profile.strip():
        raise HTTPException(status_code=400, detail="Please provide a Letterboxd profile.")
    jobs.prune()
    job = jobs.create(payload.profile.strip())
    spawn(jobs, job.id)
    return _job_response(job)


MAX_EXPORT_BYTES = 40 * 1024 * 1024


@app.post("/api/analyze/export", response_model=JobStatus)
async def start_analyze_export(file: UploadFile = File(...)) -> JobStatus:
    """Analyze an uploaded Letterboxd data export (ZIP of CSVs)."""
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > MAX_EXPORT_BYTES:
        raise HTTPException(
            status_code=413,
            detail="That export is too large (40 MB max). Upload the .zip Letterboxd gives you.",
        )
    try:
        library = parse_export(data)
    except ExportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    jobs.prune()
    job = jobs.create_export(library)
    spawn(jobs, job.id)
    return _job_response(job)


@app.get("/api/analyze/{job_id}", response_model=JobStatus)
async def get_analyze(job_id: str) -> JobStatus:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown job id.")
    return _job_response(job)


@app.get("/api/analyze/{job_id}/films", response_model=list[FilmCard])
async def search_job_films(
    job_id: str, q: str = "", limit: int = 60
) -> list[FilmCard]:
    """Search the analyzed library — used to pick your own top four."""
    job = jobs.get(job_id)
    if job is None or not job.enriched:
        raise HTTPException(status_code=404, detail="Unknown job or no films available.")
    query = q.strip().lower()
    tokens = [t for t in query.split() if t]
    hits = job.enriched
    if tokens:
        hits = [
            f
            for f in hits
            if all(
                token in f.title.lower() or (f.year is not None and token == str(f.year))
                for token in tokens
            )
        ]
    hits = sorted(
        hits,
        key=lambda f: (f.liked, f.rating or 0.0, 1 if f.tmdb else 0),
        reverse=True,
    )
    limit = max(1, min(limit, 200))
    return [
        FilmCard(
            slug=f.slug,
            title=f.title,
            year=f.year,
            rating=f.rating,
            liked=f.liked,
            poster_url=f.tmdb.poster_url if f.tmdb else None,
        )
        for f in hits[:limit]
    ]


@app.post("/api/analyze/{job_id}/recommendations", response_model=RecommendationRefresh)
async def refresh_recommendations(
    job_id: str, seed: int | None = None
) -> RecommendationRefresh:
    job = jobs.get(job_id)
    if job is None or job.status != "done":
        raise HTTPException(status_code=404, detail="Unknown or unfinished job.")
    recs = await jobs.refresh_recommendations(job_id, seed)
    if recs is None:
        raise HTTPException(
            status_code=409, detail="Recommendations aren't available for this analysis."
        )
    return RecommendationRefresh(recommendations=recs)


@app.get("/api/og/wrapped.png")
async def og_wrapped(w: str = "") -> Response:
    png = await render_wrapped_og(w)
    return Response(
        content=png,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/w", response_class=HTMLResponse)
async def share_page(request: Request, w: str = "") -> HTMLResponse:
    """Crawler-friendly share page: OG tags + a redirect into the app."""
    base = (settings.public_app_url or str(request.base_url)).rstrip("/")
    code = quote(w)
    og_url = f"{base}/api/og/wrapped.png?w={code}"
    app_url = f"{base}/?w={code}"
    view = decode_wrapped(w)
    name = (view or {}).get("n")
    title = html_escape(f"{name}'s boxd wrapped" if name else "boxd wrapped")
    desc = "letterboxd stats and film recommendations, wrapped into one card."
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>{title}</title>
<meta property="og:type" content="website" />
<meta property="og:title" content="{title}" />
<meta property="og:description" content="{desc}" />
<meta property="og:image" content="{og_url}" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="630" />
<meta name="twitter:card" content="summary_large_image" />
<meta name="twitter:image" content="{og_url}" />
<meta http-equiv="refresh" content="0; url={app_url}" />
</head>
<body>
<p>Opening your wrapped… <a href="{app_url}">continue</a></p>
</body>
</html>"""
    return HTMLResponse(html)


# --- static frontend (production build) --------------------------------
# Mounted last so it never shadows the API or /w. Keeps everything on one
# origin, which is what makes share-link OG previews work.
_static = settings.resolved_static_dir
if _static is not None:
    _assets = _static / "assets"
    if _assets.exists():
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/favicon.svg", include_in_schema=False)
    async def _favicon() -> FileResponse:
        return FileResponse(_static / "favicon.svg")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def _spa(full_path: str) -> FileResponse:
        candidate = _static / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_static / "index.html")
