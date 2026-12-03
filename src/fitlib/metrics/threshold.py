"""The best sustained efforts of a ride, measured for finding threshold heart rate.

Threshold heart rate is the heart rate held through a hard effort at threshold, as in Joe
Friel's field tests: the average over the last 20 minutes of a 30-minute all-out effort, or
over a hard, steady 45 to 60 minutes. This module measures each ride's candidates; whether
one was hard enough depends on the FTP, so ``fitlib.metrics.load`` decides that when read.
"""

from __future__ import annotations

import polars as pl

from fitlib.metrics.power import NP_WINDOW_S
from fitlib.models import ThresholdEffort

# The effort lengths measured, in seconds.
THRESHOLD_EFFORT_S: tuple[int, ...] = (1800, 2700, 3600)
# A 30-minute effort's heart rate is averaged over its last 20 minutes; the first 10 are
# heart rate still rising.
SHORT_EFFORT_S = 1800
SHORT_EFFORT_HR_FROM_S = 600
# Heart rate must be recorded for at least this share of the seconds it's averaged over.
MIN_HR_COVERAGE = 0.9


def threshold_efforts(frame: pl.DataFrame) -> tuple[ThresholdEffort, ...]:
    """Measure the best 30-, 45- and 60-minute power efforts and the heart rate through them.

    Windows are taken over the 1 Hz grid, as for best efforts, so each is continuous riding
    with power recorded throughout.

    Args:
        frame: The ride's 1 Hz frame.

    Returns:
        One effort per length the ride has a complete window for, shortest first, leaving
        out windows where heart rate was recorded for under ``MIN_HR_COVERAGE`` of the time.
        Empty without power or heart rate.
    """
    power = frame["power"].cast(pl.Float64)
    heart = frame["heart_rate"].cast(pl.Float64)
    if power.drop_nulls().is_empty() or heart.drop_nulls().is_empty():
        return ()
    heart = pl.select(pl.when(heart > 0).then(heart)).to_series()  # 0 bpm: strap lost contact
    efforts = []
    for duration in THRESHOLD_EFFORT_S:
        if duration > power.len():
            break
        rolling = power.rolling_mean(window_size=duration, min_samples=duration)
        end = rolling.arg_max()
        if end is None or rolling[end] is None:
            continue
        start = end - duration + 1
        window = power.slice(start, duration)
        hr_from = start + (SHORT_EFFORT_HR_FROM_S if duration == SHORT_EFFORT_S else 0)
        hr = heart.slice(hr_from, end + 1 - hr_from)
        if hr.count() < MIN_HR_COVERAGE * hr.len():
            continue
        smoothed = window.rolling_mean(window_size=NP_WINDOW_S).drop_nulls()
        efforts.append(
            ThresholdEffort(
                duration_s=duration,
                avg_power=float(rolling[end]),
                np=float((smoothed**4).mean() ** 0.25),  # type: ignore[operator]
                hr=float(hr.mean()),  # type: ignore[arg-type]
            )
        )
    return tuple(efforts)
