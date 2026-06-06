# Accio FastAPI Backend

This is the new API layer for the future React dashboard.

## Run locally

```bash
python main.py --api
```

Or directly:

```bash
uvicorn backend.api:app --reload --port 8000
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Current MVP endpoints

```text
GET /api/health
GET /api/overview
GET /api/newsletters
GET /api/newsletters/{newsletter_id}
GET /api/signals
GET /api/predictions
```

This first version reads your existing `output/meta_*.json`, `output/draft_*.md`, and `data/ranked_signals_*.json` files. Later we can switch the same endpoints to Supabase/Postgres without changing the React UI.
