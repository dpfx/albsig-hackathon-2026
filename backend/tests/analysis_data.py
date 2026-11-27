"""Invented screw cases for the analysis tests, stored directly through the db fixture.

A screw case is two rows: status "10" (first attempt) and "00" (final result), like the delivered
data. Real data never goes into git.
"""

from datetime import datetime

from app.models import ImportRun, ScrewResult

REFERENCE_BATCH = "historical_2026_08"


def add_case(
    db,
    *,
    product_id: str,
    timestamp: datetime,
    screw_point_id: str = "A-FS-8",
    attempt_count: int = 1,
    final_flags: tuple[str, str, str] = ("I", "00", "00"),
    first_plc_status: str = "I",
    first_flags: tuple[str, str] | None = None,
    first_torque: float | None = None,
    first_angle: float | None = None,
    torque: float = 12.0,
    angle: float = 47.0,
    torque_limits: tuple[float, float] = (10.2, 13.8),
    angle_limits: tuple[float, float] = (10, 200),
    batch: str = REFERENCE_BATCH,
    variant: str = "FS-TEST-01",
    carrier: str = "201",
    station: str = "50",
    station_plc: str | None = None,
    description: str = "Test joint",
):
    """final_flags = (plc_status, torque_status, angle_status) of the status-00 row.

    The first attempt (status 10) has the same values unless first_* is given; its flags are 00 for
    attempt_count 1 and 01 otherwise, unless first_flags = (torque_status, angle_status) is given.
    """
    run = db.query(ImportRun).first()
    if run is None:
        run = ImportRun(file_name="test.csv")
        db.add(run)
        db.flush()
    common = dict(
        import_run_id=run.id,
        source_line=0,
        production_timestamp=timestamp,
        ingestion_batch=batch,
        product_id=product_id,
        product_variant=variant,
        fixture_carrier=carrier,
        screw_point_id=screw_point_id,
        position_number=8,
        station=station,
        station_plc=station_plc or "0" + station,
        description=description,
        attempt_count=attempt_count,
        torque_min_nm=torque_limits[0],
        torque_max_nm=torque_limits[1],
        angle_min_deg=angle_limits[0],
        angle_max_deg=angle_limits[1],
    )
    default_flag = "00" if attempt_count == 1 else "01"
    first_torque_status, first_angle_status = first_flags or (default_flag, default_flag)
    db.add(
        ScrewResult(
            **common,
            sequence_number=1,
            status="10",
            plc_status=first_plc_status,
            torque_status=first_torque_status,
            angle_status=first_angle_status,
            torque_actual_nm=torque if first_torque is None else first_torque,
            angle_actual_deg=angle if first_angle is None else first_angle,
        )
    )
    plc, torque_status, angle_status = final_flags
    db.add(
        ScrewResult(
            **common,
            sequence_number=2,
            status="00",
            plc_status=plc,
            torque_status=torque_status,
            angle_status=angle_status,
            torque_actual_nm=torque,
            angle_actual_deg=angle,
        )
    )
    db.commit()
