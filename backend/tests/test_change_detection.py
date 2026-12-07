"""Veränderungserkennung gegen eine Referenz (Lernleitfaden Abschnitte 05-07, TASK.md M7/M8).

Schwellen sind Team-Annahmen (docs/TASK.md, Offene Frage 13); sie werden in Vielfachen der
Referenz-Streuung angegeben, weil die Schraubstellen sehr unterschiedlich streuen (z. B. Winkel
A-FS-9 ca. 0,25°, Drehmoment A-FS-9 ca. 12 Nm).
"""

from datetime import date

import pytest

from app.services.change_detection import (
    RateBucket,
    detect_rework_increase,
    detect_mean_shift,
    detect_spread_increase,
    episodes,
    estimate_onset,
    estimate_spread_onset,
    mean_direction,
    rework_episodes,
)
from app.services.timeseries import Bucket, Stats


def test_mean_shift_of_the_lernleitfaden_alarm_example_is_critical():
    # Lernleitfaden Abschnitt 07: Referenz 45° (n=2.000), aktuell 60° (n=200): +15° / +33,3 %.
    # Die Streuung nennt das Beispiel nicht; angenommen s = 5° -> Verschiebung um 3 s.
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    current = Stats(n=200, mean=60, median=60, stddev=5)

    finding = detect_mean_shift(group="A17", metric="angle", reference=reference, current=current)

    assert finding.kind == "mean_shift"
    assert finding.severity == "critical"
    assert finding.params["delta"] == 15
    assert finding.params["delta_pct"] == pytest.approx(33.33, abs=0.01)
    assert finding.params["delta_sd"] == 3
    assert finding.params["reference_n"] == 2000
    assert finding.params["current_n"] == 200


def test_mean_shift_between_one_and_two_sd_is_a_warning():
    reference = Stats(n=1000, mean=50, median=50, stddev=4)
    current = Stats(n=1000, mean=56, median=56, stddev=4)

    finding = detect_mean_shift(group="A-FS-13", metric="torque", reference=reference, current=current)

    assert finding.severity == "warning"
    assert finding.params["delta_sd"] == 1.5


def test_mean_shift_below_one_sd_is_not_reported():
    reference = Stats(n=500, mean=100, median=100, stddev=2)
    current = Stats(n=500, mean=101, median=101, stddev=2)

    assert detect_mean_shift(group="A-FS-9", metric="torque", reference=reference, current=current) is None


def test_mean_shift_needs_a_minimum_sample_size():
    # Lernleitfaden Abschnitt 07: WT-04 mit n=10 ist keine belastbare Grundlage.
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    current = Stats(n=10, mean=60, median=60, stddev=5)

    assert detect_mean_shift(group="A17", metric="angle", reference=reference, current=current) is None


def test_mean_shift_needs_a_reference_spread():
    reference = Stats(n=1, mean=45, median=45, stddev=None)
    current = Stats(n=200, mean=60, median=60, stddev=5)

    assert detect_mean_shift(group="A17", metric="angle", reference=reference, current=current) is None


def test_spread_increase_with_the_same_mean_is_detected():
    # Lernleitfaden Abschnitt 05: Prozess A und B haben beide Mittelwert 100 Nm, s = 1,58 Nm
    # bzw. 7,91 Nm. "Gleicher Mittelwert heißt nicht gleicher Prozess."
    reference = Stats(n=500, mean=100, median=100, stddev=1.58)
    current = Stats(n=500, mean=100, median=100, stddev=7.91)

    assert detect_mean_shift(group="A-FS-21", metric="torque", reference=reference, current=current) is None
    finding = detect_spread_increase(group="A-FS-21", metric="torque", reference=reference, current=current)

    assert finding.kind == "spread_increase"
    assert finding.severity == "critical"
    assert finding.params["ratio"] == pytest.approx(5.006, abs=0.001)


def test_small_spread_increase_is_not_reported():
    reference = Stats(n=500, mean=100, median=100, stddev=2.0)
    current = Stats(n=500, mean=100, median=100, stddev=2.4)

    assert detect_spread_increase(group="A-FS-21", metric="torque", reference=reference, current=current) is None


def _day(day: int, mean: float, n: int = 50) -> Bucket:
    return Bucket(period_start=date(2026, 9, day), stats=Stats(n=n, mean=mean, median=mean, stddev=5))


