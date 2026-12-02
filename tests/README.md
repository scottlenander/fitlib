# Tests

fitlib has five suites:

| Suite | Where | What it drives |
|---|---|---|
| Python unit tests | `tests/unit/` | The Python modules, laid out like `src/fitlib` (`ingest/`, `metrics/`, `store/`, `services/`, `desktop/`...); `fixtures/` checks the fixture files themselves |
| CLI tests | `tests/cli/` | The `fitlib` command, through Typer's test runner against temp libraries, one file per command |
| API tests | `tests/api/` | The web API, through FastAPI's test client, over imported fixture rides; one folder per area: `app/`, `rides/`, `importing/`, `training/`, `settings/` |
| Browser app unit tests | `web/src/**/*.test.ts` | The browser app's logic (Vitest), next to the module each tests |
| Browser tests | `tests/e2e/` | The built app in Chromium (Playwright) |

The Python suites and the browser tests use the synthetic rides in [`fixtures/`](#fixtures).

## Running the checks

```bash
uv run ruff check .            # lint
uv run ruff format --check .   # formatting (`uv run ruff format .` fixes it)
uv run lint-imports            # module boundaries
uv run mypy                    # types (src, tests and scripts)
uv run pytest                  # every Python test
uv run pytest tests/unit       # or one suite: tests/unit, tests/cli, tests/api

cd web                         # the browser app
npm run lint && npm run typecheck && npm run format:check
npm test                       # unit tests (Vitest)

cd tests/e2e                   # browser tests; the first time:
                               # npm ci && npx playwright install chromium
npm run lint && npm run typecheck && npm run format:check
npm test                       # Playwright; starts scripts/e2e-server on port 3200
npm run report                 # the HTML report of the last run
```

The browser tests start [`scripts/e2e-server`](../scripts/README.md#e2e-server), which builds
`web/` if its sources changed, imports the fixtures into a fresh temp library and serves it in
[e2e mode](#e2e-mode). Locally, Playwright reuses a server that's already running (without
importing again), so stop it after changing code:

```bash
lsof -ti tcp:3200 | xargs kill
```

CI runs all of this on pull requests (see
[Continuous integration](../docs/development.md#continuous-integration)).

## Conventions

- Each behaviour is tested once, at the lowest level that shows it: logic in unit tests, the
  command's options and output in CLI tests, the HTTP contract and each variant of a rule in
  API tests, and whole tasks in the browser tests.
- Each Python test has a docstring saying what it checks, with **Given** (inputs) and
  **Expect** (outcome).
- Assertions that aren't self-explanatory carry a short failure message saying what should
  happen.
- The browser tests are written as steps, with page objects and components holding the
  locators. Their conventions, and how to debug a failure, are in
  [`.claude/skills/playwright-tests/`](../.claude/skills/playwright-tests/SKILL.md).

## Fixtures

All test rides are **synthetic**; no real ride data is committed. They are described in
`tests/fixtures/specs.py` as blocks of constant power, so figures can be checked against values
worked out from the spec. Outdoor rides loop around 50°23′48″N, 3°24′55″E, near Roubaix, France (one
rides its own loop near Ypres); Zwift rides loop around Watopia's coordinates.

The fixtures cover: a steady Zwift ride (written as Zwift writes: named after its local start time,
a 1989 local time inside, the odometer on the first record only), Garmin intervals with a lap per
segment, a 10-minute pause, smart recording (irregular samples), no power meter, an indoor ride
without HR or GPS, a second recording of the Zwift ride, a ride from another maker (Wahoo) with no
time zone and no power or heart rate, a run, two rides inside a `.zip`, an exact duplicate and a
truncated file. Four more rides, outdoor near Arras with heart rate only (3, 4, 7 and 8 Aug), are
kept in `tests/fixtures/extra/` rather than the fixture folder, so they're never in the library at
the start: the browser tests drop one into a watched folder, edit two together and delete one.

The files in `tests/fixtures/fit/` are generated from the specs and committed. After changing the
specs or the generator, rebuild them:

```bash
uv run python -m tests.fixtures.generate
```

`tests/unit/fixtures/test_fixtures_current.py` fails if the committed files (in both folders) are
out of date.

## E2E mode

With `FITLIB_E2E=1` and `FITLIB_E2E_FIXTURES` pointing at a fixtures folder, `fitlib serve`
adds `/e2e` shortcuts for the browser tests' set-up. It only runs over a library inside the
system temp folder, so they can't touch real rides. Each shortcut is also done through the UI by
some test:

| Shortcut | `TestData` | Also tested through the UI by |
|---|---|---|
| `GET /e2e/rides` | `rideIds`, `rideId`, `findRideId` | (read-only) |
| `POST /e2e/rides/{id}/reset-meta` | `resetMeta` | Editing rides (`rideEdits.spec.ts`) |
| `POST /e2e/rides/{id}/delete` | `deleteRide` (doesn't remember the file as deleted) | Deleting rides (`rideDelete.spec.ts`) |
| `POST /e2e/reset`, `POST /e2e/import/{file}` | (not used yet) | Importing (`import.spec.ts`) |
| `POST /api/imports` | `importFile` (extra rides kept out of the library at start-up) | Importing (`import.spec.ts`) |
| `GET /api/watch`, `DELETE /api/watch/folders` | `stopWatchingLeftovers` (folders a failed run left) | Watched folders (`watchedFolders.spec.ts`) |

In e2e mode, only folders inside the temp folder can be watched, and no folders are suggested.

## What's tested

### Python unit tests

- **FIT round trip** (`tests/unit/fixtures/test_fit_roundtrip.py`): rides written with `fit-tool`
  decode with `fitdecode` on Python 3.14 with identical timestamps, power, heart rate, cadence,
  positions, distance, speed, altitude, session and laps; missing channels stay missing; a truncated
  file is rejected. This guards both libraries, neither of which declares Python 3.14 support.
- **Fixtures are current** (`tests/unit/fixtures/test_fixtures_current.py`).
- **Settings** (`tests/unit/store/test_settings.py`): values back with their types (and as stored by
  earlier versions), clearing, the machine-local settings being exactly the sync ones, and no raw
  setting reads or writes outside the store.
- **Storage contracts** (`tests/unit/store/`, the catalog's in `tests/unit/store/catalog/`, one file
  per role): one suite runs against every catalog (SQLite, memory) and blob store (filesystem,
  memory): each catalog playing every role, round trips, duplicate hashes, id prefixes, time
  windows, every search filter (including where a ride starts), text search, sorting with missing
  values last, paging, replacing summaries, trend rows (with each ride's heart rate squared, summed,
  for heart-rate TSS), athlete history, editing metadata (one ride, or several at once with nothing
  changed if one fails), bikes (unique names ignoring case, name/prefix lookup, renames refreshing
  search, totals), tag counts, default-bike entries and the tag/bike/effort filters, invalid blob
  keys, Parquet streams; library settings; listing rides by where their time zone came from, and
  changing it (name and search follow the new date); plus upgrading a phase 1a database, marking
  existing rides' time zones as from their file, and keeping athlete entries when threshold heart
  rate is added.
- **Ingest** (`tests/unit/ingest/`): scanning folders, files and zips (skipping hidden files and
  macOS zip junk); decoding device, sport, local time, records and laps; local times used only when
  real (Zwift's 1989-12-31, seconds since power-on and impossible offsets ignored; zones from -12 h
  to +14 h, to the nearest 15 minutes); rejecting bad files; distance from the odometer, or added up
  from speed when few records carry it (as from Zwift), carrying on from the first reading and not
  growing through pauses; time zones from file names (real Zwift names, winter and summer, +5:45,
  the -12 h and +14 h edges, copies; renamed files, impossible dates and offsets no zone has
  ignored) and the default zone (daylight saving), in order after the file's own; 1 Hz normalization
  (short gaps filled, pauses kept, duplicate timestamps).
- **Metrics** (`tests/unit/metrics/`): elapsed and moving time, distance, speed, climbing, power,
  heart rate, cadence, location box and laps; NP (against a step-by-step reference), kJ, VI, best
  efforts (incl. never across a pause), decoupling, histograms, zone boundaries, IF/TSS, TSS from
  heart rate (an hour at threshold scoring 100, mixed rides summing their parts, power preferred),
  heart rate per watt over 90 days once there are 3 rides (short, old and power-less rides left
  out), threshold heart rate estimated from age, estimated FTP and athlete values carrying forward.
  Expected values are worked out from the specs (e.g. 200 W for an hour at FTP 250 → IF 0.80, TSS
  64).
- **Default time zone** (`tests/unit/analysis/test_timezone.py`): only rides without their own
  follow it, with daylight saving; changing and clearing it; an unknown zone changing nothing; rides
  moved to another day with a default bike counted.
- **Training** (`tests/unit/analysis/`): FTP, weight and max HR from the history; estimated FTP from
  the best ride in the window (both ends of the six weeks included, matching a brute force over
  every fixture ride's stored curve); FTP changes applying without a recompute; a ride without power
  getting TSS from a set threshold heart rate or one estimated from age (a set one winning); power
  TSS kept for rides with power; impossible years of birth refused; the threshold from your rides
  (making heart-rate TSS equal power TSS on them, using the set or estimated FTP, needing 3 recent
  rides, a set threshold winning) and today's threshold.
- **Zwift worlds** (`tests/unit/metrics/test_zwift.py`): each world's centre and corners found as
  that world, no two worlds overlapping, real rides and points just outside a world in none, only
  Zwift rides with positions having a world, worlds by name.
- **Maps** (`tests/unit/metrics/test_track.py`, `tests/api/rides/test_map.py`): a straight road kept
  as its two ends, wobble within 3 m dropped and corners kept, a closed loop keeping its shape, a
  wiggly track capped at its point limit with its ends, a fixture loop inside its bounds with rising
  distances and the right start-to-finish gap, no track without positions and none without distance;
  the API's route for an outdoor ride, a Zwift ride (named world), an indoor ride (empty) and an
  unknown ride (404).
- **Routes and similar rides** (`tests/unit/metrics/test_route.py`,
  `tests/unit/analysis/test_similar.py`): geohash cells against published values, neighbours
  (including across the date line), the fixture loops' fingerprints (same loop shares its cells,
  Watopia none, indoor empty); route matches with GPS drift, partial and one-sided overlap, ordering
  and limits; effort features, the similarity scale, ranking, and power rides kept apart from
  HR-only ones, and a ride with a one-minute stop still a similar effort. Import and recompute store
  fingerprints.
- **Trends** (`tests/unit/analysis/test_trends.py`): TSS equal to the ride page's for every fixture
  ride, with set and estimated FTP and from heart rate; rides without power adding heart-rate TSS to
  volume and fitness; including estimates looking back before the range; volume by week and month by
  local date (a ride late on Sunday UTC counted on Monday, empty weeks as zeros); fitness, fatigue
  and form by hand and independent of the range; FTP per week and month, and an estimate expiring
  after six weeks; efficiency only for rides with power, heart rate and 20 minutes; best efforts
  leaving out rides outside the range by local date; route progress; an empty library; default
  ranges and a backwards range refused. The store's trend rows and best curve by period are in the
  catalog contract tests.
- **Export** (`tests/unit/services/test_export.py`): headers carrying the units; a ride's row
  (its local date and time, figures as plain numbers, TSS from power with the estimated FTP);
  metric and missing values; tags joined and typed text that looks like a formula guarded; the
  guard itself; the file's BOM and CRLF ends, read back the same; every page of a long list in
  the list's order; a selection in the order picked, each once, refused with a ride gone; an
  empty export with only the header.
- **Goals** (`tests/unit/analysis/test_goals.py`, `tests/unit/services/test_goals.py`): each
  measure's amount equal to the week's total in Trends; a ride late on Sunday in UTC counted on
  its local Monday; a monthly goal across a month end; the streak (counting the current period
  only once met); periods before a goal started left out; 12 periods of history with the full
  streak counted; weekly goals first; goals set from the current period, replaced and restarted,
  removed, refused for impossible targets, and measured against the fixture rides. The setting's
  JSON round trip is in `tests/unit/store/test_settings.py`.
- **Records** (`tests/unit/analysis/test_records.py`, `tests/unit/services/test_records.py`):
  best ever and at the time, and beaten since by a later ride; a tie isn't a record; five other
  rides needed first; only the record durations the ride lasted; deleting the holder passing the
  record on; the longest ride, skipping rides without distance; fastest on a route by speed, not
  time; every record in order; the bests some rides hold now, oldest first, skipping unknown rides
  and routes when there are too many. The store's count of rides per duration is in the catalog
  contract tests.
- **Comparing rides** (`tests/unit/analysis/test_compare.py`): lining up by time (rides ending
  early) and by distance (to the shortest ride); the time gap, between whole seconds and with a 60 s
  step at a stop; no distance refused; smoothing that flattens spikes but never fills a pause; only
  recorded channels returned.
- **Deleting rides** (`tests/unit/services/test_deleting.py`, `tests/api/rides/test_delete.py`,
  catalog contract and CLI tests): the ride, its stream and original file gone, others untouched;
  several at once all or none (an unknown id deletes nothing); deleted files remembered and skipped
  on re-import (alone or inside a zip), `include_deleted` / `--include-deleted` bringing them back
  for good, test set-up deletes not remembered; the API's single and bulk delete (1 to 500 rides,
  repeats counted once, 404 for unknown rides with a readable message); compare, bulk edit and bulk
  delete listing every missing ride at once (`missing`) and changing nothing; recent watched-folder
  files marked when their ride is deleted; `fitlib delete` asking, `--yes`, unknown rides; the
  watcher reporting deleted files as skipped.
- **Metadata** (`tests/unit/test_metadata.py`, `tests/unit/services/test_bikes.py`): tag
  normalization; edits (kept, set and cleared fields, tags added and removed, a bike chosen by
  hand); ride kinds; dated default bikes by local date; backfill never overwriting a bike set by
  hand, dry runs, and repeat runs.
- **Services** (`tests/unit/services/`): a list of rides loading the athlete's values and the bikes
  once (with the same figures as one ride on its own), and making the same queries for one ride as
  for eight (estimated FTPs come from the loaded profile); every missing ride named at once; the
  Zwift world filter and its errors; sample columns (positions only when asked, unknown ones
  refused); matches by route and by effort; editing and deleting all or nothing, each ride once;
  compare's checks (2 to 4 rides, no repeats, offered smoothing, distance only when every ride has
  it); bike names tidied, partial bike changes, the default timeline; the athlete today; removing
  entries that aren't there.
- **Desktop launcher** (`tests/unit/desktop/`): the browser app's fingerprint (sources, lock, config
  and `index.html` count; tests and `node_modules` don't), building only when it changed, `npm ci`
  only for a new lock or missing packages, a failed install or build leaving no stamp and keeping
  the end of npm's output; real servers started (waiting for health, recording the state, the last
  log kept), found, stopped through the API, a server from a terminal and another program on the
  port left alone, a server failing to start reported with its log; each click's outcome (start,
  reuse, rebuild and restart, an old server from a terminal, another program, a failed build or
  start); messages reaching osascript as arguments only, and "Open log"; `Fitlib.app`'s Info.plist,
  its script run with a fake uv (spaces in every path), Node's and uv's folders kept as linked (not
  the versioned folders behind them), the icon on macOS, reinstalling, and another app's folder
  never replaced or removed; `fitlib app` start, stop, status, install and uninstall;
  `python -m fitlib`.
- **Recompute** (`tests/unit/services/test_recompute.py`): outdated rides brought up to date with
  metadata kept; streams rewritten; a Zwift ride dated 1989 repaired (its time zone from its name);
  a Zwift ride without distance given it; missing raw files reported; stopping between rides; rides
  deleted before or while being worked out skipped (no stream left behind). The server's background
  recompute: progress while it runs, every outdated ride current after, nothing to do, and stopped
  partway leaving the rest outdated.
- **Encrypted backup** (`tests/unit/sync/`, `tests/unit/store/test_snapshot.py`): sealed objects
  round trip; a changed byte in any part, another key, or another object's place refused; object
  names stable and revealing nothing; the keyfile opening only with its passphrase, its settings
  authenticated, short passphrases refused. Push then restore giving the same rides, metadata and
  files byte for byte, without watched folders; the folder listing only opaque names; **no plaintext
  in any byte of the folder** (ride ids, file hashes, notes, tags, devices, file names, the SQLite
  and Parquet headers, each ride's first GPS point as float64, float32 and FIT semicircles); second
  pushes uploading only changes; a push failing part way keeping the last copy; another computer's
  push needing `--force`; a tampered or swapped object, a newer schema and a wrong passphrase
  stopping a restore before the catalog is written; status; passphrase changes; no ride details in
  the logs. Snapshots leave out this computer's data and are byte-identical when nothing changed.
  The commands run end to end with an in-memory keychain; the Keychain store against a stand-in
  keyring backend.
- **Security** (`tests/api/app/test_security.py`, `tests/unit/store/test_private_library.py`):
  loopback hosts answered and other hosts (DNS rebinding) refused on pages and API; writes of every
  method and multipart uploads from another site, another port, `Origin: null` or a cross-site
  `Sec-Fetch-Site` refused with nothing changed; the app's own pages, same-origin and typed-in
  requests, and tools without browser headers accepted; reads sent without CORS permission; security
  headers on pages, API answers, errors and refusals, and no CSP on the API docs; any host answered
  (writes still checked) when serving on a network address; `fitlib serve` refusing other hosts by
  default. Library folders created or tightened to 0700, including by restore.
- **Watched folders** (`tests/unit/services/test_watching.py`): which folders can be watched (full
  paths, `~`, not the library or near it, inside the temp folder in e2e mode); which files
  (`.fit`/`.zip`, not Zwift's in-progress file or hidden ones); summing up a file's or a zip's
  import; scans importing new files once, retrying a failed file once it changes, leaving files
  still being written; the watcher step by step with a fake clock (catching up, waiting for a file
  to settle, idle passes leaving the library closed, deleted files, a folder missing then back,
  folders added and removed, scans on request and every 10 minutes); and with the real file watcher,
  a dropped-in ride imported, also after a restart. The store's watched folders and files are in the
  catalog contract tests, with opening a new library from several threads at once.
- **Importer** (`tests/unit/services/test_importing.py`): the whole fixture folder (imports,
  duplicates, skips, failures), re-import, stored files and streams, overlapping recordings, the
  process pool, cleanup after a failed write, and no coordinates in logs; time zones from a Zwift
  file's name (also inside a zip) and from the default for a renamed file.
- **Config** and **display formatting** (both unit systems).

### CLI tests

- **CLI** (`tests/cli/`, one file per command; `test_sync.py` and `test_app.py` cover `fitlib
  sync` and `fitlib app`): options, output and exit codes. The fixture rides are imported once per
  session and copied for each test. Covered: `import` (counts, problem files, deleted rides and
  new bests, none when nothing is new); `list` filters, paging, TSS marks and `--world` (unknown
  worlds and other sources refused); `show` (figures, zones, best efforts, units, the Zwift world,
  where the time came from, records); `export` to standard output (in metric) and to a file
  (longest first, refused without `--force`, a bad world leaving the file alone); `similar` by
  route and effort, with nothing to match and for rides needing a recompute; `compare` side by
  side, with one ride refused; `progress` on the loop, alone and without GPS; `edit` and
  `delete`; `bikes`, defaults and backfill; `athlete` and `born`; `goals` with targets typed as
  hours, minutes, miles, kilometres, feet or metres; every `trends` view, a backwards range and
  an empty period; `timezone` shown, set, cleared and refused; `watch` add, scan, list and remove
  (a relative path, a folder watched twice and an unknown one refused; files still being
  written; nothing watched); `recompute`; `serve` in normal and e2e mode, with and without
  `--no-watch`, recompute and quitting; a bad config file.

### API tests

- **API** (`tests/api/`): the fixture rides are imported once into a template library; read-only
  tests share it and tests that change anything get their own copy. Covered: every list filter,
  sorting and paging, bad parameters; the world filter (unknown worlds and other sources refused)
  and the worlds list; where each ride's time zone came from; ride detail by id and prefix,
  ambiguous prefixes, training figures with estimated and set FTP, zones and curves; streams
  (default columns, location only on request, thinning, unknown fields); metadata edits (partial,
  clearing, validation leaving the ride unchanged), and of several rides at once (repeats counted
  once, the name left alone, bad values or an unknown ride changing nothing); tags, bikes,
  default-bike timeline and backfill keeping hand-set bikes; athlete history (with threshold heart
  rate), the year of birth and its estimate, impossible years refused, heart-rate TSS on rides and
  the library list, and the threshold from your rides ahead of the age (on a ride, and today's from
  age with no recent rides); uploads (`.fit`, `.zip`, duplicates, bad and non-FIT files, unsafe file
  names, default bikes, no coordinates in logs); settings; health (the background recompute's
  progress, the build id changing only with the code); quitting (absent unless allowed, 202 then the
  server told to stop, refused from another site, and a real `fitlib serve --allow-quit` process
  exiting cleanly); the placeholder page, app-route fallback and 404s for unknown API paths and
  missing assets; `/e2e` shortcuts (including deleting a ride so it can be imported again) only in
  e2e mode and never over a library outside the temp folder; the built app served when present;
  similar rides (the loop's rides as the same route, a partly shared copy, rides without a route,
  effort ranking, bad requests) and the outdated-rides count; comparing (by distance by default, by
  time, four rides by prefix, smoothing, too few or many rides, the same ride twice, unknown rides,
  a ride without distance); the default time zone (zones listed, a ride without one moving to the
  evening before in New York and back to UTC when cleared, rides with their own untouched, unknown
  zones refused); trends (the span, weekly and monthly volume adding up to the rides, default
  ranges, fitness from the Zwift ride, FTP before and after setting one, efficiency, best efforts
  naming their rides, an empty period, backwards ranges refused); watched folders (added as typed,
  listed, removed, refusals, a missing folder, Zwift's folder suggested until it's watched, a scan
  without the watcher, the server's watcher importing a new folder's ride and then one copied in,
  and e2e mode keeping to the temp folder); route progress (the loop oldest first, rides alone or
  without GPS, unknown rides); and records (a ride's power bests, a route record naming the ride it
  beat, none, unknown rides, new bests among every fixture ride, bad requests refused); goals
  (none, set, listed from this Monday and the 1st, replaced, removed, a missing goal's 404, and
  bad targets, periods and measures refused); export (the same rides and order as the list, the
  content type and file name, metric, a selection in order, a ride gone giving a 404 listing it,
  bad filters, units and selections refused).

### Browser app unit tests

- **Browser app unit tests** (`web/src/**/*.test.ts`): durations, distances, speeds, heights and
  weights in both unit systems, and weights typed in either; local versus UTC start times; the
  library's URL state (reading, writing, defaults, every filter, turning it into an API query, the
  World filter dropping another source and the other way round); where a ride's time zone came from,
  in words; tag parsing; which theme applies (remembered choice, else the system); picking rides to
  compare or edit (up to 500, a whole page at once, stored selections read safely), what the bulk
  edit form sends, and the compare page's address; the trends summary (the last day's fitness,
  fatigue and form, total TSS, FTP at the end, dashes with no data); what the athlete form saves
  (blank fields left out, pounds to kilograms, a date and a value needed); the stacked charts'
  spacing and their time (minutes, shown as a clock) and distance axes; the trends page's URL state,
  preset and custom ranges, the comparison ranges for best efforts, the 28-day average, volume
  figures in both unit systems, and date labels; moments shown on this computer's clock; records in
  words (titles, values in both unit systems, what each beat or was beaten by, the new-bests
  notice); goals in words (names, amounts in both unit systems, progress, the record of past
  periods) and targets as typed (hours, mi or km, ft or m; zero, negative, unreadable and part
  rides refused); the library's export link (filters, sort and units, no paging).

### Browser tests

- **Browser tests** (`tests/e2e/`), each written as steps with page objects:
  - *Smoke*: library → open a ride → back → import page → pick two rides and compare them → trends
    over all the rides.
  - *Trends* (18 to 31 Aug 2025, rides no other spec changes): the range from the URL; estimated
    FTP; volume by week as a table, distance instead of time, by month; FTP each Sunday; efficiency
    of the rides with heart rate, opening one; fitness's table with that day's TSS; best power
    against the past year and the period before (with the difference), heart rate, opening the ride
    behind a best and back with choices kept; a preset from the header ending today, kept across a
    reload; a backwards range refused; the app opening on Trends (first in the header, the app's
    name leading back to it) and an old library link with a search opening the library.
  - *Library*: search and an empty result; each filter and filters combined; sorting both ways;
    paging, kept across a reload; the estimated-TSS mark; the World filter (Watopia finding the
    Zwift ride, shown as "Zwift (Watopia)", London nothing, Garmin clearing the world).
  - *Ride detail*: summary, training with an estimated FTP, zones, best efforts, laps and charts; a
    ride without power (only TSS from heart rate and the threshold from your rides); a start time
    without a real local time (UTC; Zwift's 1989 date ignored); switching units, remembered across
    reloads and pages; an unknown ride; where the start time came from (the device, or the Zwift
    ride's file name), and the Zwift ride's world.
  - *Import*: a new ride imported and opened from the results, listed as a new best (fastest on its
    loop) and its page saying what it beat; duplicates, a run, an overlapping recording and a broken
    file reported.
  - *Records*: the intervals ride's four power records up from the Zwift ride, marked in Best
    efforts, linking to the Zwift ride, which is the longest; a ride holding none has no Records
    section.
  - *Export* (18 to 31 Aug, read-only): Export CSV downloads the three rides there, newest
    first, in miles; in metric, with two rides a page, still all three, in km; two rides picked
    and exported, in the order picked. Accessibility scan with the selection bar.
  - *Goals* (owns the library's goals, cleared first and removed at the end): a zero target
    refused; a weekly riding time goal set in Settings from this Monday, then replaced (not
    added); a monthly distance goal typed in miles beside it; both on Trends with this period's
    progress and a named bar; both removed from Settings, leaving Trends without a Goals
    section. Accessibility scans of both pages with goals.
  - *Ride edits*: every detail edited, shown on the ride and found in the library by name, tag, bike
    and effort; clearing details; a too-long tag refused with nothing saved; Cancel.
  - *Maps*: an outdoor ride's route on a plain background, named with its distance and
    start-to-finish gap, pointing at Ride Stats putting a dot on it and zooming highlighting a
    stretch (cleared by Show whole ride), no map images loaded, accessibility scans in light and
    dark. The street map switched on in Settings: map images under an outdoor route (answered by the
    test, never fetched) with OpenStreetMap's credit; none for the Zwift ride, drawn on a plain
    background as Watopia; switched off and kept off across a reload. No map for the indoor ride.
    Compare: two outdoor routes sharing a map, the Zwift and indoor rides listed, an accessibility
    scan.
  - *Rides that are gone* (an id no ride has, standing for one deleted since; nothing is changed): a
    compare link naming it compares the other two and says one was left out (no longer in the link);
    with one ride left, the page asks for more. A selection holding it: an edit unselects it and
    changes nothing, and deleting a selection of only that ride unselects it and deletes nothing.
  - *Deleting rides* (an extra ride on 8 Aug, imported by the spec): asking from its page, Cancel
    focused, cancelling with the button and with Escape, an accessibility scan of the dialog;
    deleting, back in the library with "Deleted …" (not again after a reload), the ride gone and its
    page not found; importing its file again leaving it out as deleted before, and **Import them
    anyway** bringing it back. Deleting it from the library's selection: "Delete 1 ride", gone,
    unselected and "Deleted 1 ride.".
  - *Bulk edits* (two extra rides on 3 and 4 Aug, imported by the spec): both selected with the page
    checkbox and given an effort, a new bike and two tags; one unselected (the page box
    part-ticked), the other's effort cleared and a tag taken off; the library's filters finding the
    edits; Close and Clear selection. A too-long tag refused with neither ride changed. An
    accessibility scan with the form open.
  - *Bikes*: add (a duplicate name refused), rename and change kind, retire and bring back; the
    default timeline (set, no bike, remove); Preview and Apply, giving the indoor ride its default
    bike.
  - *Athlete*: save (including threshold heart rate), carry forward, replace and remove values;
    weight in lb and kg; an empty entry refused. A year of birth (this year, so no fixture ride
    changes) saved with its estimate, kept across a reload, 1899 refused, and cleared.
  - *Settings*: the theme button showing the system's mode until clicked, its hover hint, switching
    and staying switched across reloads and pages, header and Settings in sync; metric units
    switched in Settings only and applying everywhere.
  - *Quit*: the button in the header, its dialog with Cancel focused, and Cancel and Escape keeping
    fitlib running (pressing Quit would stop the shared server; the API tests stop a real one). An
    accessibility scan of the dialog.
  - *Time zone*: the ride without a time zone said to be in UTC, marked UTC in the library; choosing
    New York moves it to the evening before, said to be the default, with the link to Settings;
    clearing returns it to UTC; on a computer in Tokyo, one click picks Asia/Tokyo. The Zwift ride
    is dated by its file name (in *Ride detail*).
  - *Watched folders*: a new temp folder watched through Settings; the extra ride dropped into it
    imported once it settles, listed with its link, announced on the page (with a new best when
    other specs' rides share its loop), opened from the notice,
    and the notice dismissed; stopping watching keeps the ride. Scan now finding a broken file
    (listed) and a ride already in the library (not listed, not announced); on a phone, long paths
    wrap. Paths that aren't full, don't exist, or are outside the temp folder refused with the
    reason. Accessibility scans with the notice and the latest files.
  - *Similar rides*: the other rides on the loop listed as the same route, newest first, and opened;
    the effort tab reached with the arrow keys, closest first, no HR-only rides; the indoor ride (no
    GPS) and the Zwift ride (alone in Watopia) saying why there's nothing; progress on the loop,
    oldest first with this ride marked, by speed then power, opening the oldest ride, the ride
    without power's TSS marked "HR*" and explained, and no progress section for a ride alone on its
    route.
  - *Ride stats*: switching the charts between time and distance; the zoom bar's label, and Show
    whole ride enabled once zoomed in and resetting it.
  - *Security*: the app served with its Content-Security-Policy, and the library, a ride with its
    charts, Trends, Bikes and Settings working under it with no violations; a remembered theme
    applied by the theme script alone, before the app's code runs. A page on another site (served by
    the test on another local port, since Chromium already keeps public sites away from localhost)
    uploading to the import: fitlib answers 403, read from the browser's network log, and the page
    can't see the answer.
  - *Phone width*: the library, ride, compare and trends pages (and Settings, in *Watched folders*)
    don't scroll sideways on a 390 px screen, and pass the accessibility scan there (wide tables
    scroll in boxes a keyboard can reach).
  - *Compare*: two rides picked in the library and compared (figures side by side, lined up by
    distance with a time gap, zoomed in and back out), picks kept back in the library; a fifth ride
    selected but not compared, picks kept while filtering, cleared; lining up by time, smoothing off
    and removing rides down to one; comparing from Similar rides, with one ride and with the 3
    closest.
  - *Accessibility*: axe WCAG 2.2 AA scans of every page (including Bikes, Settings, the ride's edit
    form, both Similar rides tabs, route progress with its table, the compare page by distance, by
    time and with too few rides, and Trends with every table shown and with a backwards range) in
    light mode, dark mode from the system, and dark mode chosen in the app.
