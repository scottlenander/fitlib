"""Printing rides and import reports for the command line."""

from __future__ import annotations

from collections.abc import Iterable

from rich.table import Table

from fitlib import display
from fitlib.analysis.training import Training
from fitlib.cli.common import SHOWN_EFFORTS, out
from fitlib.metrics import zones
from fitlib.metrics.curves import best_at
from fitlib.metrics.load import TssSource
from fitlib.models import (
    Ride,
    Units,
)
from fitlib.services.context import RideView
from fitlib.services.importing import ImportReport
from fitlib.services.records import NewRecords, Record, RecordKind, RideRecords


def print_report(report: ImportReport) -> None:
    """Print the counts from an import, then the skipped, failed and deleted files.

    Args:
        report: The import's outcome.
    """
    deleted = f", deleted before {len(report.deleted)}" if report.deleted else ""
    out.print(
        f"Imported {len(report.imported)}, already in library {len(report.duplicates)}, "
        f"skipped {len(report.skipped)}, failed {len(report.failed)}{deleted}."
    )
    groups = (
        ("Skipped", report.skipped),
        ("Failed", report.failed),
        ("Deleted before (--include-deleted brings them back)", report.deleted),
    )
    for title, rows in groups:
        if rows:
            table = Table(title=title, title_justify="left", show_header=False, box=None)
            for name, reason in rows:
                table.add_row(name, reason)
            out.print(table)


def print_ride(view: RideView, units: Units, default_zone: str | None = None) -> None:
    """Print a ride: name, when and where, main figures, training, zones, efforts and laps.

    Args:
        view: The ride with its training figures, bike and Zwift world.
        units: Units for distance, speed and height.
        default_zone: The library's default time zone, for saying where the time came from.
    """
    ride, figures, bike = view.ride, view.figures, view.bike
    r = ride.summary
    out.print(f"[bold]{ride.display_name}[/bold]  ({ride.short_id})")
    where = "indoor" if r.indoor else "outdoor"
    world_part = f" · {view.world}" if view.world else ""
    out.print(f"{display.start_time(r)} · {r.device or r.source.label}{world_part} · {where}")
    out.print(f"[dim]{display.time_zone_note(r, default_zone)}[/dim]")
    extras = []
    if bike is not None:
        extras.append(f"Bike: {bike.name}" + (" (default)" if ride.meta.bike_from_default else ""))
    if ride.meta.rpe is not None:
        extras.append(f"Effort: {ride.meta.rpe}/10")
    if extras:
        out.print(" · ".join(extras))
    out.print()

    avg_speed, max_speed = (
        display.speed(r.avg_speed_mps, units),
        display.speed(r.max_speed_mps, units),
    )
    facts = Table(show_header=False, box=None)
    facts.add_row("Riding time", display.duration(r.moving_s))
    facts.add_row("Elapsed time", display.duration(r.elapsed_s))
    facts.add_row("Distance", display.distance(r.distance_m, units))
    facts.add_row("Climbing", display.elevation(r.ascent_m, units))
    facts.add_row("Speed", f"{avg_speed} avg, {max_speed} max")
    facts.add_row("Power", f"{display.watts(r.avg_power)} avg, {display.watts(r.max_power)} max")
    facts.add_row("Heart rate", f"{display.bpm(r.avg_hr)} avg, {display.bpm(r.max_hr)} max")
    facts.add_row("Cadence", display.rpm(r.avg_cadence))
    out.print(facts)

    if r.has_power:
        print_training(ride, figures)
    elif figures.tss is not None:
        print_hr_training(figures)
    print_zones(figures)
    print_efforts(ride)
    print_laps(ride, units)

    if ride.meta.notes:
        out.print(f"\nNotes: {ride.meta.notes}")
    if ride.meta.tags:
        out.print(f"Tags: {', '.join(ride.meta.tags)}")
    out.print(f"\n[dim]Imported from {ride.source_name}[/dim]")


def section(title: str) -> None:
    """Print a blank line and a section title, on its own line so it never wraps into a table.

    Args:
        title: The section's title.
    """
    out.print()
    out.print(f"[bold]{title}[/bold]")


