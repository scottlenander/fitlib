"""Exporting rides as CSV, one row per ride, to open in a spreadsheet.

Figures are in the display units, with the unit in each header, and plain numbers in the
cells so a spreadsheet can add them up. Durations are ``h:mm:ss``, which Excel and Numbers
read as times. Missing values are empty cells.

Text that came from a person or a file (names, notes, tags, bike names, devices) could start
with ``=`` and be run as a formula when the file is opened, so such cells get a leading
``'`` (the usual guard against CSV formula injection).
"""

from __future__ import annotations

import csv
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import TextIO

from fitlib.metadata import MAX_BULK_RIDES
from fitlib.models import Filters, SortKey, Units
from fitlib.services.context import RideContext, RideView
from fitlib.services.rides import find_rides, in_world
from fitlib.store.factory import Stores

__all__ = [
    "MAX_SELECTED",
    "columns",
    "export_rows",
    "rides_to_export",
    "selected_rides",
    "write_csv",
]

# The most rides exported from a selection at once (as for bulk edits).
MAX_SELECTED = MAX_BULK_RIDES
# Rides read from the catalog at a time while exporting a whole list.
PAGE_SIZE = 500
# Text cells starting with these could run as a formula in a spreadsheet.
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
_BOM = "﻿"

_METRES_PER_MILE = 1609.344
_FEET_PER_METRE = 3.28084
_SOURCES = {"zwift": "Zwift", "garmin": "Garmin", "other": "Other"}

Cell = str | int | float | None


@dataclass(frozen=True)
class Column:
    """One column of the export.

    Attributes:
        header: The header, with its unit, e.g. ``"Distance (mi)"``.
        value: Picks the cell from a ride.
        text: Whether the cell holds text a person or a file gave (guarded against formulas).
    """

    header: str
    value: Callable[[RideView], Cell]
    text: bool = False


def _round(value: float | None, digits: int) -> float | int | None:
    if value is None:
        return None
    rounded = round(value, digits)
    return int(rounded) if digits == 0 else rounded


def _clock(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    total = round(seconds)
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}"


def _tss_from(view: RideView) -> str | None:
    source = view.figures.tss_source
    if source is None:
        return None
    return "heart rate" if source.value == "hr" else "power"


def columns(units: Units) -> list[Column]:
    """List the export's columns, in order, for a choice of units.

    Args:
        units: Imperial (mi, mph, ft) or metric (km, km/h, m).

    Returns:
        The columns.
    """
    imperial = units is Units.IMPERIAL
    dist, speed, height = ("mi", "mph", "ft") if imperial else ("km", "km/h", "m")
    per_dist = _METRES_PER_MILE if imperial else 1000.0
    per_speed = 3600 / _METRES_PER_MILE if imperial else 3.6
    per_height = _FEET_PER_METRE if imperial else 1.0

    def scaled(get: Callable[[RideView], float | None], factor: float, digits: int):
        def value(v: RideView) -> Cell:
            raw = get(v)
            return None if raw is None else _round(raw * factor, digits)

        return value

    def local(v: RideView):
        s = v.ride.summary
        return s.local_start or s.start

    return [
        Column("Date", lambda v: f"{local(v):%Y-%m-%d}"),
        Column("Start time", lambda v: f"{local(v):%H:%M}"),
        Column("Start (UTC)", lambda v: v.ride.summary.start.strftime("%Y-%m-%dT%H:%M:%SZ")),
        Column("Name", lambda v: v.ride.display_name, text=True),
        Column("Source", lambda v: _SOURCES.get(v.ride.summary.source.value, "Other")),
        Column("Zwift world", lambda v: v.world),
        Column("Indoor", lambda v: "yes" if v.ride.summary.indoor else "no"),
        Column("Device", lambda v: v.ride.summary.device, text=True),
        Column("Moving time", lambda v: _clock(v.ride.summary.moving_s)),
        Column("Elapsed time", lambda v: _clock(v.ride.summary.elapsed_s)),
        Column(f"Distance ({dist})", scaled(lambda v: v.ride.summary.distance_m, 1 / per_dist, 2)),
        Column(f"Climbing ({height})", scaled(lambda v: v.ride.summary.ascent_m, per_height, 0)),
        Column(
            f"Avg speed ({speed})", scaled(lambda v: v.ride.summary.avg_speed_mps, per_speed, 1)
        ),
        Column(
            f"Max speed ({speed})", scaled(lambda v: v.ride.summary.max_speed_mps, per_speed, 1)
        ),
        Column("Avg power (W)", lambda v: _round(v.ride.summary.avg_power, 0)),
        Column("Max power (W)", lambda v: v.ride.summary.max_power),
        Column("NP (W)", lambda v: _round(v.ride.summary.np, 0)),
        Column("IF", lambda v: _round(v.figures.intensity_factor, 2)),
        Column("TSS", lambda v: _round(v.figures.tss, 0)),
        Column("TSS from", _tss_from),
        Column("TSS/hr", lambda v: _round(v.figures.tss_per_hour, 0)),
        Column("FTP (W)", lambda v: _round(v.figures.ftp, 0)),
        Column(
            "FTP estimated",
            lambda v: (
                None if v.figures.ftp is None else ("yes" if v.figures.ftp_estimated else "no")
            ),
        ),
        Column("W/kg", lambda v: _round(v.figures.watts_per_kg, 2)),
        Column("Work (kJ)", lambda v: _round(v.ride.summary.kj, 0)),
        Column("VI", lambda v: _round(v.ride.summary.vi, 2)),
        Column("Avg HR (bpm)", lambda v: _round(v.ride.summary.avg_hr, 0)),
        Column("Max HR (bpm)", lambda v: v.ride.summary.max_hr),
        Column("Avg cadence (rpm)", lambda v: _round(v.ride.summary.avg_cadence, 0)),
        Column("Decoupling (%)", lambda v: _round(v.ride.summary.decoupling_pct, 1)),
        Column("Bike", lambda v: v.bike.name if v.bike else None, text=True),
        Column("Tags", lambda v: "; ".join(v.ride.meta.tags) or None, text=True),
        Column("Effort (RPE)", lambda v: v.ride.meta.rpe),
        Column("Notes", lambda v: v.ride.meta.notes, text=True),
        Column("Ride id", lambda v: v.ride.id),
        Column("File", lambda v: v.ride.source_name, text=True),
    ]