def test_onset_is_the_first_day_of_the_current_deviating_run():
    # Lernleitfaden Abschnitt 07: "Beginn geschätzt ..., Erkennung ...". Referenz 45°, s = 5°:
    # Abweichung ab 1 s heißt Mittelwert >= 50° oder <= 40°. Tage 4-6 liegen darüber.
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 45), _day(2, 46), _day(3, 44), _day(4, 52), _day(5, 53), _day(6, 55)]

    onset = estimate_onset(buckets, reference)

    assert onset.started == date(2026, 9, 4)
    assert onset.detected == date(2026, 9, 6)
    assert onset.periods == 3


def test_no_onset_when_the_latest_period_is_normal():
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 52), _day(2, 53), _day(3, 46)]

    assert estimate_onset(buckets, reference) is None


def test_onset_run_ends_at_a_change_of_direction():
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 38), _day(2, 52), _day(3, 53)]

    assert estimate_onset(buckets, reference).started == date(2026, 9, 2)


def test_periods_with_too_few_cases_do_not_count_as_deviating():
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 52), _day(2, 53, n=2), _day(3, 54)]

    assert estimate_onset(buckets, reference).started == date(2026, 9, 3)


def test_trailing_periods_with_too_few_cases_are_skipped():
    # Ein angebrochener letzter Tag mit 2 Fällen ist keine Evidenz: Er beendet die Folge nicht,
    # sonst würde ein Alarm bei jeder kleinen Datenlieferung "behoben" und neu erzeugt.
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 45), _day(2, 52), _day(3, 53), _day(4, 44, n=2)]

    onset = estimate_onset(buckets, reference)

    assert onset.started == date(2026, 9, 2)
    assert onset.detected == date(2026, 9, 3)
    assert onset.periods == 2


def _spread_day(day: int, stddev: float, n: int = 50) -> Bucket:
    return Bucket(period_start=date(2026, 9, day), stats=Stats(n=n, mean=45, median=45, stddev=stddev))


def test_spread_onset_is_the_first_day_of_the_current_run_with_elevated_spread():
    # Referenz s = 2; erhöht ab Faktor 1,5, also s >= 3.
    reference = Stats(n=2000, mean=45, median=45, stddev=2)
    buckets = [_spread_day(1, 2.1), _spread_day(2, 3.5), _spread_day(3, 4.0)]

    onset = estimate_spread_onset(buckets, reference)

    assert (onset.started, onset.detected, onset.periods) == (date(2026, 9, 2), date(2026, 9, 3), 2)


def test_no_spread_onset_when_the_latest_day_is_calm_again():
    reference = Stats(n=2000, mean=45, median=45, stddev=2)
    buckets = [_spread_day(1, 6.0), _spread_day(2, 2.2), _spread_day(3, 2.0, n=3)]

    assert estimate_spread_onset(buckets, reference) is None


# Nacharbeitsquote: p-Karte (Shewhart für Anteile). Obere Grenze je Tag = p0 + 3 * sqrt(p0(1-p0)/n).


def _rework_day(day: int, events: int, n: int = 250) -> RateBucket:
    return RateBucket(period_start=date(2026, 9, day), events=events, n=n)


def test_rework_increase_like_wave_2_at_a_fs_21():
    # Referenz August A-FS-21: 85 / 2.926 = 2,9 %. Grenze bei n = 250: 2,9 % + 3 * 1,06 % = 6,1 %.
    days = [_rework_day(15, 3), _rework_day(16, 4), _rework_day(17, 19), _rework_day(18, 34), _rework_day(19, 38)]

    finding, onset = detect_rework_increase(group="A-FS-21", reference_events=85, reference_n=2926, days=days)

    assert (finding.kind, finding.metric) == ("rework_increase", "rework")
    assert (onset.started, onset.detected, onset.periods) == (date(2026, 9, 17), date(2026, 9, 19), 3)
    assert finding.params["current_events"] == 91
    assert finding.params["current_n"] == 750
    assert finding.params["reference_rate"] == pytest.approx(85 / 2926)
    assert finding.params["factor"] == pytest.approx((91 / 750) / (85 / 2926))
    assert finding.severity == "critical"  # mindestens 3-mal die Referenzquote


def test_rework_increase_below_three_times_the_reference_is_a_warning():
    # 6,8 % (17 / 250) liegt über der Grenze von 6,1 %, aber unter 3 * 2,9 % = 8,7 %.
    finding, _ = detect_rework_increase(
        group="A-FS-21", reference_events=85, reference_n=2926, days=[_rework_day(17, 17)]
    )

    assert finding.severity == "warning"


