# Development

How fitlib is put together, and how to work on it. Tests are described in
[tests/README.md](../tests/README.md) and the helper scripts in
[scripts/README.md](../scripts/README.md).

## Working on the browser app

Run the server and Vite's dev server side by side:

```bash
uv run fitlib serve              # the API on http://localhost:8000/
npm --prefix web run dev         # the app on http://localhost:5173/, with /api sent to the server
```

`npm --prefix web run build` builds the app into `src/fitlib/web_dist/`, where `fitlib serve`
finds it. The [desktop app](desktop-app.md) rebuilds it on its own when its sources change.

## Changing the API

After changing the API, regenerate the browser app's types:

```bash
npm --prefix web run api:types   # writes web/src/api/schema.d.ts
```

CI fails if `schema.d.ts` is out of date. Routes offered only with some settings (such as
`POST /api/app/quit`) are included, so the app has their types.

## Code layout

| Module | Role |
|---|---|
| `fitlib/models.py` | Domain objects shared by every layer |
| `fitlib/ingest/` | Find files (incl. zips), decode with `fitdecode`, normalize to 1 Hz, summarize |
| `fitlib/metrics/` | Ride figures from a 1 Hz stream (basic, power, HR, curves, zones), route fingerprints (`route.py`), simplified tracks for maps (`track.py`) and FTP-based formulas (`load.py`) |
| `fitlib/analysis/` | FTP-based figures for a ride (athlete history or estimated FTP); similar rides (`similar.py`); lining rides up to compare (`compare.py`); trends over many rides (`trends.py`); records: best power, longest ride, fastest on a route (`records.py`); goals' progress, past periods and streaks (`goals.py`) |
| `fitlib/metadata.py` | Tag rules, ride kinds for default bikes, and which dated default applies |
| `fitlib/store/` | `CatalogStore` (the sum of its roles `RideCatalog`, `BikeCatalog`, `AthleteCatalog`, `SettingsStore` and `WatchState`; functions take the role they need) / `BlobStore` interfaces; `local/` (SQLite + files) and `memory/` backends, each catalog a package with a `base.py` and one file per role; `factory.py` picks one; `settings.py` declares each library setting once (goals among them), with its type and whether it stays on this computer |
| `fitlib/services/` | The tasks the browser app and the command line share: `rides.py` (finding, listing, samples, maps, similar rides, route progress, editing, deleting), `compare.py`, `records.py` (a ride's records, new bests among rides just imported), `bikes.py` (bikes, the default timeline and backfill), `athlete.py`, `goals.py` (setting, replacing and removing goals), `export.py` (rides as CSV rows, with the formula guard), `importing.py` (hash, dedupe, analyse in worker processes, store), `recompute.py` (rebuild rides from their raw files when calculations change), `deleting.py` (rides with their streams and original files), `watching.py` (watched folders: which files, settling, scans, and the background watcher the server runs); `context.py` loads the athlete's values and the bikes once for showing many rides; `errors.py` the requests a person can fix |
| `fitlib/sync/` | Optional encrypted backup: `crypto.py` (sealed objects, object names, the passphrase keyfile), `keys.py` (Keychain), `engine.py` (setup, push, status, restore) |
| `fitlib/api/` | FastAPI app: `app.py` builds it, `routers/` one per area (endpoints only), `schemas/` the request/response models and the code building them, one module per router, `errors.py` error responses, `security.py` refusing other sites and adding security headers, `static.py` the browser app's files |
| `fitlib/desktop/` | The desktop launcher: `webbuild.py` (rebuild the browser app when its sources' fingerprint changes), `server.py` (find, start and stop the background server), `launch.py` (what a click does), `notify.py` (notifications and dialogs), `bundle.py` (write and remove `Fitlib.app`), `paths.py`, and the app's `icon.png` |
| `fitlib/cli/` | The `fitlib` command: `rides`, `bikes`, `athlete`, `timezone`, `trends`, `watch`, `sync`, `serve` and `app` (the desktop launcher) commands, shared `common` helpers and `output` printing |
| `web/` | The browser app (React, Vite, TanStack Query, ECharts, Leaflet for maps): one folder per feature in `src/` holding its page and components (`library/`, `ride/`, `compare/`, `trends/`, `goals/`, `map/`, `bikes/`, `settings/`, `imports/`), the shell in `app/`, shared parts in `shared/` (e.g. `format.ts`, units and figures as `display.py`) and `charts/`, and `src/api/` (`client.ts` for requests and errors, one module of types and hooks per resource; `schema.d.ts` is generated). ESLint keeps `api/`, `shared/` and `charts/` from importing a feature |
| `tests/e2e/` | Playwright tests for the browser app; conventions in `.claude/skills/playwright-tests/` |

## Rules the code follows

- Only `store/factory.py` chooses a storage backend; everything else depends on the
  interfaces. The API opens the stores per request.
- API routers and CLI commands read their input, call a service and show the result. The work
  itself is in `services/`, so the browser app and the command line behave the same.
- `import-linter` (`uv run lint-imports`, configured in `pyproject.toml`) enforces this and the
  layering:
  - `models ← metrics ← ingest ← analysis | sync ← services ← api ← desktop ← cli`
  - inside services:
    `errors ← importing | recompute | deleting | context ← rides | bikes | athlete | watching | goals ← compare | records | export`
  - sync gets the catalog snapshot through the factory, never SQLite itself
  - the API and CLI import only names such as types and constants from `metrics` and `ingest`
  - API routers hold only endpoints; request and response models live in `api/schemas/`
- `mypy` checks types in `src`, `tests` and `scripts`.
- In the browser app, ESLint keeps `api/`, `shared/` and `charts/` from importing a feature
  folder.
- Python docstrings are Google style.

## Continuous integration

GitHub Actions (`.github/workflows/ci.yml`, `e2e.yml`) runs on pull requests:

| Check | What |
|---|---|
| Python (ruff + pytest) | ruff, import rules, mypy and pytest |
| Web (lint, unit tests, build) | ESLint, TypeScript, Prettier, Vitest, the API types check and the build |
| Playwright (Chromium) | The e2e code's lint, typecheck and formatting, then the browser tests; when they fail, the report, traces and screenshots are kept for 7 days |

## Dependency updates

Dependabot (`.github/dependabot.yml`) proposes updates every Monday for the Python packages
(`uv.lock`), the browser app (`web/`), the e2e tests (`tests/e2e/`) and the GitHub Actions:

- Minor and patch updates come as one pull request per area; each major update has its own.
- A release waits 7 days (patches 3) before it's proposed, so bad releases are usually pulled
  first.
- The checks above run on these pull requests too. A bump that changes the generated API
  types or the fixture files fails them on purpose: regenerate and commit on the same branch.
- Not covered: the Node version (`.nvmrc`) and the Python version (`.python-version`).
