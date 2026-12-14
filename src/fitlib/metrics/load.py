"""Training load (IF, TSS from power or heart rate, W/kg) and the athlete's values on a date.

Also estimated FTP and threshold heart rate.

These are worked out when read rather than stored, so changing the athlete history takes
effect everywhere at once.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from fitlib.metrics.threshold import SHORT_EFFORT_S
from fitlib.models import AthleteEntry, Histogram, ThresholdEffort

# Estimated FTP: this share of the best 20-minute power in the recent past.
EFTP_FACTOR = 0.95
EFTP_LOOKBACK_DAYS = 42
# Estimated threshold heart rate: this share of the max heart rate expected at the rider's
# age, by Tanaka's formula (208 - 0.7 x age).
TANAKA_INTERCEPT = 208.0
TANAKA_SLOPE = 0.7
THRESHOLD_SHARE_OF_MAX = 0.9
# Threshold heart rate from your hard efforts, as in Joe Friel's field tests, over this many
# days up to the day.
THRESHOLD_LOOKBACK_DAYS = 90
# A 30-minute effort is all-out when its average power is at least this share of FTP.
MAX_EFFORT_SHARE = 0.90
# A 45- or 60-minute effort is hard and steady when its NP is at least this share of FTP and
# its power this even (NP / average power at most this).
STEADY_EFFORT_SHARE = 0.85
STEADY_MAX_VI = 1.05
# Safeguard: a heart rate from an effort more than this share above the threshold estimated
# from age, or at or above the max heart rate, is rejected (a strap fault, say).
MAX_ABOVE_AGE_ESTIMATE = 0.10


class TssSource(StrEnum):
    """What a ride's TSS was worked out from."""

    POWER = "power"
    HEART_RATE = "hr"


class ThresholdSource(StrEnum):
    """Where a threshold heart rate came from."""

    # Set in the athlete history.
    SET = "set"
    # From the heart rate through your hard efforts with power.
    RIDES = "rides"
    # Estimated from your age.
    AGE = "age"


@dataclass(frozen=True)
class ThresholdReading:
    """The heart rate through one hard effort, a reading of threshold heart rate.

    Attributes:
        day: The ride's local date.
        hr: The effort's heart rate (see ``ThresholdEffort.hr``).
        ride_id: The ride it's from.
        duration_s: The effort's length in seconds.
    """

    day: date
    hr: float
    ride_id: str
    duration_s: int


def is_threshold_effort(effort: ThresholdEffort, ftp: float | None) -> bool:
    """Whether an effort was hard enough for its heart rate to show threshold.

    Args:
        effort: The effort.
        ftp: The FTP on the ride's day (set or estimated), if any.

    Returns:
        For 30 minutes: average power at least ``MAX_EFFORT_SHARE`` of FTP. For longer
        efforts: NP at least ``STEADY_EFFORT_SHARE`` of FTP, with NP / average power at most
        ``STEADY_MAX_VI``. Always false without an FTP.
    """
    if not ftp:
        return False
    if effort.duration_s <= SHORT_EFFORT_S:
        return effort.avg_power >= MAX_EFFORT_SHARE * ftp
    steady = effort.avg_power > 0 and effort.np / effort.avg_power <= STEADY_MAX_VI
    return steady and effort.np >= STEADY_EFFORT_SHARE * ftp


def plausible_threshold(hr: float, age_estimate: int | None, max_hr: int | None) -> bool:
    """Whether a threshold heart rate from an effort is believable.

    Args:
        hr: The effort's heart rate.
        age_estimate: The threshold estimated from age on the day, if the year of birth is
            known.
        max_hr: The max heart rate on the day, if set.

    Returns:
        False when more than ``MAX_ABOVE_AGE_ESTIMATE`` above the age estimate, or when it
        rounds to the max heart rate or more; true otherwise (and with neither to check).
    """
    if age_estimate is not None and hr > age_estimate * (1 + MAX_ABOVE_AGE_ESTIMATE):
        return False
    return max_hr is None or round(hr) < max_hr


