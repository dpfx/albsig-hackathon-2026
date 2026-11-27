"""Analysis endpoints: KPIs, time series, group comparison, findings.

Thin HTTP layer: read filters, call app/services, return schemas. Everything is computed on each
request from screw_results, nothing is stored.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.db import DbSession
from app.schemas import (
    Band,
    FindingOut,
    GroupComparisonOut,
    KpiPoint,
    KpiSummary,
    KpiValues,
    Limits,
    OnsetOut,
    ProcessPoint,
    ProcessTimeseries,
    StatsOut,
)
from app.services.analysis import (
    REFERENCE_BATCH,
    Case,
    Filters,
    UNITS,
    GroupBy,
    Metric,
    RateMetric,
    find_changes,
    group_rates,
    kpis_by_period,
    kpis_of,
    load_cases,
    load_limits,
    load_measurements_by_point,
)
from app.services.timeseries import Granularity, bucket_stats, descriptive_stats

router = APIRouter(tags=["analysis"])


def filters_from_query(
    date_from: date | None = None,
    date_to: date | None = None,
    screw_point_id: str | None = None,
    product_variant: str | None = None,
    fixture_carrier: str | None = None,
) -> Filters:
    return Filters(date_from, date_to, screw_point_id, product_variant, fixture_carrier)


AnalysisFilters = Annotated[Filters, Depends(filters_from_query)]


def reference_filters(filters: Filters, reference_from: date | None, reference_to: date | None) -> Filters:
    """The reference keeps the content filters (same screw point, variant, carrier) but not the time."""
    return Filters(
        reference_from,
        reference_to,
        filters.screw_point_id,
        filters.product_variant,
        filters.fixture_carrier,
    )


def kpi_values(cases: list[Case]) -> KpiValues:
    kpis = kpis_of(cases)
    timestamps = [c.timestamp for c in cases]
    return KpiValues(
        n=kpis.n,
        fttq=kpis.fttq,
        rework_rate=kpis.rework_rate,
        final_nok_rate=kpis.final_nok_rate,
        period_from=min(timestamps, default=None),
        period_to=max(timestamps, default=None),
    )


@router.get("/kpi", response_model=KpiSummary)
def get_kpi(
    db: DbSession,
    filters: AnalysisFilters,
    reference_from: date | None = None,
    reference_to: date | None = None,
):
    """FTTQ, Nacharbeitsquote and finale NOK-Rate for the selection, with n, period and reference.

    The reference is the August delivery with the same screw point/variant/carrier filters;
    `reference_from`/`reference_to` narrow it, e.g. to leave out the ramp-up (TASK.md question 9).
    """
    current = load_cases(db, filters)
    reference = load_cases(db, reference_filters(filters, reference_from, reference_to), batch=REFERENCE_BATCH)
    return KpiSummary(current=kpi_values(current), reference=kpi_values(reference))


@router.get("/kpi/timeseries", response_model=list[KpiPoint])
def get_kpi_timeseries(db: DbSession, filters: AnalysisFilters, granularity: Granularity = "day"):
    """FTTQ, Nacharbeitsquote and finale NOK-Rate per calendar day or ISO week, with n."""
    return [
        KpiPoint(
            period_start=start,
            n=kpis.n,
            fttq=kpis.fttq,
            rework_rate=kpis.rework_rate,
            final_nok_rate=kpis.final_nok_rate,
        )
        for start, kpis in kpis_by_period(load_cases(db, filters), granularity)
    ]


@router.get("/kpi/groups", response_model=GroupComparisonOut)
def get_group_comparison(db: DbSession, filters: AnalysisFilters, by: GroupBy, metric: RateMetric):
    """Compare groups by rate with n (screw point, variant, carrier, station).

    The overall rate is weighted (all events / all cases). Groups with n < 30 are marked as not
    sufficient. `station` is one reading of "Prozessgruppe" (TASK.md question 3 is open).
    """
    return group_rates(load_cases(db, filters), by, metric)


@router.get("/process/timeseries", response_model=ProcessTimeseries)
def get_process_timeseries(
    db: DbSession,
    filters: AnalysisFilters,
    screw_point_id: str,
    metric: Metric,
    granularity: Granularity = "day",
    reference_from: date | None = None,
    reference_to: date | None = None,
):
    """Torque or angle of one screw point per day/week, with limits and the August reference band.

    Only first attempts without aborts count (placeholders such as 999.99° stay out, TASK.md B11).
    """
    filters.screw_point_id = screw_point_id
    reference = descriptive_stats(
        [
            value
            for _, value in load_measurements_by_point(
                db, reference_filters(filters, reference_from, reference_to), metric, batch=REFERENCE_BATCH
            ).get(screw_point_id, [])
        ]
    )
    measurements = load_measurements_by_point(db, filters, metric).get(screw_point_id, [])
    limits = load_limits(db, screw_point_id, metric)
    band = (
        Band(lower=reference.mean - 2 * reference.stddev, upper=reference.mean + 2 * reference.stddev)
        if reference.stddev is not None
        else None
    )
    return ProcessTimeseries(
        screw_point_id=screw_point_id,
        metric=metric,
        unit=UNITS[metric],
        limits=Limits(min=limits[0], max=limits[1]) if limits else None,
        reference=StatsOut(**vars(reference)),
        band=band,
        points=[
            ProcessPoint(period_start=b.period_start, **vars(b.stats))
            for b in bucket_stats(measurements, granularity)
        ],
    )


@router.get("/findings", response_model=list[FindingOut])
def get_findings(
    db: DbSession,
    filters: AnalysisFilters,
    reference_from: date | None = None,
    reference_to: date | None = None,
):
    """Changes of torque/angle per screw point against the August reference, critical first.

    Without date filters the current period is the new data (everything outside the reference).
    Thresholds are team assumptions (TASK.md question 13). A finding is an observation, not a
    confirmed cause.
    """
    return [
        FindingOut(
            kind=finding.kind,
            group=finding.group,
            metric=finding.metric,
            severity=finding.severity,
            params=finding.params,
            onset=OnsetOut(**vars(onset)) if onset else None,
        )
        for finding, onset in find_changes(db, filters, reference_filters(filters, reference_from, reference_to))
    ]
