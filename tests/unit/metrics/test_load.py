"""IF, TSS, W/kg, estimated FTP, and the athlete's values on a date."""

from __future__ import annotations

from datetime import date

import pytest

from fitlib.metrics import load
from fitlib.models import AthleteEntry, ThresholdEffort


def test_tss_of_an_hour_at_ftp_is_100():
    """TSS is defined so an hour at FTP scores 100.

    Given: 3600 s with NP equal to FTP (250 W); then 3600 s at NP 200 W with FTP 250 W.
    Expect: IF 1.0 and TSS 100; then IF 0.80 and TSS 64.
    """
    assert load.intensity_factor(250, 250) == pytest.approx(1.0)
    assert load.training_stress_score(3600, 250, 250) == pytest.approx(100)
    assert load.intensity_factor(200, 250) == pytest.approx(0.8)
    assert load.training_stress_score(3600, 200, 250) == pytest.approx(64)


def test_tss_per_hour_is_tss_over_moving_hours():
    """TSS/hr is TSS divided by moving hours: 100 × IF² with power TSS.

    Given: TSS 64 over 3600 s (IF 0.80); TSS 48 over 2700 s; no TSS; no moving time.
    Expect: 64; 64; ``None``; ``None``.
    """
    tss = load.training_stress_score(3600, 200, 250)
    assert load.tss_per_hour(tss, 3600) == pytest.approx(100 * 0.8**2)
    assert load.tss_per_hour(48, 2700) == pytest.approx(64)
    assert load.tss_per_hour(None, 3600) is None
    assert load.tss_per_hour(50, 0) is None


def test_training_figures_need_their_inputs():
    """Without NP, FTP or weight, the figures that need them are missing.

    Given: no NP; no FTP; no weight.
    Expect: ``None`` for IF, TSS and W/kg respectively.
    """
    assert load.intensity_factor(None, 250) is None
    assert load.training_stress_score(3600, 200, None) is None
    assert load.watts_per_kg(200, None) is None
    assert load.watts_per_kg(200, 80) == pytest.approx(2.5)


def test_estimated_ftp_is_95_percent_of_best_20_minutes():
    """Estimated FTP is 95 % of the best 20-minute power.

    Given: a best 20 minutes of 228 W; then no 20-minute effort.
    Expect: 216.6 W; then ``None``.
    """
    assert load.estimated_ftp(228) == pytest.approx(216.6)
    assert load.estimated_ftp(None) is None


def test_values_on_a_date_carry_forward_separately():
    """Each value comes from the latest entry on or before the date that sets it.

    Given: 1 Jan: FTP 240, 72 kg, max HR 188; 1 Mar: FTP 250 only; 1 Jun: 70 kg only.
    Expect: 31 Dec: nothing set; 1 Jan-28 Feb: the January values; 1 Mar: FTP 250 with
    January's weight and HR; 1 Jul: FTP 250, 70 kg, max HR 188.
    """
    history = [
        AthleteEntry(date(2025, 6, 1), weight_kg=70.0),
        AthleteEntry(date(2025, 1, 1), ftp=240, weight_kg=72.0, max_hr=188),
        AthleteEntry(date(2025, 3, 1), ftp=250),
    ]

    before = load.values_on(history, date(2024, 12, 31))
    february = load.values_on(history, date(2025, 2, 28))
    march = load.values_on(history, date(2025, 3, 1))
    july = load.values_on(history, date(2025, 7, 1))

    assert before == load.AthleteValues(), "nothing was set before the first entry"
    assert february == load.AthleteValues(ftp=240, weight_kg=72.0, max_hr=188)
    assert march == load.AthleteValues(ftp=250, weight_kg=72.0, max_hr=188), (
        "a new FTP should keep the earlier weight and max HR"
    )
    assert july == load.AthleteValues(ftp=250, weight_kg=70.0, max_hr=188)


def test_threshold_hr_carries_forward_like_the_other_values():
    """Threshold heart rate is one more value that carries forward on its own.

    Given: 1 Jan: max HR 188; 1 Mar: threshold HR 165 only.
    Expect: on 1 Apr, max HR 188 and threshold HR 165.
    """
    history = [
        AthleteEntry(date(2025, 1, 1), max_hr=188),
        AthleteEntry(date(2025, 3, 1), threshold_hr=165),
    ]

    assert load.values_on(history, date(2025, 4, 1)) == load.AthleteValues(
        max_hr=188, threshold_hr=165
    )


