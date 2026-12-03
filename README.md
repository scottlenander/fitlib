# fitlib

[![License: MIT](https://img.shields.io/github/license/scottlenander/fitlib)](LICENSE)
[![Open issues](https://img.shields.io/github/issues/scottlenander/fitlib)](https://github.com/scottlenander/fitlib/issues)

A local library for your cycling `.fit` files from Zwift and Garmin. Fitlib imports your rides,
efficiently stores them on your machine, and interprets the data into human readable form, in the browser or on the command line.

![fitlib's Trends page in dark mode: a weekly riding-time goal, summary figures for fitness,
fatigue, form, TSS and FTP, and charts of daily load and form over three
months](docs/images/trends_screenshot_12_2026.png)

- **Your rides, summarised:** power, heart rate, NP, IF, TSS, zones, best efforts, laps,
  charts and a map, with FTP taken from your history on each ride's date.
- **Records:** best power, longest ride and fastest on a route, with a notice when a new ride
  sets one.
- **Find and compare:** search and filter the library, find rides on the same route or with a
  similar effort, overlay 2 to 4 rides, and export any list of rides as CSV.
- **Trends and goals:** volume, fitness and fatigue, FTP, efficiency and best efforts over
  time, and weekly or monthly targets with streaks.
- **Hands-off importing:** point it at Zwift's Activities folder or a Garmin, and new rides
  arrive on their own.
- **Local and private:** nothing leaves your computer, unless you set up an
  [encrypted backup](docs/backup.md).

## Requirements

- macOS or Linux (the desktop app is macOS only)
- [uv](https://docs.astral.sh/uv/), which installs Python 3.14 for you (pinned in
  `.python-version`)
- [Node](https://nodejs.org/) 26 (pinned in `.nvmrc`), to build the browser app

## Setup

```bash
git clone git@github.com:scottlenander/fitlib.git
cd fitlib
uv sync                        # Python and its packages, from uv.lock
npm --prefix web ci            # the browser app's packages
npm --prefix web run build     # build the browser app
```

## Quickstart

```bash
uv run fitlib import ~/Documents/Zwift/Activities     # import a folder (or .fit files, or a .zip)
uv run fitlib athlete set --from 2025-01-01 --ftp 250 # your FTP from a date (also on Settings)
uv run fitlib watch add ~/Documents/Zwift/Activities  # import new rides on their own

uv run fitlib app install      # macOS: Fitlib.app in ~/Applications; drag it to the Dock
uv run fitlib serve --open     # or open fitlib in the browser from a terminal

uv run fitlib list             # the library, newest first
uv run fitlib --help           # every command
```

Then open the app: it starts on Trends (with your goals), the library lists your rides, and each
ride's page has its figures, charts, map and similar rides.

## Documentation

| Guide | What's in it |
|---|---|
| [Desktop app (macOS)](docs/desktop-app.md) | Installing `Fitlib.app`, what a click does, quitting, logs |
| [The browser app](docs/browser-app.md) | Every page: trends, library, ride, compare, import, bikes, settings |
| [The command line](docs/command-line.md) | Every command, grouped by task |
| [How figures are worked out](docs/figures.md) | Training figures, trends, dates and time zones, Zwift worlds |
| [Configuration and watched folders](docs/configuration.md) | The config file, units, importing new rides on their own |
| [Encrypted backup](docs/backup.md) | Keeping an encrypted copy on a USB drive, NAS or synced folder |
| [Your data and security](docs/data-and-security.md) | What's stored where, upgrading, how the server protects the library |

## Development

- [Development](docs/development.md): code layout, the rules it follows, working on the
  browser app, the [web API](docs/web-api.md) and CI.
- [Tests](tests/README.md): running the checks, fixtures, e2e mode and what's tested.
- [Scripts](scripts/README.md): the helper scripts.

## License

[MIT](LICENSE)
