"""Lage und Streuung von Prozesswerten (Drehmoment, Drehwinkel) — Lernleitfaden Abschnitt 05.

Mittelwert ist empfindlicher gegenüber Ausreißern als der Median; ein Ausreißer kann ein echter
Prozessfehler sein und darf nicht automatisch entfernt werden (Lernleitfaden). Alle drei Werte
sind undefiniert, nicht 0, wenn es keine Werte gibt; die Standardabweichung ist zusätzlich
undefiniert für n < 2 (Stichprobenformel braucht den Nenner n-1).
"""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass
class Stats:
    n: int
    mean: float | None
    median: float | None
    stddev: float | None


def descriptive_stats(values: Sequence[float]) -> Stats:
    n = len(values)
    if n == 0:
        return Stats(n=0, mean=None, median=None, stddev=None)
    return Stats(
        n=n,
        mean=statistics.mean(values),
        median=statistics.median(values),
        stddev=statistics.stdev(values) if n >= 2 else None,
    )
