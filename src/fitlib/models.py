"""Domain objects shared by every layer.

These live outside ``fitlib.store`` so ingest and metrics never depend on storage. All
measurements are SI: metres, metres per second, seconds, watts, beats and revolutions per
minute. Conversion to other units happens only when displaying them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum

# Best efforts are kept for these durations, in seconds (1 s to 2 h).
CURVE_DURATIONS_S: tuple[int, ...] = (
    1, 5, 10, 30, 60, 120, 300, 600, 1200, 1800, 3600, 5400, 7200,
)  # fmt: skip

type Curve = tuple[tuple[int, float], ...]
"""Best efforts as ``(duration in seconds, best average over that duration)``, shortest first."""

type Histogram = tuple[tuple[int, int], ...]
"""Time at each value as ``(value, seconds)``, lowest value first, e.g. seconds at each watt."""

type Route = frozenset[str]
"""The ~150 m grid cells (7-character geohashes) a ride passed through: its route fingerprint."""


class Units(StrEnum):
    """Which units figures are shown in. Stored data is always SI."""

    IMPERIAL = "imperial"
    METRIC = "metric"


class OffsetSource(StrEnum):
    """Where a ride's time zone (its offset from UTC) came from."""

    # The file's own local time (Garmin devices).
    DEVICE = "device"
    # The file's name, e.g. Zwift's ``2026-04-29-07-23-09.fit`` (local start time).
    FILE_NAME = "file_name"
    # The library's default time zone, set by the user.
    DEFAULT = "default"
    # None found: times are shown in UTC.
    NONE = "none"


class Source(StrEnum):
    """Where a ride was recorded, from the FIT file's manufacturer field."""

    ZWIFT = "zwift"
    GARMIN = "garmin"
    OTHER = "other"

    @property
    def label(self) -> str:
        """Display name of the source.

        Returns:
            The source as people write it, e.g. ``"Zwift"``.
        """
        return {"zwift": "Zwift", "garmin": "Garmin", "other": "Other"}[self.value]


@dataclass(frozen=True)
class Lap:
    """Figures for one lap of a ride (a stretch between two presses of the lap button).

    Attributes:
        index: Position of the lap in the ride, starting at 0.
        start_offset_s: Seconds from the ride's start to the lap's start.
        elapsed_s: Length of the lap in seconds, pauses included.
        distance_m: Distance covered, or ``None`` without distance or speed data.
        avg_power: Average power over riding seconds, or ``None`` without a power meter.
        max_power: Highest power, or ``None`` without a power meter.
        avg_hr: Average heart rate, or ``None`` without a heart-rate strap.
        max_hr: Highest heart rate, or ``None`` without a heart-rate strap.
    """

    index: int
    start_offset_s: int
    elapsed_s: int
    distance_m: float | None
    avg_power: float | None
    max_power: int | None
    avg_hr: float | None
    max_hr: int | None


@dataclass(frozen=True)
class Box:
    """An area between two latitudes and two longitudes (not across the date line).

    Attributes:
        min_lat: Southern edge, in degrees.
        min_lon: Western edge, in degrees.
        max_lat: Northern edge, in degrees.
        max_lon: Eastern edge, in degrees.
    """

    min_lat: float
    min_lon: float
    max_lat: float
    max_lon: float

    def contains(self, lat: float, lon: float) -> bool:
        """Whether a position is inside the box (edges included).

        Args:
            lat: Latitude in degrees.
            lon: Longitude in degrees.

        Returns:
            ``True`` if it is.
        """
        return self.min_lat <= lat <= self.max_lat and self.min_lon <= lon <= self.max_lon


@dataclass(frozen=True)
class GeoSummary:
    """Where an outdoor ride happened.

    Location is sensitive, so it is stored separately from the rest of the ride.

    Attributes:
        start_lat: Latitude of the first recorded position, in degrees.
        start_lon: Longitude of the first recorded position, in degrees.
        min_lat: Southern edge of the area ridden, in degrees.
        min_lon: Western edge of the area ridden, in degrees.
        max_lat: Northern edge of the area ridden, in degrees.
        max_lon: Eastern edge of the area ridden, in degrees.
    """

    start_lat: float
    start_lon: float
    min_lat: float
    min_lon: float
    max_lat: float
    max_lon: float


