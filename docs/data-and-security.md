# Your data and security

## What's stored

```
library/
  catalog.sqlite3                     per ride: summary, laps, best efforts, watt/bpm histograms,
                                      route fingerprint, your notes/tags (searchable); athlete
                                      history; hashes of deleted rides' files
  blobs/raw/<sha[:2]>/<sha>.fit       every original file, unchanged
  blobs/streams/<year>/<id>.parquet   each ride's 1-second samples (zstd Parquet)
```

- Ride ids are random.
- Location (start point and area, and the route fingerprint: the ~150 m cells a ride passed
  through) is kept in its own tables, and coordinates are never written to logs.
- Everything is in SI units, as in the FIT files.

**After upgrading** to a version with new calculations, the server updates the rides in the
background when it starts (see [Updating figures](browser-app.md#updating-figures)), or run
[`fitlib recompute`](command-line.md#recomputing). The library page and the command line say
when it's needed.

## Security on this computer

fitlib has no login: it's meant for the account that runs it.

- `fitlib serve` listens on 127.0.0.1 only, so other computers can't reach it (`--host` can
  change that, with a warning).
- Web pages in your own browser can send requests to `localhost`, so the server also checks
  where requests come from:
  - It only answers requests addressed to `localhost`, `127.0.0.1` or `[::1]`, so a site that
    points its own domain at your computer ("DNS rebinding") can't read the library.
  - Anything that changes the library (POST, PUT, PATCH, DELETE) is only accepted from
    fitlib's own pages: a browser's `Origin` must match, and a `Sec-Fetch-Site` naming another
    site is refused. The command line, scripts and `curl` send neither and work as before.
- Every response tells the browser not to embed it in other sites, not to guess file types,
  not to send referrers, and (Content-Security-Policy) to run only fitlib's own scripts and
  talk only to fitlib.
- The one outside source allowed is OpenStreetMap's map images, which load only when the street
  map is switched on. Those requests send the page's origin (`http://localhost:8000`) as their
  referrer, as OpenStreetMap asks of web pages, and nothing else.
- The API docs at `/docs` load from a CDN, so they go without the policy.
- The library folder is readable only by your account (mode 700). Existing libraries are
  tightened the next time they're opened.

For a copy kept off this computer, see [Encrypted backup](backup.md).