@pytest.mark.parametrize(
    ("birth_year", "day", "expected"),
    [(1980, date(2025, 8, 2), 159), (2000, date(2025, 1, 1), 171), (1960, date(2025, 12, 31), 146)],
    ids=["45", "25", "65"],
)
def test_threshold_hr_estimated_from_age(birth_year: int, day: date, expected: int):
    """Threshold heart rate is 90 % of the age-predicted max (Tanaka: 208 - 0.7 x age).

    Given: riders aged 45, 25 and 65 (age by the day's year).
    Expect: round(0.9 x 176.5) = 159; round(0.9 x 190.5) = 171; round(0.9 x 162.5) = 146.
    """
    assert load.estimated_threshold_hr(birth_year, day) == expected


def test_threshold_hr_needs_a_birth_year_before_the_day():
    """No year of birth, or a day before it, gives no estimate.

    Given: no birth year; then a ride dated before the birth year.
    Expect: ``None`` both times.
    """
    assert load.estimated_threshold_hr(None, date(2025, 1, 1)) is None
    assert load.estimated_threshold_hr(2026, date(2025, 1, 1)) is None


def test_hr_tss_of_an_hour_at_threshold_is_100():
    """An hour at threshold heart rate scores 100, as an hour at FTP does.

    Given: 3600 s at 160 bpm with threshold 160; then 45 min at 132 bpm with threshold 165.
    Expect: 100; then 0.75 h x (132 / 165)² x 100 = 48.
    """
    hour = load.hr_squared_seconds(((160, 3600),))
    easy = load.hr_squared_seconds(((132, 2700),))

    assert load.hr_training_stress_score(hour, 160) == pytest.approx(100)
    assert load.hr_training_stress_score(easy, 165) == pytest.approx(48)


def test_hr_tss_adds_each_seconds_share():
    """Each second adds (heart rate / threshold)², so a mixed ride sums its parts.

    Given: 30 min at 150 bpm and 30 min at 180 bpm, threshold 165.
    Expect: 0.5 x (150/165)² x 100 + 0.5 x (180/165)² x 100.
    """
    mixed = load.hr_squared_seconds(((150, 1800), (180, 1800)))

    expected = 50 * (150 / 165) ** 2 + 50 * (180 / 165) ** 2
    assert load.hr_training_stress_score(mixed, 165) == pytest.approx(expected)


def test_hr_tss_needs_heart_rate_and_a_threshold():
    """Without heart rate or a threshold, there's no heart-rate TSS.

    Given: an empty histogram; then heart rate with no threshold.
    Expect: ``None`` both times.
    """
    assert load.hr_squared_seconds(()) is None
    assert load.hr_training_stress_score(None, 165) is None
    assert load.hr_training_stress_score(1_000_000.0, None) is None


@pytest.mark.parametrize(
    ("np", "ftp", "hr_squared_s", "threshold", "expected"),
    [
        (200.0, 200.0, 160 * 160 * 3600.0, 140, (100.0, load.TssSource.POWER)),
        (None, None, 160 * 160 * 3600.0, 160, (100.0, load.TssSource.HEART_RATE)),
        (200.0, None, 160 * 160 * 3600.0, 160, (100.0, load.TssSource.HEART_RATE)),
        (None, None, None, 160, (None, None)),
        (None, None, 160 * 160 * 3600.0, None, (None, None)),
    ],
    ids=["power-first", "hr-without-power", "hr-without-ftp", "no-hr", "no-threshold"],
)
def test_ride_tss_prefers_power(np, ftp, hr_squared_s, threshold, expected):
    """TSS comes from power when it can, else from heart rate.

    Given: an hour with power at FTP and heart rate above threshold; heart rate only; power
    without an FTP; neither heart rate nor a threshold.
    Expect: power TSS 100 (not heart rate's 131); heart-rate TSS 100 twice; nothing.
    """
    tss, source = load.ride_tss(3600, np, ftp, hr_squared_s, threshold)

    assert (None if tss is None else pytest.approx(tss), source) == (
        None if expected[0] is None else pytest.approx(expected[0]),
        expected[1],
    )