def tss_text(figures: Training) -> str:
    """Show a ride's TSS, marked " HR" when from heart rate and "*" when estimated.

    Args:
        figures: The ride's training figures.

    Returns:
        E.g. "112*" (estimated FTP), "48 HR", "52 HR*" (threshold from your rides or age).
    """
    if figures.tss is None:
        return display.tss(None)
    from_hr = figures.tss_source is TssSource.HEART_RATE
    estimated = figures.threshold_hr_estimated if from_hr else figures.ftp_estimated
    return display.tss(figures.tss) + (" HR" if from_hr else "") + ("*" if estimated else "")


def print_tss_notes(figures: Iterable[Training]) -> None:
    """Explain the marks ``tss_text`` used, if any were.

    Args:
        figures: The training figures of the rides shown.
    """
    shown = [f for f in figures if f.tss is not None]
    by_hr = [f for f in shown if f.tss_source is TssSource.HEART_RATE]
    if any(f.ftp_estimated for f in shown if f not in by_hr):
        out.print("* TSS from an estimated FTP (no FTP set for that date).")
    if by_hr:
        estimated = (
            " (* threshold heart rate not set: from your rides or your age)"
            if any(f.threshold_hr_estimated for f in by_hr)
            else ""
        )
        out.print(f"HR: TSS from heart rate, as the ride has no power{estimated}.")


def print_training(ride: Ride, figures: Training) -> None:
    """Print the Training block: NP, IF, TSS, VI, work, W/kg and decoupling.

    Args:
        ride: The ride.
        figures: Its FTP-based figures.
    """
    r = ride.summary
    if figures.ftp is None:
        ftp_note = "no FTP set or estimable"
    elif figures.ftp_estimated:
        ftp_note = f"estimated FTP {display.watts(figures.ftp)}"
    else:
        ftp_note = f"FTP {display.watts(figures.ftp)}"
    table = Table(show_header=False, box=None)
    table.add_row("Normalized Power", display.watts(r.np))
    table.add_row("Intensity Factor", display.ratio(figures.intensity_factor))
    table.add_row("TSS", display.tss(figures.tss))
    if figures.tss_source is TssSource.HEART_RATE:
        source = display.threshold_source(figures.threshold_hr_source)
        table.add_row("", f"from heart rate: threshold {display.bpm(figures.threshold_hr)}{source}")
    table.add_row("TSS/hr", display.tss(figures.tss_per_hour))
    table.add_row("Variability Index", display.ratio(r.vi))
    table.add_row("Work", display.kilojoules(r.kj))
    if figures.weight_kg is not None:
        table.add_row(
            "W/kg",
            f"{display.watts_per_kg(figures.watts_per_kg)} avg, "
            f"{display.watts_per_kg(figures.np_per_kg)} NP",
        )
    table.add_row("Decoupling", display.signed_percent(r.decoupling_pct))
    section(f"Training ({ftp_note})")
    out.print(table)


def print_hr_training(figures: Training) -> None:
    """Print the Training block of a ride without power: its TSS from heart rate.

    Args:
        figures: Its training figures (with a heart-rate TSS).
    """
    source = display.threshold_source(figures.threshold_hr_source)
    table = Table(show_header=False, box=None)
    table.add_row("TSS", display.tss(figures.tss))
    table.add_row("TSS/hr", display.tss(figures.tss_per_hour))
    table.add_row("Threshold heart rate", f"{display.bpm(figures.threshold_hr)}{source}")
    section("Training (from heart rate, no power)")
    out.print(table)


def print_zones(figures: Training) -> None:
    """Print time in each power and heart-rate zone, when they can be worked out.

    Args:
        figures: The ride's FTP-based figures.
    """
    for title, seconds, names in (
        ("Power zones", figures.power_zones, zones.POWER_ZONE_NAMES),
        ("Heart-rate zones", figures.hr_zones, zones.HR_ZONE_NAMES),
    ):
        if seconds is None:
            continue
        total = sum(seconds) or 1
        table = Table("Zone", "", "Time", "Share", box=None)
        for index, (name, secs) in enumerate(zip(names, seconds, strict=True), start=1):
            table.add_row(f"Z{index}", name, display.duration(secs), f"{secs / total:.0%}")
        section(title)
        out.print(table)


