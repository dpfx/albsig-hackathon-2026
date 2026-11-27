"""Lage, Streuung und Zeitreihen von Prozesswerten (Lernleitfaden Abschnitte 05-06)."""

from datetime import date, datetime

import pytest

from app.services.timeseries import bucket_stats, descriptive_stats, process_values


def test_descriptive_stats_without_outlier():
    # Lernleitfaden, Abschnitt 05: 98, 99, 100, 101, 102 Nm -> Mittelwert und Median 100 Nm.
    # s = 1,58 Nm passt zum Chart "A - geringe Streuung".
    stats = descriptive_stats([98, 99, 100, 101, 102])

    assert stats.n == 5
    assert stats.mean == 100
    assert stats.median == 100
    assert stats.stddev == pytest.approx(1.5811, abs=1e-4)


def test_descriptive_stats_with_outlier_affects_mean_more_than_median():
    # Lernleitfaden, Abschnitt 05: zusätzlicher Wert 150 Nm -> Mittelwert 108,33 Nm, Median 100,5 Nm.
    stats = descriptive_stats([98, 99, 100, 101, 102, 150])

    assert stats.n == 6
    assert stats.mean == pytest.approx(108.3333, abs=1e-4)
    assert stats.median == 100.5
    assert stats.stddev == pytest.approx(20.4613, abs=1e-4)


def test_descriptive_stats_of_single_value_has_no_stddev():
    # Stichproben-Standardabweichung teilt durch n-1: bei n=1 undefiniert, nicht 0.
    stats = descriptive_stats([100])

    assert stats.n == 1
    assert stats.mean == 100
    assert stats.stddev is None


def test_descriptive_stats_of_no_values_is_undefined():
    stats = descriptive_stats([])

    assert stats.n == 0
    assert stats.mean is None
    assert stats.median is None
    assert stats.stddev is None


def test_process_values_use_only_first_attempts_the_plc_reported_as_ok():
    # Eindeutige Versuchsauswahl (Lernleitfaden Abschnitt 05): nur Erstversuche (Status 10).
    # Nur plc_status I (OK) ist eine bestätigte Messung. N (NIO) trägt oft Platzhalter wie 999,99°
    # (B11); V/X/M (nicht übertragen, nicht benutzt, manuell) sind keine bestätigten Messwerte.
    # Diese Fälle zählen trotzdem als NOK, nur ihre Zahlen fließen nicht in Mittelwert/Streuung.
    rows = [
        {"status": "10", "plc_status": "I", "angle_actual_deg": 45.0},
        {"status": "10", "plc_status": "N", "angle_actual_deg": 999.99},
        {"status": "10", "plc_status": "V", "angle_actual_deg": 0.0},
        {"status": "10", "plc_status": "M", "angle_actual_deg": 50.0},
        {"status": "00", "plc_status": "I", "angle_actual_deg": 47.0},
    ]

    assert process_values(rows, "angle_actual_deg") == [45.0]


def test_bucket_stats_per_day():
    points = [
        (datetime(2026, 8, 3, 10, 0), 1.0),
        (datetime(2026, 8, 4, 9, 0), 5.0),
        (datetime(2026, 8, 3, 12, 0), 3.0),
    ]

    buckets = bucket_stats(points, granularity="day")

    assert [b.period_start for b in buckets] == [date(2026, 8, 3), date(2026, 8, 4)]
    assert [b.stats.n for b in buckets] == [2, 1]
    assert [b.stats.mean for b in buckets] == [2.0, 5.0]


def test_bucket_stats_per_iso_week_start_on_monday():
    # 03.08.2026 ist Montag (KW 32), 09.08. Sonntag (KW 32), 10.08. Montag (KW 33).
    points = [
        (datetime(2026, 8, 3, 10, 0), 1.0),
        (datetime(2026, 8, 9, 23, 0), 3.0),
        (datetime(2026, 8, 10, 6, 0), 5.0),
    ]

    buckets = bucket_stats(points, granularity="week")

    assert [b.period_start for b in buckets] == [date(2026, 8, 3), date(2026, 8, 10)]
    assert [b.stats.mean for b in buckets] == [2.0, 5.0]
