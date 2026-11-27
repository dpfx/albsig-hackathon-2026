"""Mittelwert, Median, Standardabweichung (Lernleitfaden Abschnitt 05)."""

import pytest

from app.services.timeseries import descriptive_stats


def test_descriptive_stats_without_outlier():
    # Lernleitfaden, Abschnitt 05, erste Zeile: 98, 99, 100, 101, 102 Nm.
    # Mittelwert/Median 100 Nm laut Tabelle; s=1,58 Nm passt zum Chart "A - geringe Streuung".
    stats = descriptive_stats([98, 99, 100, 101, 102])

    assert stats.n == 5
    assert stats.mean == 100
    assert stats.median == 100
    assert stats.stddev == pytest.approx(1.5811, abs=1e-4)


def test_descriptive_stats_with_outlier_affects_mean_more_than_median():
    # Lernleitfaden, Abschnitt 05, zweite Zeile: zusätzlicher Ausreißer 150 Nm.
    # Mittelwert 108,33 Nm, Median 100,5 Nm laut Tabelle (Ausreißer zieht Mittelwert stärker).
    stats = descriptive_stats([98, 99, 100, 101, 102, 150])

    assert stats.n == 6
    assert stats.mean == pytest.approx(108.3333, abs=1e-4)
    assert stats.median == 100.5
    assert stats.stddev == pytest.approx(20.4613, abs=1e-4)


def test_descriptive_stats_of_single_value_has_no_stddev():
    # Standardabweichung braucht n >= 2 (Nenner n-1); bei n=1 ist sie undefiniert, nicht 0.
    stats = descriptive_stats([100])

    assert stats.n == 1
    assert stats.mean == 100
    assert stats.median == 100
    assert stats.stddev is None


def test_descriptive_stats_of_no_values_is_undefined():
    stats = descriptive_stats([])

    assert stats.n == 0
    assert stats.mean is None
    assert stats.median is None
    assert stats.stddev is None
