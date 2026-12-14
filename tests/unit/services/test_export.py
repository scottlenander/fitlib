"""CSV export: columns, values, the formula guard, the file's format and which rides."""

from __future__ import annotations

import csv
import io

import pytest

from fitlib.metadata import MetaEdit
from fitlib.models import Filters, SortKey, Source, Units
from fitlib.services import export, rides
from fitlib.services.errors import MissingRides
from tests.unit.conftest import ImportedLibrary

INTERVALS = "garmin_nord_intervals_5x4.fit"
INDOOR = "garmin_indoor_no_hr.fit"
ZWIFT = "2025-08-02-08-29-42.fit"
GONE = "00000000-0000-4000-8000-0000000000aa"


def as_dicts(rows: list[list[str]]) -> list[dict[str, str]]:
    """Pair each row with the header.

    Args:
        rows: The header, then the rows.

    Returns:
        One dict per ride.
    """
    header, *body = rows
    return [dict(zip(header, row, strict=True)) for row in body]


def exported(imported: ImportedLibrary, units: Units = Units.IMPERIAL, **filters) -> list[dict]:
    """Export the rides matching some filters.

    Args:
        imported: The fixture library.
        units: The units.
        **filters: ``Filters`` fields.

    Returns:
        One dict per ride, newest first.
    """
    views = export.rides_to_export(imported.stores, Filters(**filters))
    return as_dicts(list(export.export_rows(views, units)))


def test_headers_carry_the_units():
    """Each figure's header names its unit, in the units chosen.

    Given: imperial, then metric.
    Expect: mi, ft and mph; then km, m and km/h; the rest the same.
    """
    imperial = [c.header for c in export.columns(Units.IMPERIAL)]
    metric = [c.header for c in export.columns(Units.METRIC)]

    assert {"Distance (mi)", "Climbing (ft)", "Avg speed (mph)"} <= set(imperial)
    assert {"Distance (km)", "Climbing (m)", "Avg speed (km/h)"} <= set(metric)
    assert imperial[0:3] == ["Date", "Start time", "Start (UTC)"]
    assert len(imperial) == len(metric)


def test_a_rides_row(imported: ImportedLibrary):
    """A ride's row holds its figures as plain numbers, on the rider's clock.

    Given: the 5 Aug intervals ride (19:00 CEST, an hour at 187 W, no FTP set).
    Expect: its date and local time, UTC start, name, device, h:mm:ss times, distance,
    power figures, TSS (and TSS/hr) from power with the estimated FTP, heart rate and file.
    """
    row = next(r for r in exported(imported) if r["File"] == INTERVALS)

    expected = {
        "Date": "2025-08-05",
        "Start time": "19:00",
        "Start (UTC)": "2025-08-05T17:00:00Z",
        "Name": "Garmin 2025-08-05 19:00",
        "Source": "Garmin",
        "Zwift world": "",
        "Indoor": "no",
        "Device": "Garmin Edge 540",
        "Moving time": "1:00:00",
        "Distance (mi)": "19.9",
        "Avg power (W)": "187",
        "Max power (W)": "300",
        "NP (W)": "230",
        "IF": "1.06",
        "TSS": "113",
        "TSS from": "power",
        "TSS/hr": "113",
        "FTP (W)": "217",
        "FTP estimated": "yes",
        "Avg HR (bpm)": "137",
    }
    assert {k: row[k] for k in expected} == expected
    assert row["Ride id"] == imported.ride(INTERVALS).id


def test_metric_and_missing_values(imported: ImportedLibrary):
    """Metric units change the figures; missing values are empty cells.

    Given: the indoor ride (no heart rate), in metric; the Zwift ride.
    Expect: distance in km; empty heart rate and decoupling; the Zwift ride's world.
    """
    rows = exported(imported, Units.METRIC)
    indoor = next(r for r in rows if r["File"] == INDOOR)
    zwift = next(r for r in rows if r["File"] == ZWIFT)

    assert indoor["Distance (km)"] == "16.97"
    assert (indoor["Avg HR (bpm)"], indoor["Decoupling (%)"]) == ("", "")
    assert indoor["Indoor"] == "yes"
    assert zwift["Zwift world"] == "Watopia"