def threshold_reading(
    readings: Sequence[ThresholdReading],
    day: date,
    age_estimate: int | None = None,
    max_hr: int | None = None,
) -> ThresholdReading | None:
    """The reading that gives the threshold heart rate on a day.

    Readings from efforts short of all-out read low, so the highest believable one wins.

    Args:
        readings: Readings from hard efforts, oldest first by day.
        day: The day it's for.
        age_estimate: The threshold estimated from age on the day, for the safeguard.
        max_hr: The max heart rate on the day, for the safeguard.

    Returns:
        The highest plausible reading in the ``THRESHOLD_LOOKBACK_DAYS`` days up to ``day``
        (included), the latest if several tie; ``None`` if there is none.
    """
    days = [r.day for r in readings]
    lo = bisect_left(days, day - timedelta(days=THRESHOLD_LOOKBACK_DAYS - 1))
    hi = bisect_right(days, day)
    believable = [r for r in readings[lo:hi] if plausible_threshold(r.hr, age_estimate, max_hr)]
    return max(reversed(believable), key=lambda r: r.hr, default=None)


@dataclass(frozen=True)
class AthleteValues:
    """The athlete's FTP, weight, max and threshold heart rate on one day, from the history.

    Attributes:
        ftp: Watts, or ``None`` if no entry on or before the day sets it.
        weight_kg: Kilograms, or ``None`` if no entry on or before the day sets it.
        max_hr: Beats per minute, or ``None`` if no entry on or before the day sets it.
        threshold_hr: Beats per minute, or ``None`` if no entry on or before the day sets it.
    """

    ftp: int | None = None
    weight_kg: float | None = None
    max_hr: int | None = None
    threshold_hr: int | None = None


def values_on(history: Iterable[AthleteEntry], day: date) -> AthleteValues:
    """Find the FTP, weight, max and threshold heart rate in effect on a day.

    Each value comes from the latest entry on or before ``day`` that sets it, so the values
    can come from different entries.

    Args:
        history: The athlete's entries, in any order.
        day: The day in question (the rider's local date).

    Returns:
        The values in effect; any never set by then are ``None``.
    """
    ftp = weight = max_hr = threshold_hr = None
    for entry in sorted(history, key=lambda e: e.effective_from):
        if entry.effective_from > day:
            break
        ftp = entry.ftp if entry.ftp is not None else ftp
        weight = entry.weight_kg if entry.weight_kg is not None else weight
        max_hr = entry.max_hr if entry.max_hr is not None else max_hr
        threshold_hr = entry.threshold_hr if entry.threshold_hr is not None else threshold_hr
    return AthleteValues(ftp=ftp, weight_kg=weight, max_hr=max_hr, threshold_hr=threshold_hr)


def estimated_threshold_hr(birth_year: int | None, day: date) -> int | None:
    """Estimate threshold heart rate from the rider's age on a day.

    Args:
        birth_year: The year the rider was born.
        day: The day (its year gives the age).

    Returns:
        ``THRESHOLD_SHARE_OF_MAX`` of the age-predicted max heart rate (Tanaka:
        208 - 0.7 x age), in whole bpm; ``None`` without a birth year, or for a day before
        it.
    """
    if birth_year is None or day.year < birth_year:
        return None
    predicted_max = TANAKA_INTERCEPT - TANAKA_SLOPE * (day.year - birth_year)
    return round(THRESHOLD_SHARE_OF_MAX * predicted_max)


def hr_squared_seconds(histogram: Histogram) -> float | None:
    """Sum riding seconds times heart rate squared, the ride's part of heart-rate TSS.

    Args:
        histogram: Riding seconds at each whole bpm.

    Returns:
        The sum in bpm² · s, or ``None`` without heart rate.
    """
    return sum(seconds * bpm * bpm for bpm, seconds in histogram) or None


