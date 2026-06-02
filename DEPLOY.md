# Deployment

## Local / VPS with Docker Compose

Prerequisites: Docker + Docker Compose on the host.

```bash
# 1. Build and start Postgres, the API, and the scraper scheduler
docker compose up -d --build

# 2. Seed the database immediately (the scheduler otherwise waits for its cron time)
docker compose run --rm scheduler python -m scraper.sync

# 3. Verify
curl http://localhost:8000/health
curl http://localhost:8000/heroes | head
curl -X POST http://localhost:8000/picks/recommend \
  -H 'Content-Type: application/json' \
  -d '{"enemy_heroes":["10001"],"role":5,"tier":1}'
```

The API listens on port 8000. Put a reverse proxy (Caddy/nginx) in front for TLS.

## Configuration

All config is via environment variables (see `backend/.env.example`):
- `DATABASE_URL` — Postgres connection string.
- `WEIGHT_COUNTER` / `WEIGHT_WINRATE` — recommendation weights (sum to 1.0).
- `APNS_*` — optional; leave blank to disable push. The API still returns
  recommendations in the HTTP response without APNs configured.
  Note: `APNS_USE_SANDBOX` defaults to `true` (Apple's sandbox gateway). Set it to
  `false` in production, otherwise real (App Store / TestFlight) device tokens will
  be rejected by the sandbox.

The API creates its database schema automatically on startup (idempotent), so
`/heroes` and `/picks/recommend` return empty results on a fresh deploy until the
first sync populates data — they will not error.

## Data freshness

The `scheduler` service runs the scraper: stats daily (05:00 Asia/Shanghai),
full sync incl. counters weekly (Mon 06:00). Run `docker compose run --rm
scheduler python -m scraper.sync` any time to refresh immediately.
