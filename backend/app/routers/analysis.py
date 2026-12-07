"""Analysis endpoints: KPIs, time series, group comparison, findings.

Thin HTTP layer: read filters, call app/services, return schemas. Results are computed from
screw_results and cached in Redis per filter combination until the next import
(app/services/cache.py); without Redis they are computed on each request.
"""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.db import DbSession
from app.schemas import (
    Band,
    FilterOptions,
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
    ZoneLines,
)
from app.services.analysis import (
    REFERENCE_BATCH,
    Filters,
    UNITS,
    GroupBy,
    Metric,
    RateMetric,
    filter_options,
    find_changes,
    group_rates,
    kpis_by_period,
    kpis_of,
    load_cases,
    load_measurements,
    reason_counts,
    reference_filters,
    reference_program,
    split_by_program,
    summarize_programs,
    zone_config,
    zone_lines,
    zone_settings,
)
from app.services.cache import cached
from app.services.dataset import get_dataset
from app.services.timeseries import Granularity, descriptive_stats, frame_buckets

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


def kpi_values(cases) -> KpiValues:
    kpis = kpis_of(cases)
    timestamps = cases["production_timestamp"]
    return KpiValues(
        n=kpis.n,
        fttq=kpis.fttq,
        rework_rate=kpis.rework_rate,
        final_nok_rate=kpis.final_nok_rate,
        final_nok_reasons=reason_counts(cases, "final_nok_reasons"),
        rework_reasons=reason_counts(cases, "rework_reasons"),
        period_from=timestamps.min().to_pydatetime() if len(timestamps) else None,
        period_to=timestamps.max().to_pydatetime() if len(timestamps) else None,
    )


def _params(filters: Filters, **extra) -> dict:
    """All parameters of a request, for the cache key."""
    return {**vars(filters), **extra}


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

    def compute():
        current = load_cases(db, filters)
        reference = load_cases(db, reference_filters(filters, reference_from, reference_to), batch=REFERENCE_BATCH)
        return KpiSummary(current=kpi_values(current), reference=kpi_values(reference))

    params = _params(filters, reference_from=reference_from, reference_to=reference_to)
    return cached(db, "/api/kpi", params, compute)


@router.get("/kpi/timeseries", response_model=list[KpiPoint])
def get_kpi_timeseries(db: DbSession, filters: AnalysisFilters, granularity: Granularity = "day"):
    """FTTQ, Nacharbeitsquote and finale NOK-Rate per calendar day or ISO week, with n."""

    def compute():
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

    return cached(db, "/api/kpi/timeseries", _params(filters, granularity=granularity), compute)


@router.get("/kpi/groups", response_model=GroupComparisonOut)
def get_group_comparison(db: DbSession, filters: AnalysisFilters, by: GroupBy, metric: RateMetric):
    """Compare groups by rate with n (screw point, variant, carrier, station).

    The overall rate is weighted (all events / all cases). Groups with n < 30 are marked as not
    sufficient. `station` is one reading of "Prozessgruppe" (TASK.md question 3 is open).
    """
    params = _params(filters, by=by, metric=metric)
    return cached(db, "/api/kpi/groups", params, lambda: group_rates(load_cases(db, filters), by, metric))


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

    Only first attempts with plc_status I count (NIO placeholders such as 999.99° stay out, B11),
    and only measurements with the reference program (same limits as in August). Measurements
    with other limits are listed in `other_programs` instead (Lernleitfaden 05: same program).
    """
    filters.screw_point_id = screw_point_id

    def compute():
        reference_measurements = load_measurements(
            db, reference_filters(filters, reference_from, reference_to), metric, batch=REFERENCE_BATCH
        )
        measurements = load_measurements(db, filters, metric)
        program = reference_program(reference_measurements) or reference_program(measurements)
        reference_values = split_by_program(reference_measurements, program)[0]["value"].to_numpy()
        same, other = split_by_program(measurements, program)
        reference = descriptive_stats(reference_values)
        band = (
            Band(lower=reference.mean - 2 * reference.stddev, upper=reference.mean + 2 * reference.stddev)
            if reference.stddev is not None
            else None
        )
        limits = zones = None
        if program:
            low, high = program[:2] if metric == "torque" else program[2:]
            limits = Limits(min=low, max=high)
            config, source = zone_config(
                metric, program, reference_values, zone_settings(db).get((screw_point_id, metric))
            )
            zones = ZoneLines(**zone_lines(config, source))
        return ProcessTimeseries(
            screw_point_id=screw_point_id,
            metric=metric,
            unit=UNITS[metric],
            limits=limits,
            reference=StatsOut(**vars(reference)),
            band=band,
            points=[
                ProcessPoint(period_start=b.period_start, **vars(b.stats))
                for b in frame_buckets(same["day"], same["value"], granularity)
            ],
            other_programs=summarize_programs(other),
            zones=zones,
        )

    params = _params(
        filters, metric=metric, granularity=granularity, reference_from=reference_from, reference_to=reference_to
    )
    return cached(db, "/api/process/timeseries", params, compute)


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

    def compute():
        return [
            FindingOut(
                kind=finding.kind,
                group=finding.group,
                metric=finding.metric,
                reference_kind=finding.reference_kind,
                context=finding.context,
                product_ids=finding.product_ids,
                severity=finding.severity,
                zone=finding.zone,
                params=finding.params,
                onset=OnsetOut(**vars(onset)) if onset else None,
            )
            for finding, onset in find_changes(db, filters, reference_filters(filters, reference_from, reference_to))
        ]

    params = _params(filters, reference_from=reference_from, reference_to=reference_to)
    return cached(db, "/api/findings", params, compute)


@router.get("/filters", response_model=FilterOptions)
def get_filters(db: DbSession):
    """Values for the frontend filters: screw points (with station and description), stations,
    variants and carriers with their number of screw cases, the data period, the reference period
    and the imported deliveries."""
    return cached(db, "/api/filters", {}, lambda: filter_options(db))


def warm_cache(db) -> None:
    """Pre-compute the default views after an import, so the first requests are fast."""
    get_dataset(db)  # load the tables for the new data state once (services/dataset.py)
    get_filters(db)
    get_kpi(db, Filters())
    get_kpi_timeseries(db, Filters(), "day")
    for metric in ("rework", "final_nok"):
        get_group_comparison(db, Filters(), "screw_point_id", metric)
    get_findings(db, Filters())