def test_no_rework_alarm_when_the_latest_day_is_normal_again():
    days = [_rework_day(17, 30), _rework_day(18, 5)]

    assert detect_rework_increase(group="A-FS-21", reference_events=85, reference_n=2926, days=days) is None


def test_a_single_rework_at_a_point_without_rework_in_august_is_no_alarm():
    # A-FS-9: 0 Nacharbeit im August. Ein Fall an einem Tag darf keinen Alarm auslösen (min. 3 Fälle).
    days = [_rework_day(17, 1)]

    assert detect_rework_increase(group="A-FS-9", reference_events=0, reference_n=2926, days=days) is None


def test_rework_at_a_point_without_rework_in_august_alarms_from_three_cases():
    days = [_rework_day(17, 3)]

    finding, _ = detect_rework_increase(group="A-FS-9", reference_events=0, reference_n=2926, days=days)

    assert finding.severity == "critical"
    assert finding.params["factor"] is None  # undefiniert bei Referenzquote 0


def test_days_with_too_few_cases_are_no_evidence():
    # Angebrochener letzter Tag (n = 10): übersprungen, Tag davor entscheidet.
    days = [_rework_day(17, 30), _rework_day(18, 5, n=10)]

    _, onset = detect_rework_increase(group="A-FS-21", reference_events=85, reference_n=2926, days=days)

    assert onset.detected == date(2026, 9, 17)


def test_no_rework_alarm_without_a_reference():
    days = [_rework_day(17, 30)]

    assert detect_rework_increase(group="A-FS-21", reference_events=0, reference_n=10, days=days) is None


# Episoden über die ganze Historie (07.12.): nicht nur "läuft am letzten Tag noch etwas?", sondern
# jede Folge auffälliger Tage mit Beginn, Ende und ob sie noch läuft.


def test_history_finds_every_deviating_episode_with_its_end():
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 52), _day(2, 53), _day(3, 45), _day(4, 45), _day(5, 45), _day(6, 52), _day(7, 52)]

    found = episodes(buckets, mean_direction(reference), max_gap=2)

    assert [(o.started.day, o.detected.day, o.periods, o.ongoing) for o in found] == [(1, 2, 2, False), (6, 7, 2, True)]


def test_up_to_two_normal_days_do_not_split_an_episode():
    # Ein Problem mit einem kurzen Durchhänger bleibt ein Ereignis (Management-Änderung: bündeln).
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 52), _day(2, 45), _day(3, 46), _day(4, 53), _day(5, 45)]

    found = episodes(buckets, mean_direction(reference), max_gap=2)

    assert [(o.started.day, o.detected.day, o.periods, o.ongoing) for o in found] == [(1, 4, 2, False)]


def test_a_change_of_direction_starts_a_new_episode():
    reference = Stats(n=2000, mean=45, median=45, stddev=5)
    buckets = [_day(1, 52), _day(2, 38), _day(3, 37)]

    found = episodes(buckets, mean_direction(reference), max_gap=2)

    assert [(o.started.day, o.direction) for o in found] == [(1, 1), (2, -1)]


def test_rework_episodes_over_history_describe_each_episode():
    # Wie A-FS-21 im Herbst: Episode 17.-18.09. (vorbei), ab 21.09. wieder (läuft).
    days = [_rework_day(16, 4), _rework_day(17, 30), _rework_day(18, 40), _rework_day(19, 5), _rework_day(20, 4),
            _rework_day(21, 6), _rework_day(22, 30)]

    found = rework_episodes(group="A-FS-21", reference_events=85, reference_n=2926, days=days, max_gap=2)

    assert [(o.started.day, o.detected.day, o.ongoing) for _, o in found] == [(17, 18, False), (22, 22, True)]
    first, _ = found[0]
    assert (first.params["current_events"], first.params["current_n"]) == (70, 500)


def test_a_past_single_day_spike_is_not_worth_reporting_even_if_critical():
    from app.services.analysis import worth_reporting
    from app.services.change_detection import ChangeFinding, Onset

    critical = ChangeFinding(kind="rework_increase", group="A-FS-8", metric="rework", severity="critical")
    past_day = Onset(date(2026, 9, 12), date(2026, 9, 12), 1, ongoing=False)
    today = Onset(date(2026, 9, 12), date(2026, 9, 12), 1, ongoing=True)
    past_two_days = Onset(date(2026, 9, 12), date(2026, 9, 13), 2, ongoing=False)

    assert worth_reporting(critical, past_day) is False
    assert worth_reporting(critical, today) is True  # kritisch und aktuell: sofort
    assert worth_reporting(critical, past_two_days) is True
