"""Threshold efforts: the best 30-, 45- and 60-minute power and the heart rate through them."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import polars as pl
import pytest

from fitlib.ingest.normalize import to_frame
from fitlib.metrics.threshold import threshold_efforts

START = datetime(2025, 8, 2, 6, 30, tzinfo=UTC)


Second = tuple[int | None, int | None] | None


def frame(seconds: list[Second]) -> pl.DataFrame:
    """Build a 1 Hz frame from (power, heart rate) per second.

    Args:
        seconds: Watts and bpm for each second (``None`` for a channel not recorded), or
            ``None`` for a second with no record at all (a pause).

    Returns:
        The frame.
    """
    return to_frame(
        [
            {"timestamp": START + timedelta(seconds=i), "power": s[0], "heart_rate": s[1]}
            for i, s in enumerate(seconds)
            if s is not None
        ]
    )


def block(minutes: float, power: int | None, hr: int | None) -> list[Second]:
    """A stretch of steady riding.

    Args:
        minutes: How long.
        power: Watts throughout.
        hr: Heart rate throughout.

    Returns:
        One (power, heart rate) per second.
    """
    return [(power, hr)] * round(minutes * 60)


def test_a_30_minute_effort_takes_heart_rate_from_its_last_20_minutes():
    """The 30-minute effort is the field test: heart rate over its last 20 minutes.

    Given: 10 min easy, then 30 min hard with heart rate 150 for 10 min and 160 for 20 min,
    then 10 min easy (50 min in all).
    Expect: one 30-minute and one 45-minute effort, no 60-minute one; the 30-minute effort is
    the hard block at 250 W with heart rate 160; its NP is 250 W as power is steady.
    """
    seconds = block(10, 100, 110) + block(10, 250, 150) + block(20, 250, 160) + block(10, 100, 120)

    efforts = threshold_efforts(frame(seconds))

    assert [e.duration_s for e in efforts] == [1800, 2700]
    thirty = efforts[0]
    assert thirty.avg_power == pytest.approx(250)
    assert thirty.np == pytest.approx(250)
    assert thirty.hr == pytest.approx(160), "should leave out the first 10 minutes"


def test_longer_efforts_average_heart_rate_over_the_whole_window():
    """45- and 60-minute efforts use the heart rate across the whole effort.

    Given: an hour alternating 200 W and 260 W each minute, heart rate 150 for the first half
    and 156 for the second.
    Expect: the 60-minute effort averages 230 W with heart rate 153, and NP above the average
    as power varied.
    """
    seconds = []
    for minute in range(60):
        seconds += block(1, 200 if minute % 2 == 0 else 260, 150 if minute < 30 else 156)

    sixty = threshold_efforts(frame(seconds))[-1]

    assert sixty.duration_s == 3600
    assert sixty.avg_power == pytest.approx(230)
    assert sixty.hr == pytest.approx(153)
    assert sixty.np > sixty.avg_power, "should weight the harder minutes more"


def test_heart_rate_must_cover_the_window():
    """An effort counts only if heart rate was recorded for at least 90 % of it.

    Given: 30 min at 250 W where the strap reads 0 for 3 minutes of the last 20 (85 %
    covered), and the same ride with 1 minute at 0 (95 % covered).
    Expect: no effort for the first; the second's heart rate leaves out the 0s.
    """
    gappy = block(10, 250, 150) + block(14, 250, 160) + block(3, 250, 0) + block(3, 250, 160)
    nearly = block(10, 250, 150) + block(18, 250, 160) + block(1, 250, 0) + block(1, 250, 160)

    assert threshold_efforts(frame(gappy)) == ()
    assert threshold_efforts(frame(nearly))[0].hr == pytest.approx(160)


@pytest.mark.parametrize(
    "seconds",
    [
        pytest.param(block(29, 250, 160), id="under-30-min"),
        pytest.param(block(40, None, 160), id="no-power"),
        pytest.param(block(40, 250, None), id="no-heart-rate"),
    ],
)
def test_rides_without_an_effort(seconds):
    """Rides too short, or without power or heart rate, have no threshold efforts.

    Given: 29 minutes of riding, or 40 minutes without power or without heart rate.
    Expect: no efforts.
    """
    assert threshold_efforts(frame(seconds)) == ()


def test_a_pause_breaks_the_window():
    """Efforts are continuous riding: a window can't cross a gap with no power.

    Given: 20 min hard, a 5-minute pause with no records, then 20 min hard.
    Expect: no 30-minute effort, as no 30 minutes are continuous.
    """
    seconds: list[Second] = block(20, 250, 160) + [None] * 300 + block(20, 250, 160)

    assert threshold_efforts(frame(seconds)) == ()
