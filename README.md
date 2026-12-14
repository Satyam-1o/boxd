# Boxd — Letterboxd analyzer & recommender

Paste a Letterboxd profile or upload your Letterboxd data export, and get a
detailed breakdown of your film taste plus recommendations for films you
haven't watched.

- **Backend:** FastAPI (Python) — reads Letterboxd, enriches with TMDB, computes
  stats, and scores recommendations.
- **Frontend:** Vite + React + TypeScript + Tailwind + Recharts.

This is a local-first app: run both dev servers on your machine and open
<http://localhost:5173>. Username scraping works best from a residential
connection; the export upload is the guaranteed full-library path.

## How it works

Input is either a **public profile URL/username** (scraped) or an uploaded
**Letterboxd data export** (ZIP of CSVs).

1. **Read** the library:
   - scrape: `/USERNAME/films/page/N/`, `/USERNAME/diary/`,
     `/USERNAME/watchlist/`, `/USERNAME/rss/` (recent activity with TMDB ids)
   - export: `watched.csv`, `ratings.csv`, `diary.csv`, `watchlist.csv`,
     `likes/films.csv`, `profile.csv`
2. **Enrich** with TMDB (genres, directors, cast, keywords, runtime).
   Letterboxd sits behind Cloudflare. The scraper uses `cloudscraper` and
   politely paced, cached requests; if Letterboxd blocks the connection, the app
   says so and points you at the export upload.
3. **Stats** — totals, rating distribution, watch activity, decades, genres,
   directors/actors, languages/countries/themes, plus fun facts (deep cuts,
   contrarian ratings, comfort films).
4. **Recommendations** — a rating/like-weighted taste vector scored against a
   candidate pool from TMDB *similar*, *recommendations*, *discover*, and your
   watchlist. Already-watched films are excluded. Each pick gets a "why".

Pinned favourite films aren't part of Letterboxd's export, so for imports the
dashboard infers a top four from ratings and lets you pick your real four. Your
picks are saved in the browser and shown on the Wrapped card + share link.

All responses are cached on disk (`backend/cache.sqlite3`), so repeat runs are
instant and Letterboxd is only hit on a cache miss.

## Setup

### 1. Backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env          # then set TMDB_API_KEY
.venv/bin/uvicorn app.main:app --port 8010 --reload
```

Get a free TMDB key at <https://www.themoviedb.org/settings/api>. Without it
the app still works but shows core stats only (no genre/director breakdowns or
recommendations).

### 2. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api -> :8010)
```

### Optional: serve the built frontend from the backend

```bash
cd frontend && npm run build
cd ../backend && .venv/bin/uvicorn app.main:app --port 8010
```

Then open <http://localhost:8010>. The backend serves `frontend/dist` when it
exists; this keeps `/api` and `/w` on one origin.

## API

| Method | Path | Description |
|---|---|---|
| `GET`  | `/api/health` | liveness + whether TMDB is configured |
| `POST` | `/api/analyze` | `{"profile": "letterboxd.com/user"}` → `{ job_id }` |
| `POST` | `/api/analyze/export` | multipart ZIP/CSV upload → `{ job_id }` |
| `GET`  | `/api/analyze/{job_id}` | job status, stage, progress, and result |
| `GET`  | `/api/analyze/{job_id}/films` | search the analyzed library for the favorites picker |
| `POST` | `/api/recommendations/{job_id}/refresh` | a fresh set of recommendations |
| `GET`  | `/w` | share-link OG page (redirects into the app) |
| `GET`  | `/api/og/wrapped.png` | server-rendered Wrapped share image |

## Configuration (`backend/.env`)

| Variable | Default | Description |
|---|---|---|
| `TMDB_API_KEY` | — | v3 key or v4 read token |
| `LETTERBOXD_CONCURRENCY` | `2` | concurrent requests to letterboxd.com |
| `LETTERBOXD_TIMEOUT` | `30` | request timeout in seconds |
| `MAX_PAGES` | `200` | pages of `/films/` to walk (72 films/page) |
| `DIARY_MAX_PAGES` | `60` | pages of `/diary/` to walk (50 entries/page) |
| `ENRICH_CAP` | `0` | films to enrich with TMDB (`0` = every film) |
| `DETAIL_CAP` | `300` | films to fetch full credits+keywords for |
| `TMDB_CONCURRENCY` | `8` | concurrent TMDB requests |
| `CACHE_TTL_HOURS` | `12` | how long scraped pages stay cached |
| `PUBLIC_APP_URL` | `http://localhost:5173` | frontend origin for share redirects / OG tags |
| `CACHE_DB` | `backend/cache.sqlite3` | SQLite cache location |

## UI

The dashboard is an editorial, monospace layout: a centered header, then a main
column — bio → favorite films → recently watched → on this day → full-width watch
calendar → your top 4 (genres + director/actor tiles) → five-star gallery →
comfort films → charts → breakdowns — and a sidebar with a stats ledger,
**records** (longest streak, busiest day/month/year, most rewatched) and fun
facts. Click any day in the calendar to see the films watched that day.
Recommendations can be refreshed for a new set. Sections fade in, posters
shimmer while loading, and the analysis screen previews the layout with
skeletons.

A **share wrapped** button opens a generated summary card you can download as a
PNG, copy a **shareable link** (the card data is encoded in the URL, so it needs
no backend), or copy a caption from. Share links point at `GET /w?w=…`, which
serves crawler-friendly Open Graph tags plus a server-rendered preview image
(`GET /api/og/wrapped.png?w=…`, drawn with Pillow), then redirects into the app.

## Tests

```bash
cd backend
.venv/bin/python -m pytest -q
```

Parser tests run against saved HTML fixtures (no network); the recommendation
engine is tested with a fake TMDB client.

## Notes & limitations

- Letterboxd has no public API and its ToS discourages scraping. This app uses
  polite, cached, user-initiated requests only and redistributes no data.
- Datacenter IPs (cloud hosts, VPNs) are often challenged by Letterboxd's
  Cloudflare protection. Run locally from a residential connection, or use the
  export upload if scraping is blocked.
- By default every logged film is fetched and enriched with TMDB, so the first
  run of a large library can take a minute or two. Everything is cached, so
  later runs are near-instant.
- Private profiles can't be analyzed.
