# How figures are worked out

## Training figures

FTP-based figures (IF, TSS, W/kg, zone times) are **worked out when shown**, from figures stored
per ride (NP, best efforts, seconds at each watt and bpm) and the athlete history in effect on
the ride's date. Changing your FTP history applies everywhere immediately, with no recompute.

**Estimated FTP.** For rides before your first FTP entry, FTP is estimated as 0.95 × the best
20 minutes in the six weeks up to the ride, and marked as estimated.

**TSS from heart rate.** Rides without power get a TSS from heart rate: each riding second adds
(heart rate ÷ threshold heart rate)², and an hour at threshold scores 100, as an hour at FTP
does. It's worked out from the seconds stored at each bpm. The threshold heart rate is the
first of:

1. The one **set** in the athlete history on the ride's date.
2. **From your rides:** the heart rate through your hardest recent effort, as in Joe Friel's
   field tests. Each ride with power and heart rate keeps its best 30, 45 and 60 minutes of
   power (continuous riding, with heart rate for at least 90 % of it). An effort counts when,
   against the FTP on its own day (set or estimated):
   - **30 minutes all-out:** average power is at least 90 % of FTP. Its heart rate is the
     average over the **last 20 minutes**, after heart rate has caught up.
   - **45 to 60 minutes hard and steady:** NP is at least 85 % of FTP and power was even
     (NP ÷ average power at most 1.05). Its heart rate is the average over the whole effort.

   The highest such heart rate in the 90 days up to the day is used, since efforts short of
   all-out read low. Easy riding never counts: heart rate doesn't fall in step with power, so
   it would put the threshold too high.

   **Safeguard:** a reading more than 10 % above the estimate from your age, or at or above
   your max heart rate, is ignored (a strap fault, say); the next highest is used, else the
   age estimate.
3. **Estimated from your age** that year: 90 % of 208 − 0.7 × age (Tanaka's age-predicted
   maximum).

Settings shows today's threshold and, when it's from your rides, which effort it came from.
Older rides get these efforts when their figures are next brought up to date (the server does
this itself after an update, or run `fitlib recompute`).

The ride page says which ("from your rides", "estimated from age"), and a TSS from a threshold
that wasn't set is starred. With none of them, the ride has no TSS. Rides with power always use
power TSS; heart rate is used only when there's no FTP to compare with.

**TSS/hr** is a ride's TSS divided by its moving time in hours: how hard the ride was, whatever
its length. With TSS from power it equals 100 × IF²; rides scored by heart rate are on the same
scale. It's shown per ride only, never added up in Trends or goals.

## Reading the figures

Rough guides, as in the ride and Trends pages' **ⓘ** panels (after Coggan and Friel). A value on a
boundary belongs to the higher range.

| Figure | Ranges |
|---|---|
| **IF** (NP ÷ FTP) | under 0.75 recovery or easy endurance; 0.75–0.85 endurance or tempo; 0.85–0.95 sweet spot or threshold intervals; 0.95–1.05 a hard hour (time trial, race); 1.05 and up a hard effort under an hour |
| **TSS** | under 150 recovered by the next day; 150–300 some fatigue the next day; 300–450 tired for about two days; 450 and up several days |
| **TSS/hr** | under 50 easy; 50–70 endurance; 70–85 tempo or sweet spot; 85–100 threshold; 100 and up above threshold |
| **VI** (NP ÷ average power) | 1.00–1.05 steady (trainer, time trial, ERG); 1.05–1.15 rolling roads or a group ride; 1.15 and up surgy (crits, mountain biking) |
| **Decoupling** | below 0 % usually a warm-up effect; 0–5 % good aerobic endurance at that length and pace; 5–10 % near your limit; 10 % and up not yet durable. Meaningful on steady rides of an hour or more |
| **Fitness** (CTL) | under 30 casual riding; 30–60 riding regularly; 60–90 well trained; 90 and up heavy training. A ramp of 3–7 a week is sustainable; above about 8 risks illness or injury |
| **Fatigue** (ATL) | read against fitness: well below (more than 5 under) recovering or tapering; close (within 5) holding steady; above building, and carrying fatigue |
| **Form** (TSB) | below −30 overreaching; −30 to −10 productive training; −10 to +5 neutral; +5 to +25 fresh, ready to race; +25 and up very fresh (fitness fades if it stays there) |

**TSS, last 7 days** (Trends): the TSS of the 7 days up to the range's last day, against the
average of the 4 blocks of 7 days before it (fewer when your rides start later). Within 10 % of
the average is steady. A rolling week, so a Monday doesn't always read low against full weeks.

## Trends

Trends use the figures stored per ride, never the 1 Hz samples, so they're quick over years of
rides. Rides count on their **local date**; date ranges are local dates, both ends included.
Left out, a range ends today.

