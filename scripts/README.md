# Scripts

Helpers for working on fitlib. None of them touch your own library.

| Script | What it's for |
|---|---|
| [`dump_openapi.py`](#dump_openapipy) | The API's description, for the browser app's generated types |
| [`e2e-server`](#e2e-server) | The server the browser tests run against |
| [`perf_import.py`](#perf_importpy) | A performance check on thousands of synthetic rides |

## `dump_openapi.py`

Prints the API's OpenAPI description as JSON, with keys in a stable order. It builds the app
without opening any library, so it needs no config. Routes offered only with some settings
(`POST /api/app/quit`) are included.

You don't usually run it yourself: `npm run api:types` in `web/` runs it and turns the result
into `web/src/api/schema.d.ts`. CI checks that file is up to date (see
[Changing the API](../docs/development.md#changing-the-api)).

```bash
uv run python scripts/dump_openapi.py > web/openapi.json
```

## `e2e-server`

Serves fitlib for the browser tests (`tests/e2e/`). Playwright starts it on its own; run it by
hand only to look at what the tests see.

```bash
scripts/e2e-server              # port 3200; PORT=… to choose another
```

1. Builds `web/` if it hasn't been built or its sources changed since.
2. Creates a fresh library in a temp folder and imports the fixture rides
   (`tests/fixtures/fit/`) into it.
3. Serves it in [e2e mode](../tests/README.md#e2e-mode), with the `/e2e` shortcuts, imperial
   units, `--no-recompute` (the fixtures are current) and `--allow-quit` (the Quit button is
   shown; the tests never press its final Quit, which would stop the server they share).

The temp library is deleted when the server stops. To stop one Playwright left running:

```bash
lsof -ti tcp:3200 | xargs kill
```

## `perf_import.py`

Not part of CI. Generates synthetic rides over six years, imports them into a temporary library
and times:

- the import itself
- some searches, similar rides and every trend over the six years (each under 0.2 s for 2,000
  rides)
- whole API requests for a library page of 50 rides and a ride page (about 20 ms and 15 ms)
- an encrypted sync to a local folder: setup, first push, an unchanged push and a restore

```bash
uv run python scripts/perf_import.py --rides 2000
```

| Option | Default | What |
|---|---|---|
| `--rides` | 2000 | How many rides to generate |
| `--workers` | 4 | Import worker processes |
| `--keep` | off | Keep the generated files and library afterwards |
