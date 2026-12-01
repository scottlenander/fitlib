# Web API

`fitlib serve` serves a JSON API under `/api`, which the browser app uses. Interactive docs
are at [`/docs`](http://localhost:8000/docs) while it runs.

- Every figure is in SI units (metres, seconds, m/s, kg); `GET /api/settings` gives the
  configured display units.
- Rides can be named by id or by a prefix of 4 or more characters.
- Only this computer's browser pages and tools can use it (see
  [Security](data-and-security.md#security-on-this-computer)).

## Endpoints

| Endpoint | What |
|---|---|
| `GET /api/health` | Status, version, ride count, how many rides have older figures, the background recompute's progress (`recompute`: `total`, `done`), `build` (which code the server runs) and `can_quit` |
| `POST /api/app/quit` | Stops the server once it has answered (202). Only with `fitlib serve --allow-quit` |
| `GET /api/rides` | The library: `q` text search, `since`/`until`, `source`, `indoor`, `min_duration_s`/`max_duration_s`, `has_power`, `tag` (repeat for all of several), `bike_id`, `has_bike`, `min_rpe`/`max_rpe`, `world` (Zwift rides in one world), `sort`, `desc`, `offset`, `limit` (≤ 200). Each ride says where its time zone came from (`time_zone_source`) and, for Zwift rides, its `zwift_world` |
| `GET /api/rides/export` | Every ride matching the list's filters and sort (no paging) as CSV (`text/csv`, an attachment named `fitlib-rides-YYYY-MM-DD.csv`); `units=imperial\|metric`, the config's by default |
| `POST /api/rides/export` | `{"ids": [...], "units": "metric"}` (1–500 rides, by id or prefix): those rides as CSV, in the order given; 404 listing any that aren't in the library |
| `GET /api/zwift-worlds` | The Zwift worlds the `world` filter takes (`slug`, `name`) |
| `GET /api/rides/{id}` | One ride (id or 4+ character prefix): summary, training figures, zones, power/HR curves, laps, location box, metadata |
| `GET /api/rides/{id}/similar` | `kind=route` (default): rides covering ≥ 30 % of this ride's route, with `overlap` each way and `same_route`; `kind=effort`: the closest efforts with `similarity` (0–100). `limit` ≤ 50. `has_route` says whether the ride has positions |
| `GET /api/rides/{id}/route-progress` | Every ride on the same route as this one (itself included), oldest first, as list entries; `has_route` says whether it has positions |
| `GET /api/rides/{id}/records` | The records the ride holds (`kind`: `power` with `duration_s`, `distance` or `route_speed`), each with `value`, `best_ever`, `at_the_time`, `rides` compared, and the `previous` best and the ride that has `beaten_by` it since (`id`, `name`, `start`, `local_start`, `value`) |
| `POST /api/records/new` | `{"ids": [...]}` (1–500 ride ids, e.g. just imported; unknown ones skipped): the rides holding a library best now, oldest first, with those records; routes are checked only for up to 50 rides (`routes_checked`) |
| `GET /api/trends/span` | The first and latest ride's local dates (`null` for an empty library) |
| `GET /api/trends/volume` | `period=week\|month`, `since`/`until` (local dates): rides, `moving_s`, `distance_m`, `ascent_m`, `kj`, `tss` and `rides_without_tss` per week (from Monday) or month, empty ones included |
| `GET /api/trends/fitness` | `since`/`until`: per day `tss`, `fitness` (CTL), `fatigue` (ATL), `form` (TSB); `rides_without_tss` |
| `GET /api/trends/ftp` | `period`, `since`/`until`: per week or month, the set `ftp` and the `estimated` FTP on its last day |
| `GET /api/trends/efficiency` | `since`/`until`: per ride with power and HR (≥ 20 min), `efficiency` (NP / HR), `np`, `avg_hr`, `decoupling_pct`, `indoor` |
| `GET /api/goals` | Each goal (`period`: `week` or `month`; `measure`: `time`, `distance`, `climbing`, `tss` or `rides`; `target` in seconds, metres, TSS or rides; `since`) with this period's `start`, `amount` and `met`, its last 12 finished periods (`history`: `start`, `amount`, `met`) and `streak`; `today` |
| `PUT /api/goals/{period}/{measure}` | `{"target": 28800}`: set a goal, replacing one for the same period and measure, from the current week or month; 422 for a target of 0 or less or more than could be ridden. Returns every goal |
| `DELETE /api/goals/{period}/{measure}` | Remove a goal (204; 404 if there's none) |
| `GET /api/trends/curve` | `kind=power\|hr`, `since`/`until`: the best value at each duration with its `ride_id` and `start` |
| `GET /api/watch` | Watched folders (`state`: watching, missing, error, or stopped with `--no-watch`; `files` found), the latest files that weren't already in the library (`outcome`, `detail`, `ride_id`), files `waiting` to settle, and `last_import` |
| `POST /api/watch/folders`, `DELETE /api/watch/folders?path=` | Watch a folder (`{"path": "~/Documents/Zwift/Activities"}`; 422 for a path that isn't a folder or holds the library, 409 if watched) or stop watching it |
| `POST /api/watch/scan` | Look for new files now: in the background with the watcher running, otherwise before answering, with counts |
| `GET /api/compare` | `ids` (repeat, 2–4, ids or prefixes): each ride's detail and its samples on one shared axis. `align=distance` (metres; with each ride's time `gap` to the first) or `time` (seconds); by default distance when every ride recorded it. `smooth` 0, 10 or 30 s for power and HR; `points` along the axis |
| `GET /api/rides/{id}/streams` | 1 Hz samples as columns; `fields` to choose (lat/lon only when asked for), `step` to thin out |
| `PATCH /api/rides/{id}/meta` | Name, notes, rpe, bike_id, tags. Fields left out stay; `null` clears |
| `POST /api/rides/bulk-meta` | `ids` (1–500, ids or prefixes) plus rpe, bike_id, add_tags, remove_tags for all of them: fields left out stay, `null` clears. All the rides change or none (an unknown ride or bike is a 404); returns `updated` |
| `GET /api/tags` | Tags with ride counts |
| `GET/POST /api/bikes`, `PATCH /api/bikes/{id}` | Bikes with totals; add; rename, kind, retire |
| `GET /api/bikes/defaults`, `PUT/DELETE /api/bikes/defaults/{slot}/{date}` | Dated default bikes |
| `POST /api/bikes/backfill?dry_run=` | Re-apply default bikes, as `bikes backfill` |
| `GET /api/athlete`, `PUT/DELETE /api/athlete/{date}` | Athlete history (FTP, weight, max and threshold HR), today's values, the year of birth and today's threshold estimated from it |
| `PUT /api/athlete/birth-year` | `birth_year` (1900 to this year, or `null` to clear) |
| `POST /api/imports` | Upload `.fit`/`.zip` files (multipart `files`); returns what happened to each |
| `GET /api/settings` | Default display units, library folder, default time zone |
| `GET /api/settings/time-zones` | The time zones the default can be set to (IANA names) |
| `PUT /api/settings/timezone` | Set (`{"timezone": "America/New_York"}`) or clear (`null`) the default time zone; returns how many rides changed and how many may need their default bike checked |

## Errors

Errors are JSON with a `detail` message:

| Status | When |
|---|---|
| 404 | Unknown rides or bikes (requests naming several rides list every missing one in `missing`) |
| 409 | Ambiguous id prefixes (with `candidates`) and duplicate bike names |
| 422 | Invalid values |

The browser app's TypeScript types are generated from this API's OpenAPI description (see
[Development](development.md#changing-the-api)).