- **Volume:** rides, moving time, distance, climbing, work (kJ) and TSS per week (Monday to
  Sunday) or month. The first week or month is widened back to its start; empty ones show as
  zeros. Default: 12 weeks or 12 months.
- **Fitness, fatigue and form:** fitness (CTL) is an exponentially weighted average of daily
  TSS over 42 days, fatigue (ATL) over 7 days, and form (TSB) is yesterday's fitness minus
  fatigue. They're built up from your first ride, so a day's values don't depend on the range
  shown. Default: 90 days.
- **TSS** is the same as on each ride: from power and the FTP set on its date, or estimated;
  for rides without power, from heart rate. Rides with neither add 0 and are counted, so you
  can see what's missing.
- **FTP over time:** at the end of each week or month, the FTP set in the athlete history and
  the estimate (0.95 × the best 20 minutes in the six weeks up to that day). Default: a year.
- **Efficiency:** Normalized Power ÷ average heart rate (W per bpm) for each ride with power
  and heart rate lasting at least 20 minutes; higher means more power for the same heart rate.
  Shown with the ride's decoupling. Default: a year.
- **Best efforts by period:** the best power or heart rate at each duration from 1 s to 2 h,
  with the ride each came from. Default: 42 days.
- **Route progress:** every ride on the same route as a ride, oldest first.

## Goals

- **Periods:** weeks start on Monday; months are calendar months. Rides count on their local
  date, as in [Trends](#trends).
- **Measures:** moving time, distance, climbing, TSS (from power, or heart rate for rides
  without power) or the number of rides. One goal per period and measure, so up to 10 at once.
- **When a goal starts:** at the start of the week or month it was set in. Earlier periods
  aren't judged against it, and setting a new target starts it again, so past periods keep
  the result they had.
- **Met:** the amount reaches the target. The **streak** is the periods met in a row up to now;
  the current one counts once it's met. The last 12 finished periods are shown met or missed.
- Goals are kept in the library, so they're in [backups](backup.md).

## Records

Records are worked out whenever they're shown, from figures already kept for each ride, so
deleting, importing older rides or recomputing changes them with nothing to update.

- **What has records:**
  - **power** at 5 s, 1 min, 5 min, 20 min and 60 min
  - the **longest ride**, by distance
  - the **fastest on a route**, by average speed among rides on the same route (as in Route
    progress). Speed rather than time, because rides on a loop may do different numbers of
    laps.
- **Two kinds:**
  - **best ever:** the ride holds the best now
  - **at the time:** it beat every ride before it. One beaten since says which ride beat it.
- **Ties** go to the earlier ride: equalling a best isn't beating it.
- **Enough rides first:** power and distance records need 5 other rides to compare with, so
  the first rides of a new library aren't all records; a route record needs 1 other ride on
  the route.
- Heart rate has no records: a higher heart rate isn't an achievement.

## Dates and time zones

Dates and times are shown on the rider's clock. A ride's time zone comes from the first of:

1. **The file's own local time** (Garmin devices).
2. **The file's name**, when it is the local start time, as Zwift names files
   (`2026-04-29-07-23-09.fit`). It's used only when it is within 5 minutes of a real time
   zone's reading of the ride's start, so renamed files and wrong clocks are ignored. Daylight
   saving comes out right, as each file has the clock it was ridden on.
3. **The library's default time zone**, set on the Settings page or with `fitlib timezone`. It
   follows daylight saving for each ride's date. Changing it updates the rides that use it at
   once; if a ride moves to another day, its default bike may differ ("Apply to existing
   rides" on the Bikes page brings it in line).
4. Otherwise UTC, marked "UTC".

The ride page (and `fitlib show`) says which of these a ride's time came from, with a link to
Settings when it's the default or UTC; the library marks UTC dates.

FTP, weight and default bikes apply by the ride's date on that clock.

## Ride names

Rides you haven't named are named after their source and local start time, so rides on the same
day can be told apart: `Zwift 2026-11-15 07:23`, `Garmin indoor 2025-08-19 20:30`, or
`Ride 2025-08-11 02:00 UTC` for another device with no time zone. Searching finds rides by these
names (e.g. `2026-11-15`).

## Zwift worlds

Zwift records positions on Earth: London, New York, Paris and the other city worlds sit on the
real city, and the made-up ones on small Pacific islands (Watopia on Teanu, in the Solomon
Islands). A Zwift ride's **world** is the one whose area holds its start point, from the world
areas in [zwift-data](https://github.com/andipaetzold/zwift-data) (MIT).

It shows on the ride page, in the library's Source column ("Zwift (Watopia)") and in
`fitlib show`, and the library's **World** filter (`fitlib list --world`) finds a world's
rides. Zwift's route names aren't shown: no public data has the routes' paths to match a ride
to.