@dataclass(frozen=True)
class ThresholdEffort:
    """A ride's best sustained effort of one length, for finding threshold heart rate.

    Measured from the samples when a ride is imported. Whether it was hard enough to show
    threshold depends on the FTP, so that is decided when read.

    Attributes:
        duration_s: The effort's length: 1800, 2700 or 3600 seconds.
        avg_power: Its average power, in watts.
        np: Its Normalized Power, in watts.
        hr: Its average heart rate: over the last 20 minutes for 30-minute efforts (as in
            the 30-minute field test), over the whole effort for longer ones.
    """

    duration_s: int
    avg_power: float
    np: float
    hr: float


@dataclass(frozen=True)
class DatedThresholdEffort:
    """A ``ThresholdEffort`` with the ride it's from, as the catalog lists them.

    Attributes:
        ride_id: The ride's id.
        start: The ride's start (UTC).
        utc_offset_s: Offset of the rider's clock from UTC, if known.
        effort: The effort.
    """

    ride_id: str
    start: datetime
    utc_offset_s: int | None
    effort: ThresholdEffort

    @property
    def local_date(self) -> date:
        """The day of the ride in the rider's local time, or in UTC when that isn't known.

        Returns:
            The date.
        """
        return (self.start + timedelta(seconds=self.utc_offset_s or 0)).date()


@dataclass(frozen=True)
class RideSummary:
    """What a ride's file says and what fitlib computed from it. Never edited by the user.

    Attributes:
        start: Time of the first record, in UTC (timezone-aware).
        utc_offset_s: Local time minus UTC in seconds, when known (see ``utc_offset_source``).
        source: Who recorded the ride.
        device: Readable device name, e.g. ``"Garmin Edge 540"``, if known.
        sport: FIT sport, normally ``"cycling"``.
        sub_sport: FIT sub-sport, e.g. ``"road"`` or ``"virtual_activity"``, if known.
        indoor: Whether the ride was indoors (virtual, trainer, or no GPS).
        elapsed_s: Seconds from start to finish, pauses included.
        moving_s: Seconds spent riding: not paused, and moving or pedalling.
        distance_m: Distance in metres, or ``None`` without distance or speed data.
        ascent_m: Total climbing in metres, or ``None`` without altitude data.
        avg_speed_mps: Distance divided by moving time, in metres per second.
        max_speed_mps: Highest speed, in metres per second.
        avg_power: Average power over riding seconds (zeros included), in watts.
        max_power: Highest power, in watts.
        avg_hr: Average heart rate, in beats per minute.
        max_hr: Highest heart rate, in beats per minute.
        avg_cadence: Average cadence while pedalling (zeros left out), in rpm.
        has_power: Whether any power was recorded.
        has_hr: Whether any heart rate was recorded.
        has_gps: Whether any position was recorded.
        laps: Per-lap figures, in order.
        geo: Start point and area for rides with GPS, else ``None``.
        np: Normalized Power in watts (needs at least 30 s of power), else ``None``.
        kj: Work done in kilojoules, else ``None``.
        vi: Variability index, NP divided by average power, else ``None``.
        decoupling_pct: Aerobic decoupling (Pw:HR drift from the first half to the second) in
            percent, for rides of 20 min or more with power and heart rate, else ``None``.
        power_curve: Best average power for each of ``CURVE_DURATIONS_S`` the ride lasted.
        hr_curve: Best average heart rate for the same durations.
        power_histogram: Riding seconds at each whole watt.
        hr_histogram: Riding seconds at each whole beat per minute.
        utc_offset_source: Where ``utc_offset_s`` came from; ``NONE`` when it is ``None``.
        threshold_efforts: The best 30-, 45- and 60-minute efforts with power and heart rate.
    """

    start: datetime
    utc_offset_s: int | None
    source: Source
    device: str | None
    sport: str
    sub_sport: str | None
    indoor: bool
    elapsed_s: int
    moving_s: int
    distance_m: float | None
    ascent_m: float | None
    avg_speed_mps: float | None
    max_speed_mps: float | None
    avg_power: float | None
    max_power: int | None
    avg_hr: float | None
    max_hr: int | None
    avg_cadence: float | None
    has_power: bool
    has_hr: bool
    has_gps: bool
    laps: tuple[Lap, ...] = ()
    geo: GeoSummary | None = None
    np: float | None = None
    kj: float | None = None
    vi: float | None = None
    decoupling_pct: float | None = None
    power_curve: Curve = ()
    hr_curve: Curve = ()
    power_histogram: Histogram = ()
    hr_histogram: Histogram = ()
    utc_offset_source: OffsetSource = OffsetSource.NONE
    threshold_efforts: tuple[ThresholdEffort, ...] = ()

    @property
    def end(self) -> datetime:
        """When the ride finished.

        Returns:
            The start plus the elapsed time, in UTC.
        """
        return self.start + timedelta(seconds=self.elapsed_s)

    @property
    def local_start(self) -> datetime | None:
        """Start time as the rider's clock showed it.

        Returns:
            The start shifted by ``utc_offset_s`` (still labelled UTC), or ``None`` if the
            ride's time zone isn't known.
        """
        if self.utc_offset_s is None:
            return None
        return self.start + timedelta(seconds=self.utc_offset_s)