@pytest.mark.parametrize(
    ("duration_s", "avg_power", "np", "expected"),
    [
        (1800, 180.0, 185.0, True),
        (1800, 179.9, 200.0, False),
        (2700, 165.0, 170.0, True),
        (3600, 162.0, 169.9, False),
        (3600, 162.0, 170.1, True),
        (3600, 200.0, 210.0, True),
        (3600, 200.0, 210.1, False),
    ],
    ids=[
        "30-at-90-percent",
        "30-just-under",
        "45-steady",
        "60-np-under-85-percent",
        "60-np-at-85-percent",
        "60-vi-1.05",
        "60-vi-over-1.05",
    ],
)
def test_which_efforts_show_threshold(duration_s, avg_power, np, expected):
    """30 minutes all-out, or 45-60 minutes hard and steady, against an FTP of 200 W.

    Given: 30-minute efforts averaging 180 W (90 % of FTP) or just under, whatever their NP;
    45- and 60-minute efforts with NP either side of 170 W (85 %) and NP / average power
    either side of 1.05.
    Expect: the 30-minute effort counts from 90 % of FTP by average power; longer ones from
    85 % by NP, and only when power was even.
    """
    effort = ThresholdEffort(duration_s, avg_power, np, 150.0)

    assert load.is_threshold_effort(effort, 200.0) is expected


def test_no_effort_shows_threshold_without_an_ftp():
    """Without an FTP there's no telling how hard an effort was.

    Given: a hard 30-minute effort and no FTP.
    Expect: it doesn't count.
    """
    assert load.is_threshold_effort(ThresholdEffort(1800, 400.0, 400.0, 170.0), None) is False


def reading(day: date, hr: float, ride_id: str = "r") -> load.ThresholdReading:
    """A reading from a 30-minute effort.

    Args:
        day: The ride's date.
        hr: Its heart rate.
        ride_id: The ride's id.

    Returns:
        The reading.
    """
    return load.ThresholdReading(day, hr, ride_id, 1800)


def test_the_highest_reading_in_90_days_gives_the_threshold():
    """Efforts short of all-out read low, so the highest in the window wins.

    Given: readings of 170 on 4 May (91 days before 2 Aug), 150 on 5 May (90 days, inclusive),
    152 on 1 Aug (two rides), 151 on 2 Aug and 160 on 3 Aug.
    Expect: on 2 Aug the later of the two 152s (4 May is too old and 3 Aug is after); on
    4 May only that day's 170; before any reading, none.
    """
    readings = [
        reading(date(2025, 5, 4), 170),
        reading(date(2025, 5, 5), 150),
        reading(date(2025, 8, 1), 152, "first"),
        reading(date(2025, 8, 1), 152, "second"),
        reading(date(2025, 8, 2), 151),
        reading(date(2025, 8, 3), 160),
    ]

    chosen = load.threshold_reading(readings, date(2025, 8, 2))

    assert chosen is not None
    assert (chosen.hr, chosen.ride_id) == (152, "second")
    assert load.threshold_reading(readings, date(2025, 5, 4)) == readings[0]
    assert load.threshold_reading(readings, date(2025, 5, 3)) is None


@pytest.mark.parametrize(
    ("hr", "age_estimate", "max_hr", "expected"),
    [
        (165.0, 150, None, True),
        (165.1, 150, None, False),
        (175.4, None, 176, True),
        (175.5, None, 176, False),
        (202.0, None, None, True),
    ],
    ids=["10-percent-above-age", "more-than-10-percent", "under-max", "rounds-to-max", "no-check"],
)
def test_implausible_readings_are_rejected(hr, age_estimate, max_hr, expected):
    """A reading more than 10 % above the age estimate, or at max heart rate, is rejected.

    Given: readings against an age estimate of 150 bpm (165 is 10 % above it), against a max
    heart rate of 176, and with neither known.
    Expect: up to 165 passes, above it doesn't; 175 passes and 176 (rounded) doesn't; with
    nothing to check against, it passes.
    """
    assert load.plausible_threshold(hr, age_estimate, max_hr) is expected


def test_a_rejected_reading_leaves_the_next_highest():
    """The safeguard drops readings one by one, so a believable one can still win.

    Given: readings of 175 (a strap fault) and 152 in the window, an age estimate of 153.
    Expect: 152; with only the 175, none (so the age estimate is used).
    """
    faulty, good = reading(date(2025, 8, 1), 175), reading(date(2025, 8, 2), 152)

    assert load.threshold_reading([faulty, good], date(2025, 8, 2), 153) == good
    assert load.threshold_reading([faulty], date(2025, 8, 2), 153) is None