def guard(text: str) -> str:
    """Keep a text cell from running as a formula when the file is opened.

    Args:
        text: A cell's text.

    Returns:
        The text, with a leading ``'`` if it starts like a formula.
    """
    return f"'{text}" if text.startswith(_FORMULA_STARTS) else text


def export_rows(views: Iterable[RideView], units: Units) -> Iterator[list[str]]:
    """Turn rides into CSV rows, the header first.

    Args:
        views: The rides, with their figures and bikes.
        units: The units for distances, speeds and heights.

    Yields:
        The header row, then one row per ride, every cell as text (empty when missing).
    """
    chosen = columns(units)
    yield [c.header for c in chosen]
    for view in views:
        row = []
        for column in chosen:
            value = column.value(view)
            cell = "" if value is None else str(value)
            row.append(guard(cell) if column.text else cell)
        yield row


def write_csv(rows: Iterable[Sequence[str]], out: TextIO) -> int:
    """Write rows as CSV for spreadsheets: UTF-8 with a byte-order mark, CRLF line ends.

    Args:
        rows: The header and the rows.
        out: Where to write; opened as text with ``newline=""``.

    Returns:
        How many rows were written after the header.
    """
    out.write(_BOM)
    writer = csv.writer(out, lineterminator="\r\n")
    count = -1
    for row in rows:
        writer.writerow(row)
        count += 1
    return max(count, 0)


def rides_to_export(
    stores: Stores,
    filters: Filters,
    world: str | None = None,
    sort: SortKey = SortKey.START,
    descending: bool = True,
) -> Iterator[RideView]:
    """Every ride matching the filters, in the list's order, read a page at a time.

    Args:
        stores: The library's stores.
        filters: What the rides must match.
        world: Only Zwift rides in this world (by short name).
        sort: What to sort by.
        descending: Largest or newest first.

    Yields:
        Each ride with its figures and bike.

    Raises:
        UnknownWorld: ``world`` isn't a Zwift world.
        WorldNeedsZwift: ``world`` with a source other than Zwift.
    """
    if world:
        filters = in_world(filters, world)
    catalog = stores.catalog
    context = RideContext.load(catalog)
    offset = 0
    while True:
        page = catalog.search(
            filters, sort=sort, descending=descending, offset=offset, limit=PAGE_SIZE
        )
        yield from context.views(page.items)
        offset += len(page.items)
        if not page.items or offset >= page.total:
            return


def selected_rides(stores: Stores, refs: Sequence[str]) -> list[RideView]:
    """The rides picked in the library, in the order picked, each once.

    Args:
        stores: The library's stores.
        refs: The rides' ids or unique prefixes.

    Returns:
        Each ride with its figures and bike.

    Raises:
        MissingRides: Some of the rides aren't in the library; nothing is exported.
    """
    catalog = stores.catalog
    rides = find_rides(catalog, refs)
    unique = list({r.id: r for r in rides}.values())
    return RideContext.load(catalog).views(unique)