@dataclass(frozen=True)
class AthleteEntry:
    """One dated change to the athlete's FTP, weight, max or threshold heart rate.

    Each value carries forward on its own until a later entry sets it again, so an entry can
    change just one of them.

    Attributes:
        effective_from: The first day (in the rider's local time) the values apply.
        ftp: Functional threshold power in watts, or ``None`` to leave it unchanged.
        weight_kg: Body weight in kilograms, or ``None`` to leave it unchanged.
        max_hr: Maximum heart rate in bpm, or ``None`` to leave it unchanged.
        threshold_hr: Threshold (lactate threshold) heart rate in bpm, or ``None`` to leave
            it unchanged.
    """

    effective_from: date
    ftp: int | None = None
    weight_kg: float | None = None
    max_hr: int | None = None
    threshold_hr: int | None = None


@dataclass(frozen=True)
class RideMeta:
    """What the user adds to a ride. Everything is optional.

    Attributes:
        name: The user's name for the ride; a default name is shown when ``None``.
        notes: Free-text notes.
        rpe: Perceived effort from 1 (very easy) to 10 (maximal).
        bike_id: Id of the bike ridden, from the ``bikes`` table.
        tags: Tag names, e.g. ``("cobbles", "z2")``.
        bike_from_default: Whether ``bike_id`` was filled in from the default bikes (so a
            backfill may change it) rather than chosen by the user (never changed).
    """

    name: str | None = None
    notes: str | None = None
    rpe: int | None = None
    bike_id: str | None = None
    tags: tuple[str, ...] = ()
    bike_from_default: bool = False


@dataclass(frozen=True)
class Ride:
    """A ride in the library: its summary, the user's metadata, and how it was imported.

    Attributes:
        id: Random UUID. Never derived from the file, date or location.
        sha256: Hash of the original .fit file, used to detect re-imports.
        summary: Figures from the file and computed by fitlib.
        imported_at: When the ride was imported, in UTC.
        metrics_version: Version of the calculations used for ``summary``.
        source_name: The original file name, for display only.
        meta: What the user added.
    """

    id: str
    sha256: str
    summary: RideSummary
    imported_at: datetime
    metrics_version: int
    source_name: str
    meta: RideMeta = field(default_factory=RideMeta)

    @property
    def short_id(self) -> str:
        """The first 8 characters of the id, enough to refer to a ride.

        Returns:
            The id prefix.
        """
        return self.id[:8]

    @property
    def display_name(self) -> str:
        """The user's name for the ride, or a default built from its source and start.

        The default has the local start time, so rides on the same day can be told apart.
        Without a time zone the time is UTC, and the name says so.

        Returns:
            For example ``"Zwift 2025-08-02 08:30"``, ``"Garmin indoor 2025-08-19 20:30"``
            or ``"Ride 2025-08-11 02:00 UTC"`` when the user hasn't named it.
        """
        if self.meta.name:
            return self.meta.name
        s = self.summary
        indoor = s.indoor and s.source is not Source.ZWIFT
        if s.source is Source.OTHER:
            prefix = "Indoor ride" if indoor else "Ride"
        else:
            prefix = f"{s.source.label} indoor" if indoor else s.source.label
        local = s.local_start
        when = f"{(local or s.start):%Y-%m-%d %H:%M}"
        return f"{prefix} {when}" if local else f"{prefix} {when} UTC"