def test_your_details_and_the_formula_guard(imported: ImportedLibrary):
    """Tags are joined, and typed text that looks like a formula can't run as one.

    Given: the intervals ride named "=HYPERLINK(1)", with notes "+1 hard", tags "hills" and
    "z2", and effort 7.
    Expect: the name and notes start with a quote; tags joined with "; "; effort 7; numbers
    (a negative one too) untouched.
    """
    ride = imported.ride(INTERVALS)
    rides.edit_ride(
        imported.stores,
        ride.id,
        MetaEdit(name="=HYPERLINK(1)", notes="+1 hard", add_tags=("hills", "z2"), rpe=7),
    )

    row = next(r for r in exported(imported) if r["File"] == INTERVALS)

    assert row["Name"] == "'=HYPERLINK(1)"
    assert row["Notes"] == "'+1 hard"
    assert row["Tags"] == "hills; z2"
    assert row["Effort (RPE)"] == "7"


@pytest.mark.parametrize(
    ("text", "kept"),
    [
        ("=SUM(1)", "'=SUM(1)"),
        ("+1", "'+1"),
        ("-x", "'-x"),
        ("@x", "'@x"),
        ("\tx", "'\tx"),
        ("\rx", "'\rx"),
        ("Hills, 2x20", "Hills, 2x20"),
    ],
)
def test_guard(text: str, kept: str):
    """Text starting like a formula gets a leading quote; other text is left alone.

    Given: a cell's text.
    Expect: a quote before =, +, -, @, tab or CR at the start.
    """
    assert export.guard(text) == kept


def test_file_format(imported: ImportedLibrary):
    """The file is UTF-8 with a byte-order mark, CRLF line ends, and reads back the same.

    Given: every fixture ride written to a string.
    Expect: the BOM first, CRLF ends, the count returned, and the same rows read back.
    """
    rows = list(
        export.export_rows(export.rides_to_export(imported.stores, Filters()), Units.METRIC)
    )
    out = io.StringIO(newline="")

    written = export.write_csv(rows, out)

    text = out.getvalue()
    assert text.startswith("﻿Date,Start time,")
    assert text.count("\r\n") == len(rows)
    assert written == len(rows) - 1
    assert list(csv.reader(io.StringIO(text.removeprefix("﻿"), newline=""))) == rows


def test_every_page_is_read_in_the_lists_order(
    imported: ImportedLibrary, monkeypatch: pytest.MonkeyPatch
):
    """A whole list is exported, however many pages, in the list's order.

    Given: the page size lowered to 2; all rides by distance, longest first; Garmin rides only.
    Expect: the same rides in the same order as the list shows; only Garmin rides with the filter.
    """
    monkeypatch.setattr(export, "PAGE_SIZE", 2)
    listed = rides.list_rides(imported.stores, Filters(), sort=SortKey.DISTANCE, limit=100)

    views = list(export.rides_to_export(imported.stores, Filters(), sort=SortKey.DISTANCE))
    garmin = list(export.rides_to_export(imported.stores, Filters(source=Source.GARMIN)))

    assert [v.ride.id for v in views] == [v.ride.id for v in listed.views]
    assert len(views) > 2
    assert garmin and all(v.ride.summary.source is Source.GARMIN for v in garmin)


def test_a_selection_in_order_once_each(imported: ImportedLibrary):
    """Selected rides are exported in the order picked, each once; unknown ones refuse it.

    Given: the indoor, intervals and indoor rides again; then one unknown id among them.
    Expect: indoor then intervals; then ``MissingRides`` naming the unknown id.
    """
    indoor, intervals = imported.ride(INDOOR).id, imported.ride(INTERVALS).id

    views = export.selected_rides(imported.stores, [indoor, intervals, indoor])

    assert [v.ride.id for v in views] == [indoor, intervals]
    with pytest.raises(MissingRides) as caught:
        export.selected_rides(imported.stores, [indoor, GONE])
    assert caught.value.refs == [GONE]


def test_an_empty_export_is_just_the_header(imported: ImportedLibrary):
    """No matching rides give a file with only the header.

    Given: a search matching nothing.
    Expect: no rows; writing it reports 0.
    """
    views = export.rides_to_export(imported.stores, Filters(text="no such ride anywhere"))
    rows = list(export.export_rows(views, Units.METRIC))

    assert len(rows) == 1
    assert export.write_csv(rows, io.StringIO(newline="")) == 0
