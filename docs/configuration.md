# Configuration and watched folders

## Configuration

By default the library lives in `~/.fitlib/library`. To change it, create
`~/.fitlib/config.toml` (or point `$FITLIB_CONFIG` or `--config` at another file):

```toml
library = "~/Rides/fitlib"   # relative paths are relative to this file
units = "imperial"           # or "metric"; imperial is the default
```

Units only affect display (mi, mph, ft, lb vs km, km/h, m, kg). Everything is stored in SI
units, as in the FIT files themselves. The browser app's **Metric units** switch overrides
them in that browser.

## Watched folders

While `fitlib serve` (or the [desktop app](desktop-app.md)) runs, it watches the folders added
with `fitlib watch add` or on the Settings page, and imports new `.fit` and `.zip` files in
them, searched recursively, as [`fitlib import`](command-line.md#importing) does.

- A file is imported once it has stopped changing for 10 seconds, so a ride still being written
  isn't read half done. Zwift's `inProgressActivity.fit` (rewritten all through a ride) and
  hidden files are ignored.
- When the server starts, and every 10 minutes, each folder is scanned for files added while
  nothing was watching. Files already imported with the same size and modification time are
  passed over without being read, so the scans stay quick; the first scan of a folder you had
  already imported reads each file once and finds it already in the library.
- A file that couldn't be read is tried again once it changes.
- A folder that disappears (an unplugged Garmin at `/Volumes/GARMIN/...`, or a renamed folder)
  is shown as missing and watched again when it comes back.
- Folders added from the command line are picked up within 30 seconds.
- The library folder, folders inside it and folders holding it can't be watched (its archive
  holds `.fit` files). `fitlib serve --no-watch` serves without watching.
- Watched folders and the files found in them are stored in the library but belong to this
  computer: their paths mean nothing elsewhere, so [backups](backup.md) leave them out.

On a Mac, watching a folder in Documents needs the same permission (Files and Folders) as
importing from it.
