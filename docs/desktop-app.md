# Desktop app (macOS)

`Fitlib.app` starts fitlib in the background and opens it in your browser, so you don't need
a terminal. It runs fitlib from its source folder: with fitlib installed as a package, use
`fitlib serve --open` instead (see [The browser app](browser-app.md)).

## Install

From the fitlib folder:

```bash
uv run fitlib app install      # writes ~/Applications/Fitlib.app; --dest, --port (default 8000)
```

Then drag `Fitlib.app` from Finder to the Dock. The first time you open it, macOS asks whether
to open an app from an unidentified developer; once you allow it, it opens without asking.

The app holds the full paths to the fitlib folder, `uv` and Node (apps opened from the Dock
don't see your shell's `PATH`). Run `fitlib app install` again after moving the folder or
switching Node versions.

## What a click does

1. **Rebuilds the browser app** if its sources changed (after a `git pull`), with a
   notification; `npm ci` runs first when the package lock changed. If the build fails, a
   dialog says so (with **Open log**) and fitlib isn't started, so an old browser app never
   runs against a newer server. Python packages are brought up to date by `uv run`.
2. **Reuses fitlib** if it's already running the same code, **restarts it** if it runs older
   code (a notification says so), or starts it. A fitlib started in a terminal with older
   code is left alone, with a dialog saying to stop it there. Another program on the port is
   reported too.
3. **Opens it in the browser.** If the update changed fitlib's calculations, the server
   updates the rides in the background, with progress in the library (see
   [Updating figures](browser-app.md#updating-figures)).

## Quitting and other commands

**Quit** is in the app's header; it asks first. From a terminal:

```bash
uv run fitlib app status       # running? from which code? where's the log?
uv run fitlib app stop         # the same as Quit
uv run fitlib app start        # what the app runs; --no-browser, --port
uv run fitlib app uninstall    # removes Fitlib.app; the library is kept
```

## Logs and state

| File | What |
|---|---|
| `~/Library/Logs/fitlib/fitlib.log` | The server's log (the previous run's is `fitlib.log.1`) |
| `~/Library/Logs/fitlib/launcher.log` | The app's own log |
| `~/.fitlib/app.json` | The server the app started (process, port, code) |
