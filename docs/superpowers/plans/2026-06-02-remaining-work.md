# Remaining Work — LOLM Pick Advisor

Status as of 2026-06-02. The three sub-systems are **built, tested, and pushed**
as stacked PRs. What's left is mostly user-only (Apple account, a cloud host) plus
optional enhancements.

| Sub-system | Branch / PR | Code status |
|------------|-------------|-------------|
| Data layer | `feat/data-layer` / #1 | Done — 31 tests, live-synced to Postgres |
| Backend API | `feat/backend` / #2 | Done — 23 tests, live-validated |
| iOS app | `feat/app` / #3 | Done — 13 tests, 0 analyze errors; TestFlight CI ready |

---

## 0. Merge the stacked PRs (either owner)

The PRs are stacked: #1 (base `main`) ← #2 (base `feat/data-layer`) ← #3 (base `feat/backend`).
Merge in order #1 → #2 → #3 (retarget each to `main` as the one below merges), or squash-merge the
whole stack into `main`. No code blockers.

---

## 1. iOS app → TestFlight (BLOCKED ON USER — Apple account)

The app source and the cloud build/upload pipeline are complete
(`.github/workflows/ios-testflight.yml`, `app/ios/fastlane/*`). A downloadable
iOS build legally requires an **Apple Developer account**, which the assistant
cannot create. Full instructions live in `TESTFLIGHT.md`. Checklist:

- [ ] **User:** Enroll in Apple Developer Program ($99/yr).
- [ ] **User:** Register the bundle id (e.g. `com.yourname.lolmpick`) and create the
      app record in App Store Connect. Set the same id in
      `app/ios/Runner.xcodeproj` (`PRODUCT_BUNDLE_IDENTIFIER`) and the `BUNDLE_ID` secret.
- [ ] **User:** Create an App Store Connect API key (.p8); note Key ID + Issuer ID.
- [ ] **User:** Create a private git repo for `fastlane match`; run `fastlane match appstore` once to generate certs.
- [ ] **User:** Add all GitHub secrets listed in `TESTFLIGHT.md`
      (`BUNDLE_ID`, `APPLE_TEAM_ID`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_BASE64`,
      `MATCH_GIT_URL`, `MATCH_PASSWORD`, `MATCH_GIT_BASIC_AUTHORIZATION`, `API_BASE_URL`).
- [ ] **User + assistant:** Push a tag `v0.1.0` → run the workflow → debug the first
      CI run together (Apple signing is account-specific; first run is a setup pass).
- [ ] **User:** Add testers in TestFlight; they install via the TestFlight app.

Alternative if the user prefers a local build: `DISTRIBUTE_IOS.md` (needs local Xcode).

---

## 2. Backend → live on a cloud server (NEEDS A HOST from user)

The backend is deployable as-is (`docker-compose.yml`, `DEPLOY.md`). To make it
*actually running* rather than *deployable*:

- [ ] **User:** Provide a cloud VPS (host + SSH) with Docker installed.
- [ ] **Assistant (or user):** `git clone`, `docker compose up -d --build`,
      then `docker compose run --rm scheduler python -m scraper.sync` to seed.
- [ ] **User/assistant:** Put a reverse proxy (Caddy/nginx) in front for TLS, so the
      app's `API_BASE_URL` can be `https://...`.
- [ ] **Assistant:** Point the iOS app's `API_BASE_URL` secret at the deployed URL.

---

## 3. Optional enhancements (deferred — not blocking either goal)

- [ ] **APNs end-to-end push** — needs the iOS app live + an Apple push key (.p8) in the
      backend `APNS_*` env. The module + wiring already exist (no-op until configured).
      Also consider firing the push via `BackgroundTasks` so `/picks/recommend` returns
      immediately (flagged in BE Task 7 review).
- [ ] **Recommendation weighting — more dimensions** (Phase B in the spec): add team-synergy,
      ban-phase suggestions, and an "AI explanation" of *why* a pick is recommended.
      Current logic = counter-score (0.7) + winrate-score (0.3), configurable.
- [ ] **Redis caching** — only if `/picks/recommend` load demands it (currently sub-ms).
- [ ] **Auth / rate-limiting** on the public API before wide exposure.
- [ ] **`speech_to_text` deprecation** — migrate `localeId:` to `SpeechListenOptions`
      (info-level lint in `app/lib/ui/voice_screen.dart`).
- [ ] **Android build** — `flutter build apk` (needs Android SDK) if the user wants a
      no-Apple-account downloadable build; the Flutter code is platform-agnostic.
- [ ] **Slug-map maintenance** — re-verify `scraper/scraper/slug_map.json` when LOLM adds
      new champions (the weekly sync skips empty slugs; add new ones as they appear).

---

## Hard external blockers (cannot be done autonomously)

| Blocker | Why | Owner |
|---------|-----|-------|
| Apple Developer account | Legal identity + payment + Apple contract | User |
| Cloud server for live backend | Needs the user's host/credentials | User |
| Xcode (only if building locally instead of CI) | 15 GB Mac App Store install | User (CI avoids this) |