class BikeKind(StrEnum):
    """What sort of bike it is."""

    ROAD = "road"
    GRAVEL = "gravel"
    TT = "tt"
    MTB = "mtb"
    TRAINER = "trainer"
    OTHER = "other"


class BikeSlot(StrEnum):
    """Which kind of ride a default bike is for."""

    ZWIFT = "zwift"
    INDOOR = "indoor"  # indoor rides not on Zwift, e.g. a Garmin on a trainer
    OUTDOOR = "outdoor"


@dataclass(frozen=True)
class Bike:
    """A bike rides can be assigned to.

    Attributes:
        id: Random UUID.
        name: Unique (ignoring case), e.g. ``"Giant Contend 1"``.
        kind: What sort of bike it is, if given.
        retired: Retired bikes keep their rides but are hidden from ``bikes list`` by default.
    """

    id: str
    name: str
    kind: BikeKind | None = None
    retired: bool = False


@dataclass(frozen=True)
class BikeDefault:
    """From a date on, rides of one kind get this bike unless one is set by hand.

    Attributes:
        slot: Which kind of ride.
        effective_from: The first day (local time) the default applies.
        bike_id: The bike, or ``None`` to stop defaulting from this date.
    """

    slot: BikeSlot
    effective_from: date
    bike_id: str | None


@dataclass(frozen=True)
class BikeTotals:
    """How much a bike has been ridden.

    Attributes:
        bike: The bike.
        rides: Number of rides.
        distance_m: Total distance in metres.
        moving_s: Total riding time in seconds.
    """

    bike: Bike
    rides: int
    distance_m: float
    moving_s: int


@dataclass(frozen=True)
class TrendRow:
    """The few figures of one ride that trends need, read in bulk without laps or curves.

    Attributes:
        id: The ride's id.
        start: Start time (UTC).
        utc_offset_s: Offset of the rider's clock from UTC, if known.
        source: Where the file came from.
        indoor: Whether it was ridden indoors.
        moving_s: Riding time in seconds.
        distance_m: Distance in metres, if known.
        ascent_m: Climbing in metres, if known.
        kj: Work in kilojoules, if the ride has power.
        np: Normalized Power, if the ride has power.
        avg_hr: Average heart rate, if the ride has heart rate.
        decoupling_pct: Aerobic decoupling, if worked out.
        best_20min_power: Best 20-minute average power, if the ride has one.
        hr_squared_s: Riding seconds times heart rate squared, summed (bpm² · s), for
            heart-rate TSS; ``None`` without heart rate.
    """

    id: str
    start: datetime
    utc_offset_s: int | None
    source: Source
    indoor: bool
    moving_s: int
    distance_m: float | None
    ascent_m: float | None
    kj: float | None
    np: float | None
    avg_hr: float | None
    decoupling_pct: float | None
    best_20min_power: float | None
    hr_squared_s: float | None = None

    @property
    def local_date(self) -> date:
        """The day of the ride in the rider's local time, or in UTC when that isn't known.

        Returns:
            The date.
        """
        offset = timedelta(seconds=self.utc_offset_s or 0)
        return (self.start + offset).date()


@dataclass(frozen=True)
class CurveBest:
    """The best effort over one duration in a period, and the ride it came from.

    Attributes:
        duration_s: The duration in seconds.
        value: The best average power or heart rate over it.
        ride_id: The ride with that best (the earliest, if several tie).
        start: That ride's start (UTC).
        rides: How many rides in the period have this duration.
    """

    duration_s: int
    value: float
    ride_id: str
    start: datetime
    rides: int


class Period(StrEnum):
    """How volume, FTP and goals are grouped: weeks from Monday, or calendar months."""

    WEEK = "week"
    MONTH = "month"