def print_efforts(ride: Ride) -> None:
    """Print the best power and heart rate over a few key durations.

    Args:
        ride: The ride.
    """
    r = ride.summary
    if not r.power_curve and not r.hr_curve:
        return
    table = Table("Best", "Power", "HR", box=None)
    for label, seconds in SHOWN_EFFORTS:
        power, hr = best_at(r.power_curve, seconds), best_at(r.hr_curve, seconds)
        if power is not None or hr is not None:
            table.add_row(label, display.watts(power), display.bpm(hr))
    section("Best efforts")
    out.print(table)


def print_laps(ride: Ride, units: Units) -> None:
    """Print the laps table for rides with more than one lap.

    Args:
        ride: The ride.
        units: Units for distance.
    """
    if len(ride.summary.laps) <= 1:
        return
    laps = Table("Lap", "Time", "Distance", "Power", "HR")
    for lap in ride.summary.laps:
        laps.add_row(
            str(lap.index + 1),
            display.duration(lap.elapsed_s),
            display.distance(lap.distance_m, units),
            display.watts(lap.avg_power),
            display.bpm(lap.avg_hr),
        )
    section("Laps")
    out.print(laps)


def _value(value: float, kind: RecordKind, units: Units) -> str:
    match kind:
        case RecordKind.POWER:
            return display.watts(value)
        case RecordKind.DISTANCE:
            return display.distance(value, units)
        case RecordKind.ROUTE_SPEED:
            return display.speed(value, units)


def _power_label(record: Record) -> str:
    label = dict((s, label) for label, s in SHOWN_EFFORTS).get(record.duration_s or 0)
    return f"{label} power"


def _short(record: Record) -> str:
    match record.kind:
        case RecordKind.POWER:
            return _power_label(record)
        case RecordKind.DISTANCE:
            return "longest ride"
        case RecordKind.ROUTE_SPEED:
            return "fastest on its route"


def record_title(record: Record) -> str:
    """Name a record, saying whether it's the best now or was the best then.

    Args:
        record: The record.

    Returns:
        For example ``"Best ever 5 min power"`` or ``"Longest ride at the time"``.
    """
    match record.kind, record.best_ever:
        case RecordKind.POWER, True:
            return f"Best ever {_power_label(record)}"
        case RecordKind.POWER, False:
            return f"Best {_power_label(record)} at the time"
        case RecordKind.DISTANCE, True:
            return "Longest ride ever"
        case RecordKind.DISTANCE, False:
            return "Longest ride at the time"
        case RecordKind.ROUTE_SPEED, True:
            return f"Fastest of {record.rides} rides on this route"
        case _:
            return "Fastest on this route at the time"


def record_line(record: Record, rides: dict[str, Ride], units: Units) -> str:
    """Describe a record in a sentence.

    Args:
        record: The record.
        rides: The rides it mentions, by id, for their dates.
        units: Units for distance and speed.

    Returns:
        For example ``"Best ever 5 min power: 312 W, up from 305 W (2025-08-12)"``.
    """
    line = f"{record_title(record)}: {_value(record.value, record.kind, units)}"
    if record.beaten_by is not None:
        beaten = rides[record.beaten_by.ride_id]
        then = _value(record.beaten_by.value, record.kind, units)
        return f"{line}; since beaten by {then} ({display.date(beaten.summary.start)})"
    if record.previous is not None:
        before = rides[record.previous.ride_id]
        then = _value(record.previous.value, record.kind, units)
        return f"{line}, up from {then} ({display.date(before.summary.start)})"
    return line


def print_records(found: RideRecords, units: Units) -> None:
    """Print the records a ride holds, if any.

    Args:
        found: The ride's records.
        units: Units for distance and speed.
    """
    if not found.records:
        return
    section("Records")
    for record in found.records:
        out.print(record_line(record, found.rides, units))


def print_new_records(found: NewRecords, units: Units) -> None:
    """Print the library bests rides just imported hold, if any.

    Args:
        found: The new bests.
        units: Units for distance and speed.
    """
    if not found.records:
        return
    section("New bests in the library")
    for ride_id, records in found.records.items():
        bests = ", ".join(f"{_short(r)} {_value(r.value, r.kind, units)}" for r in records)
        out.print(f"{found.rides[ride_id].display_name}: {bests}")
    if not found.routes_checked:
        out.print("[dim]Routes weren't checked for so many rides; see each ride's page.[/dim]")
