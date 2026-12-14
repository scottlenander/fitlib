# The browser app

```bash
uv run fitlib serve --open     # http://localhost:8000/
```

Options: `--port`, `--host`, `--no-watch` (don't import from watched folders) and
`--no-recompute` (don't update figures after an update). On a Mac, the
[desktop app](desktop-app.md) starts it for you.

The server listens on this computer only (127.0.0.1) and has no login, so don't expose it (see
[Security](data-and-security.md#security-on-this-computer)). Without a build of `web/` it
shows a page saying how to build one.

## Trends (`/trends`)

The page the app opens on (`/` leads here).

- **Goals** (when any are set), above everything else and not tied to the range: each goal's
  amount this week or month against its target, with a bar, a mark for each of its last 12
  weeks or months (filled: met), and its streak. See [Goals](figures.md#goals).
- A range (6 weeks, 3 months, 6 months, 1 year, all, or From/To dates) and weeks or months,
  kept in the URL.
- Summary figures: fitness, fatigue and form on the last day (form named by its band, e.g.
  "fresh"), the last 7 days' TSS against the 4 weeks before (up, down or steady), and FTP as
  set / estimated ("179 / 178 W"). Hovering over a figure's name says how it's worked out; its
  **ⓘ** button explains how to read it (see [Figure explanations](#figure-explanations)).
- **Fitness and fatigue** over daily TSS, with form below.
- **Volume** bars: time, distance, climbing, TSS or rides.
- **FTP**, set and estimated.
- **Efficiency:** a dot per ride (outdoor and indoor) with its 28-day average; a dot opens its
  ride.
- **Best efforts,** power or heart rate, against the past year (by default), all time or the
  period before.
- Each chart's numbers are under **Show table**. [Trends](figures.md#trends) explains how each
  is worked out.

## Library (`/library`)

Older links to the library at `/` with a search or filters in them still open it.

- **Search** by name, notes, tags, bike or device, and **filter** by source, indoor or outdoor,
  power, dates, minimum riding time, tag, bike, effort and Zwift world. Columns sort, and
  results come in pages. All of it is kept in the URL, so reloads, the back button and links
  keep the view.
- **Export CSV** (beside the count) downloads every ride matching the search and filters, not
  just the page shown, in the list's order (see [Exporting](#exporting-to-a-spreadsheet)).
- TSS from heart rate (rides without power) is marked `HR`, and TSS from an estimated FTP or
  threshold heart rate `*` (see [Training figures](figures.md#training-figures)).
- **Selecting rides:** tick rides from any page or filter, or every ride on a page with the
  header box. The selection lasts for the browser tab, up to 500 rides. Then:
  - **Compare** (2 to 4 rides).
  - **Edit** sets the effort, bike or tags of them all at once. Fields left on Keep stay as
    each ride has them, and tags are added or taken off without touching a ride's other tags.
    Name and notes are edited on the ride's page.
  - **Delete**, after a confirmation.
  - **Export** downloads just those rides as CSV, in the order picked.

  Selected rides deleted elsewhere since (another tab, the command line) are unselected when
  an edit or delete finds them gone, with nothing changed.

### Exporting to a spreadsheet

The CSV has one row per ride: date and start time on your clock and in UTC, name, source,
Zwift world, indoor or outdoor, device, moving and elapsed time (`h:mm:ss`), distance,
climbing and speeds in your units (named in each header, e.g. "Distance (mi)"), power, NP, IF,
TSS and where it came from, TSS/hr, the FTP used, W/kg, work, VI, heart rate, cadence, decoupling,
bike, tags, effort, notes, the ride id and its file. Cells are plain numbers, missing values
are empty, and the file is UTF-8 with a byte-order mark so Excel shows accents. Text you typed
that starts like a formula (`=`, `+`, `-`, `@`) gets a leading `'`, so a spreadsheet never
runs it.

## Ride (`/rides/<id>`)

- Summary and training figures; time in power and heart-rate zones; best efforts; laps. The
  training figures include **TSS/hr** (TSS per hour of riding), and FTP, IF, TSS, TSS/hr, VI and
  Decoupling have an **ⓘ** button (see [Figure explanations](#figure-explanations)).
- **Records** (when the ride holds any): its best power, longest distance or fastest time on
  its route, each with the ride it beat or the ride that has beaten it since (a link). Best
  efforts marks the power records. [Records](figures.md#records) explains what counts.
- **Ride Stats:** power, heart rate, cadence, speed and altitude stacked on one axis, over
  **time** or **distance**. Zoom by dragging the bar's ends or scrolling; **Show whole ride**
  zooms back out.
- **Map** (rides with positions): the route with its start (hollow) and finish (filled), beside
  Ride Stats on wide screens. Pointing at Ride Stats puts a dot where you were at that moment;
  zooming Ride Stats highlights that stretch. Outdoor routes are drawn on a plain background
  unless the street map is on (Settings). Zwift routes are always on a plain background,
  named with their world: Zwift's positions aren't real places, and Zwift's own map artwork
  can't be bundled.
- **Edit details** sets the name, notes, effort, bike and tags. **Delete ride** asks, then
  deletes it and returns to the library.
- **Similar rides:** rides on the same route (newest first, to see progress) and with a
  similar effort, each with a **Compare** link, plus a link comparing the ride with its 3
  closest.
- **Progress on this route** charts every ride on the route by date (average speed by default,
  or power, heart rate or moving time), this ride marked, with their table.

## Figure explanations

Hovering over or tabbing to a figure's name shows a one-line hint. Figures that need more have an
**ⓘ** button beside the name: clicking, tapping or pressing Enter opens a panel with what the
figure means, a table of how to read it (with the range this value falls in marked), its formula
worked out with this ride's or this range's numbers, and how to use it. Escape, a click outside or
the button again closes it. The ranges are the usual rough guides; [Reading the
figures](figures.md#reading-the-figures) lists them.

## Compare (`/compare?ids=a,b,c`)

- The rides with colour keys (**Remove** takes one out) and their figures side by side.
- Ride Stats with power, heart rate, cadence, speed and altitude overlaid, zoomable, with Show
  whole ride; best efforts overlaid.
- Rides are lined up by **distance** when they all recorded it, so the same point on a route
  lines up, with a **time gap** chart (how far behind or ahead of the first ride each was,
  stops included). Otherwise, or if you choose, by **time**.
- Power and heart rate are smoothed over 10 s by default (off or 30 s to choose).
- A **Map** overlays the routes in each ride's colour. Rides in the same place as the first
  ride with a route (real places, or one Zwift world) share it, and the others are listed.
- A link naming rides deleted since leaves them out (the link is rewritten, and the page says
  how many).

## Import (`/import`)

Choose or drop `.fit` and `.zip` files. The results list what was imported (with links), what
was already in the library, skipped and failed, and rides you deleted, with **Import them
anyway** to bring those back. **New bests in the library** lists the
[records](figures.md#records) the imported rides hold now; for imports of more than 50 rides
routes aren't checked, and over 500 rides each ride's page shows its records instead.

## Bikes (`/bikes`)

- **Your bikes:** each with its rides, distance and time in whole hours ("339 hrs"); rename,
  change kind, retire and bring back. **Add a bike** sits under it.
- **Default bikes:** the dated [default-bike](command-line.md#bikes-and-default-bikes)
  timeline, with **Set a default** and **Apply to existing rides** (**Preview**, then
  **Apply**; bikes chosen by hand are never changed) under it.

Distances and heights across the app group thousands with commas ("1,204.6 mi").

## Settings (`/settings`)

Sections, most-used first, each with its parts indented under it:

- **Display:** the theme, the **Metric units** switch and the **Street map under outdoor
  routes** switch. The street map is off by default; when on, map images load from
  OpenStreetMap, which then sees the areas you look at. All three are remembered in this
  browser.
- **Athlete:**
  - **Today:** FTP, weight, max and threshold heart rate in effect today. A threshold from your
    rides gives the date of the ride with the [hard effort](figures.md#training-figures) it
    came from, linked to it: "153 bpm (from Tue 10 Nov 2026)".
  - **Values over time:** the history (FTP, weight in your units, max and threshold heart rate
    from a date on) and the form to add or replace values.
  - **Year of birth**, for estimating threshold heart rate.
- **Goals:** the goals set, each with **Remove**, and **Set a goal**: each week or month;
  riding time (in hours), distance (mi or km), climbing (ft or m), TSS or rides; and a target.
  Setting a goal for the same period and measure replaces it.
- **Time zone:** the library's default time zone, from a list or with **Use this computer's
  time zone**; saving says how many rides moved (see
  [Dates and time zones](figures.md#dates-and-time-zones)).
- **Watched folders:** each with its state (watching, not found, can't be watched, or not
  watched with `--no-watch`), the files found and **Stop watching**. **Scan now**, and
  **Latest files (n)**: the latest files found that weren't already in the library, linked to
  their rides, folded away until clicked. **Add a folder** by its path (`~` for home), or with
  one click when Zwift's Activities folder or a Garmin is found on this computer. See
  [Watched folders](configuration.md#watched-folders).

## On every page

- **New rides:** while a page is open, the app checks every 15 s (5 s on Settings; not while
  the tab is hidden) whether the server's watcher has imported rides. If it has, the library,
  trends and ride pages refresh, and a notice says how many arrived, and any new bests they
  set, with a link (**Dismiss** hides it).
- **Light or dark:** one button in the header (and in Settings) showing the mode in use, a sun
  or a moon, named in a hint on hover; clicking switches mode. The theme follows your system
  until you choose; units start from the [config](configuration.md). Both choices are
  remembered in this browser.
- **Quit:** when the server was started by the [desktop app](desktop-app.md) (or with
  `fitlib serve --allow-quit`), a **Quit** button in the header stops it after asking; the
  page then says fitlib has stopped. A server started in a terminal has no Quit button: stop
  it with Ctrl+C.

## Updating figures

When the server starts after an update that changed fitlib's calculations, it recomputes the
rides that need it in the background (`--no-recompute` to not). The library shows the progress
("Updating figures after an update: 40 of 120 rides"), and pages refresh when it's done.
Stopping the server partway keeps the rides done; the rest are done next time. From the
command line, [`fitlib recompute`](command-line.md#recomputing) does the same.
