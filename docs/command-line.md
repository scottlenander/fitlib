# The command line

Every command runs through uv from the fitlib folder: `uv run fitlib <command>`.
`uv run fitlib --help` lists them all, and `--help` after any command shows its options.

Rides are named by id: the full id, or any 4 or more characters from its start (`3f2a9c`),
as `fitlib list` shows them.

## Importing

```bash
uv run fitlib import ~/Documents/Zwift/Activities ~/Downloads/garmin_export.zip
```

- **import** takes folders (searched recursively), `.fit` files and `.zip` archives (Garmin
  Connect's bulk export).
- Files already imported are recognised by content and skipped, so running an import again, or
  resuming an interrupted one, is safe.
- Runs and other non-cycling activities are skipped.
- If a file records the same ride as one already in the library (start within 2 minutes, over
  80 % of the time shared), the ride already there is kept and the file is skipped; its
  original is still archived.
- Rides you deleted are skipped too (listed as "deleted before"); `--include-deleted` brings
  them back.
- The report ends with **New bests in the library**: the [records](figures.md#records) the new
  rides hold now (routes are checked only for up to 50 rides).
- Exit code 1 means some files couldn't be read.

To import new rides on their own while fitlib runs, see
[Watched folders](#watched-folders).

## Finding and showing rides

```bash
uv run fitlib list                          # newest first
uv run fitlib list --source zwift --since 2025-01-01 --sort power
uv run fitlib list --text "arenberg" --outdoor --min-minutes 60
uv run fitlib list --world watopia          # Zwift rides in one world
uv run fitlib list --tag z2 --bike giant --min-rpe 6
uv run fitlib show 3f2a9c                   # one ride
uv run fitlib show 3f2a9c --units metric    # override the configured units once
uv run fitlib tags                          # tags with their ride counts
uv run fitlib export -o rides.csv           # every ride as CSV, for a spreadsheet
uv run fitlib export --since 2025-01-01 --source zwift --units metric > zwift.csv
```

- **list** filters by text (name, notes, tags, source, device, bike), dates (UTC), source,
  indoor or outdoor, riding time, Zwift world (`--world`, see
  [Zwift worlds](figures.md#zwift-worlds)), tag (`--tag`, repeat to require several), bike
  (`--bike`) and effort (`--min-rpe`, `--max-rpe`). It sorts by start, duration, distance or
  power.
- Each ride's TSS is shown; `HR` marks TSS from heart rate (rides without power), and `*` a TSS
  from an estimated FTP or threshold heart rate.
- **show** prints one ride: local start time (and where it came from), device, times, distance,
  climbing, speed, power, heart rate and cadence. Then:
  - a **Training** block: NP, IF, TSS, TSS/hr, VI, work, W/kg and decoupling; or, for a ride
    without power, its TSS and TSS/hr from heart rate and the threshold heart rate used
  - time in **power zones** (7 Coggan zones) and **heart-rate zones** (5 zones by % of max HR)
  - **best efforts** (5 s to 60 min) and laps
  - **records** the ride holds, with what they beat (see [Records](figures.md#records))

- **export** writes every ride matching the same filters and `--sort` as `list` (no paging) as
  CSV: to `-o FILE` (refusing to overwrite it without `--force`) or to standard output, then
  says how many it wrote. The columns and format are in
  [Exporting to a spreadsheet](browser-app.md#exporting-to-a-spreadsheet).

[Training figures](figures.md#training-figures) explains how these are worked out.

## Similar rides, comparing and progress

```bash
uv run fitlib similar 3f2a9c                # rides on the same route
uv run fitlib similar 3f2a9c --effort       # rides with a similar effort
uv run fitlib compare 3f2a9c 7be1 c04d      # 2 to 4 rides' figures side by side
uv run fitlib progress 3f2a9c               # every ride on this ride's route, oldest first
```

- **similar** lists rides on the same route as a ride, with how much of its route each covered:
  "same" when both cover at least 70 % of each other's, "partly" from 30 %. With `--effort`,
  it lists the rides with the most similar effort (100 = identical), by length, NP or average
  heart rate, steadiness and the shape of the power or heart-rate curve, independent of FTP.
- **compare** prints 2 to 4 rides' figures side by side, one column per ride: date, moving
  time, distance, climbing, average speed and power, NP, IF, TSS, average heart rate,
  decoupling and the best 1, 5 and 20 minutes.
- **progress** lists every ride on the same route as a ride (both covering at least 70 % of
  each other's), oldest first, with time, distance, speed, power, NP, heart rate and TSS.

## Trends

```bash
uv run fitlib trends volume                 # last 12 weeks (--month: 12 months)
uv run fitlib trends fitness                # fitness, fatigue and form, last 90 days
uv run fitlib trends ftp --month            # set and estimated FTP, last year
uv run fitlib trends efficiency             # NP / heart rate per ride, last year
uv run fitlib trends curve --since 2025-01-01   # best power by duration (--hr: heart rate)
```

Each view takes `--since` and `--until` (local dates). `volume` and `ftp` take `--month`;
`fitness` shows each Sunday and the last day, or every day with `--daily`; `curve --hr` shows
heart rate. [Trends](figures.md#trends) explains each figure.

## Editing rides and tags

```bash
uv run fitlib edit 3f2a9c --name "Arenberg" --note "Windy" --rpe 7 --tag z2 --tag cobbles
uv run fitlib edit 3f2a9c 77b0e1 --bike "Giant Contend 1"    # several rides at once
uv run fitlib delete 3f2a9c 77b0e1          # asks first; --yes doesn't
```

- **edit** sets a ride's name, notes, effort (RPE 1–10), bike and tags. `--clear-…` removes a
  value and `--untag` removes a tag. Effort, bike and tags can be set on several rides at once;
  name and notes only on one.
- Tags are stored lower-case ("Z2" and "z2" are the same tag).
- **delete** removes rides with their 1-second data and their original files in the library.
  Your own copies, in Zwift's or Garmin's folders, are kept. It lists the rides and asks first.
  Their files are remembered, so importing a folder or a Garmin export again doesn't bring them
  back unless asked (`import --include-deleted`). Fitness, trends and estimated FTP follow at
  once.

## Bikes and default bikes

```bash
uv run fitlib bikes add "Giant Contend 1" --kind road --default-for outdoor --from 2020-01-01
uv run fitlib bikes default "Tarmac SL7" --for outdoor --from 2023-04-15
uv run fitlib bikes defaults                # the timeline
uv run fitlib bikes backfill --dry-run      # then without --dry-run
```

- **bikes** `add`, `list` (rides, distance and time per bike; `--all` includes retired),
  `rename`, `retire` and `unretire`. A retired bike keeps its rides; bikes are never deleted.
- Quote names with spaces: `"Giant Contend 1"`. Wherever a bike is asked for, its name in any
  case or a unique start of it works (`giant c`).
- **Default bikes** are set per kind of ride (`zwift`, `indoor` for other indoor rides,
  `outdoor`) from a date on, so older rides can have a different bike from newer ones:
  - `bikes default NAME --for outdoor --from 2023-04-15` sets one; `--clear` stops defaulting
    from a date; `--remove` deletes an entry; `bikes defaults` shows the timeline.
  - New imports get the default for their kind and local date, marked as a default bike
    (`show` says "(default)").
  - `bikes backfill` applies the defaults again to rides without a bike and to rides whose
    bike came from a default, so adding an older dated default later moves those rides. A
    bike you set with `edit --bike` is never changed.

## Goals

```bash
uv run fitlib goals set week time 8h        # 8 hours of riding each week (also 90m, 1h30m)
uv run fitlib goals set month distance 400  # in your display units: mi or km
uv run fitlib goals set week rides 3        # also climbing (ft or m) and tss
uv run fitlib goals show                    # this week's and month's amounts, streaks
uv run fitlib goals remove week rides
```

- **goals set** sets a weekly or monthly target, replacing one for the same period and
  measure. It starts from the current week or month (see [Goals](figures.md#goals)).
- **goals show** lists each goal with this period's amount, how much of the target is done,
  the streak and how many of the last 12 periods were met; `--units` overrides the config.

## Athlete

```bash
uv run fitlib athlete set --from 2025-01-01 --ftp 250 --weight 165 --max-hr 188 --lthr 165
uv run fitlib athlete born 1980             # threshold heart rate estimated from age
uv run fitlib athlete show                  # history, and today's values
```

- **athlete set** records FTP, weight, max heart rate and threshold heart rate (`--lthr`) from a
  date on. Each value carries forward until changed, so `--ftp 260` alone keeps the earlier
  weight. Weight is entered and shown in your display units and stored in kg.
- `athlete remove DATE` deletes an entry.
- `athlete born YEAR` (or `--clear`) sets the year of birth that threshold heart rate is
  estimated from when none is set (see [Training figures](figures.md#training-figures)).

## Time zone

```bash
uv run fitlib timezone                      # show the default time zone
uv run fitlib timezone America/New_York     # set it (or --clear)
```

The default time zone is used for rides whose files don't say where they were ridden (see
[Dates and time zones](figures.md#dates-and-time-zones)).

## Watched folders

```bash
uv run fitlib watch add ~/Documents/Zwift/Activities   # import new rides while serving
uv run fitlib watch list                    # watched folders and the latest files found
uv run fitlib watch scan                    # import what's new in them now
uv run fitlib watch remove ~/Documents/Zwift/Activities
```

New rides in watched folders are imported while `fitlib serve` (or the desktop app) runs.
`watch scan` imports what's new in them now, without the server. See
[Watched folders](configuration.md#watched-folders) for how it works.

## Recomputing

```bash
uv run fitlib recompute                     # only needed after fitlib's calculations change
```

**recompute** rebuilds rides from their archived original files. It's only needed when
fitlib's calculations change (`import` and the library page say so), and the server does it on
its own when it starts (see [Updating figures](browser-app.md#updating-figures)). By default it
updates just the rides that need it; give ride ids, or `--all` for every ride. Rides deleted
while it runs are skipped.

## The app and backups

- `fitlib serve` runs the [browser app](browser-app.md).
- `fitlib app` installs and controls the [desktop app](desktop-app.md).
- `fitlib sync` keeps an [encrypted backup](backup.md).