def hr_training_stress_score(
    hr_squared_s: float | None, threshold_hr: float | None
) -> float | None:
    """TSS from heart rate, for rides without power: an hour at threshold heart rate scores 100.

    Like power TSS with heart rate in place of Normalized Power: each riding second adds
    (heart rate / threshold heart rate)², so easy riding counts for little and riding above
    threshold for more.

    Args:
        hr_squared_s: The ride's riding seconds times heart rate squared, summed.
        threshold_hr: Threshold heart rate in bpm.

    Returns:
        ``Σ seconds × (HR / threshold)² / 3600 × 100``, or ``None`` if either is missing.
    """
    if not hr_squared_s or not threshold_hr:
        return None
    return hr_squared_s / (threshold_hr * threshold_hr) / 3600 * 100


def estimated_ftp(best_20min_power: float | None) -> float | None:
    """Estimate FTP from a recent best 20-minute effort.

    Args:
        best_20min_power: The best 20-minute average power in the lookback window, in watts.

    Returns:
        ``EFTP_FACTOR`` times that power, or ``None`` without one.
    """
    return EFTP_FACTOR * best_20min_power if best_20min_power else None


def intensity_factor(np: float | None, ftp: float | None) -> float | None:
    """How hard a ride was relative to threshold.

    Args:
        np: Normalized Power in watts.
        ftp: FTP in watts.

    Returns:
        NP divided by FTP (1.0 is an hour-long all-out effort), or ``None`` if either is
        missing.
    """
    if np is None or not ftp:
        return None
    return np / ftp


def training_stress_score(duration_s: int, np: float | None, ftp: float | None) -> float | None:
    """Training Stress Score: the training load of a ride; an hour at FTP scores 100.

    Args:
        duration_s: The ride's moving time in seconds.
        np: Normalized Power in watts.
        ftp: FTP in watts.

    Returns:
        ``duration × NP × IF / (FTP × 3600) × 100``, or ``None`` if NP or FTP is missing.
    """
    intensity = intensity_factor(np, ftp)
    if intensity is None or np is None or ftp is None:
        return None
    return duration_s * np * intensity / (ftp * 3600) * 100


def tss_per_hour(tss: float | None, moving_s: int) -> float | None:
    """TSS for each hour of riding: how hard a ride was, whatever its length.

    With TSS from power this is 100 × IF²; it's on the same scale for heart-rate TSS.

    Args:
        tss: The ride's TSS.
        moving_s: Its moving time in seconds.

    Returns:
        ``TSS ÷ moving hours``, or ``None`` without a TSS or moving time.
    """
    if tss is None or moving_s <= 0:
        return None
    return tss / (moving_s / 3600)


def watts_per_kg(watts: float | None, weight_kg: float | None) -> float | None:
    """Power relative to body weight.

    Args:
        watts: Any power figure.
        weight_kg: Body weight in kilograms.

    Returns:
        Watts per kilogram, or ``None`` if either is missing.
    """
    if watts is None or not weight_kg:
        return None
    return watts / weight_kg


def ride_tss(
    moving_s: int,
    np: float | None,
    ftp: float | None,
    hr_squared_s: float | None,
    threshold_hr: float | None,
) -> tuple[float | None, TssSource | None]:
    """A ride's TSS: from power when it can be, else from heart rate.

    Args:
        moving_s: Riding time in seconds.
        np: Normalized Power, if the ride has power.
        ftp: FTP in watts (set or estimated).
        hr_squared_s: Riding seconds times heart rate squared, summed, if it has heart rate.
        threshold_hr: Threshold heart rate (set or estimated).

    Returns:
        The TSS and what it came from, or ``(None, None)`` when neither works.
    """
    tss = training_stress_score(moving_s, np, ftp)
    if tss is not None:
        return tss, TssSource.POWER
    tss = hr_training_stress_score(hr_squared_s, threshold_hr)
    return (tss, TssSource.HEART_RATE) if tss is not None else (None, None)
