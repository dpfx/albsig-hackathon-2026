"""Zones between the technical limits (team decision 27.11.).

Min and max of the screw program are the frame. From a centre line the way to each limit is
split in percent: below `info_pct` normal, from `info_pct` "info" (raised/lowered, harmless),
from `warning_pct` "warning", beyond the limit "critical". Upwards and downwards are counted
separately, so asymmetric windows work.

Centre by default: torque = (min + max) / 2, because the limits lie symmetrically around the
target torque (e.g. 85-115 Nm, measured about 100.3 Nm); angle = the August median, because angle
limits are a wide monitoring window (e.g. 10-200°), not centred on a target angle. Centre and
percentages can be set per screw point and metric (table zone_settings).

Zones never override a delivered OK/NOK status (Lernleitfaden 03): a single value beyond a
limit is already NOK by its flag and is counted by the rework alarm.
"""

from dataclasses import dataclass
from typing import Literal

Zone = Literal["normal", "info", "warning", "critical"]
DEFAULT_INFO_PCT = 25.0
DEFAULT_WARNING_PCT = 60.0


@dataclass
class ZoneConfig:
    center: float
    low: float
    high: float
    info_pct: float = DEFAULT_INFO_PCT
    warning_pct: float = DEFAULT_WARNING_PCT

    def line(self, pct: float, direction: int) -> float:
        """The value at `pct` percent of the way towards the upper (+1) or lower (-1) limit."""
        if direction > 0:
            return self.center + (self.high - self.center) * pct / 100
        return self.center - (self.center - self.low) * pct / 100


def position_pct(value: float, config: ZoneConfig) -> float:
    """Signed share of the way from the centre to the limit on that side (+ up, - down)."""
    if value >= config.center:
        span = config.high - config.center
        return 0.0 if span <= 0 else (value - config.center) / span * 100
    span = config.center - config.low
    return 0.0 if span <= 0 else -(config.center - value) / span * 100


def zone_of(value: float, config: ZoneConfig) -> tuple[Zone, int]:
    """(zone, direction): direction +1 raised, -1 lowered, 0 normal."""
    position = position_pct(value, config)
    size = abs(position)
    direction = 1 if position > 0 else -1
    if size > 100:
        return "critical", direction
    if size >= config.warning_pct:
        return "warning", direction
    if size >= config.info_pct:
        return "info", direction
    return "normal", 0


def default_center(metric: str, *, low: float, high: float, reference_median: float | None) -> tuple[float, str]:
    """(centre, source): see the module docstring."""
    if metric == "angle" and reference_median is not None:
        return reference_median, "reference_median"
    return (low + high) / 2, "midpoint"