class GoalMeasure(StrEnum):
    """What a goal counts in a week or month."""

    TIME = "time"
    DISTANCE = "distance"
    CLIMBING = "climbing"
    TSS = "tss"
    RIDES = "rides"


@dataclass(frozen=True)
class Goal:
    """A target for each week or month.

    Attributes:
        period: Week or month.
        measure: What it counts.
        target: The amount to reach: seconds of moving time, metres of distance or
            climbing, TSS, or rides.
        since: The first day of the period it was set in; earlier periods aren't judged.
    """

    period: Period
    measure: GoalMeasure
    target: float
    since: date


class SortKey(StrEnum):
    """What the ride library can be sorted by."""

    START = "start"
    DURATION = "duration"
    DISTANCE = "distance"
    POWER = "power"


@dataclass(frozen=True)
class Filters:
    """Search criteria for the ride library. ``None`` means "don't filter on this".

    Attributes:
        text: Words that must each start a word in the ride's name, notes, tags, source or
            device.
        since: Only rides starting at or after this time.
        until: Only rides starting before this time.
        source: Only rides from this source.
        indoor: Only indoor (``True``) or outdoor (``False``) rides.
        min_duration_s: Only rides with at least this much moving time, in seconds.
        max_duration_s: Only rides with at most this much moving time, in seconds.
        has_power: Only rides with (``True``) or without (``False``) power data.
        tags: Only rides that have every one of these tags.
        bike_id: Only rides on this bike.
        has_bike: Only rides with (``True``) or without (``False``) a bike set.
        min_rpe: Only rides with a perceived effort of at least this.
        max_rpe: Only rides with a perceived effort of at most this.
        starts_in: Only rides whose first position is inside this box (e.g. a Zwift world).
    """

    text: str | None = None
    since: datetime | None = None
    until: datetime | None = None
    source: Source | None = None
    indoor: bool | None = None
    min_duration_s: int | None = None
    max_duration_s: int | None = None
    has_power: bool | None = None
    tags: tuple[str, ...] = ()
    bike_id: str | None = None
    has_bike: bool | None = None
    min_rpe: int | None = None
    max_rpe: int | None = None
    starts_in: Box | None = None


@dataclass(frozen=True)
class Page[T]:
    """One page of search results.

    Attributes:
        items: The results on this page, in order.
        total: How many results match in all, across every page.
        offset: How many results come before this page.
        limit: The most results a page can hold.
    """

    items: tuple[T, ...]
    total: int
    offset: int
    limit: int


@dataclass(frozen=True)
class DeletedFile:
    """The original file of a ride the user deleted, so importing it again can skip it.

    Attributes:
        sha256: The file's hash.
        name: The ride's file name, for display.
        deleted_at: When the ride was deleted (UTC).
    """

    sha256: str
    name: str
    deleted_at: datetime


class WatchOutcome(StrEnum):
    """What happened to a file found in a watched folder."""

    IMPORTED = "imported"
    DUPLICATE = "duplicate"
    SKIPPED = "skipped"
    FAILED = "failed"


@dataclass(frozen=True)
class WatchFolder:
    """A folder whose new .fit and .zip files are imported while the server runs.

    It belongs to this computer: the path means nothing elsewhere, so it's never synced.

    Attributes:
        path: The folder's absolute path.
        added_at: When it was added (UTC).
    """

    path: str
    added_at: datetime


@dataclass(frozen=True)
class WatchedFile:
    """A file found in a watched folder, and what importing it did.

    Its size and modification time say whether it has changed since: an unchanged file is
    never read again.

    Attributes:
        path: The file's absolute path.
        folder: The watched folder it was found in.
        size: Its size in bytes when imported.
        mtime_ns: Its modification time, in nanoseconds since 1970, when imported.
        outcome: Imported, a duplicate, skipped or failed (for a zip, the best of its files).
        detail: For a zip, how many files had each outcome; otherwise why it was skipped or
            failed, if it was.
        ride_id: The ride it became (for a zip, the first), or the ride it duplicates.
        seen_at: When it was imported (UTC).
    """

    path: str
    folder: str
    size: int
    mtime_ns: int
    outcome: WatchOutcome
    detail: str | None
    ride_id: str | None
    seen_at: datetime
