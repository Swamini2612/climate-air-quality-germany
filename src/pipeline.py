from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from src.config import RAW_DIR
from src.extract.openmeteo import plan_requests, extract_request
from src.load.db import (
    engine,
    initialize_database,
    refresh_air_daily,
    upsert,
)
from src.quality.checks import run_quality
from src.transform.clean import all_air_frames, all_weather_frames


def log_start(db_engine, step: str, watermark: str | None = None) -> int:
    with db_engine.begin() as conn:
        result = conn.execute(
            text("""
                INSERT INTO etl_run_log
                (pipeline_step, status, watermark)
                VALUES (:step, 'RUNNING', :watermark)
                RETURNING run_id
            """),
            {"step": step, "watermark": watermark},
        )
        return result.scalar_one()


def log_finish(
    db_engine,
    run_id: int,
    status: str,
    rows_extracted: int | None = None,
    rows_loaded: int | None = None,
    error: str | None = None,
) -> None:
    with db_engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE etl_run_log
                SET finished_at = now(), status = :status,
                    rows_extracted = :extracted, rows_loaded = :loaded,
                    error_message = :error
                WHERE run_id = :run_id
            """),
            {
                "run_id": run_id,
                "status": status,
                "extracted": rows_extracted,
                "loaded": rows_loaded,
                "error": error,
            },
        )


def extract_parallel(mode: str) -> tuple[list[Path], int]:
    plan = plan_requests(mode)
    print(f"Request plan: {len(plan)} requests")
    for city, source, start, end in plan:
        print(f"{source}: {city.city_name} {start} to {end}")

    saved: list[Path] = []
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = {
            executor.submit(extract_request, city, source, start, end): (
                city, source, start, end
            )
            for city, source, start, end in plan
        }
        for future in as_completed(futures):
            try:
                target = future.result()
                if target:
                    saved.append(target)
            except Exception as error:
                city, source, start, end = futures[future]
                print(
                    f"FAILED {source} {city.city_name} {start}..{end}: {error}"
                )
    return saved, len(saved)


def run(mode: str = "full", raw_only: bool = False) -> bool:
    db_engine = engine()
    try:
        initialize_database(db_engine)
    except OperationalError as error:
        print(
            "Database connection failed: PostgreSQL is not running or "
            "DATABASE_URL is incorrect."
        )
        print("Start Docker with: docker compose up -d")
        print(
            "Or install/start PostgreSQL locally and set DATABASE_URL "
            "in .env."
        )
        print(f"Connection detail: {error.orig}")
        return False
    overall_success = True

    if not raw_only:
        run_id = log_start(db_engine, "extract", mode)
        try:
            saved, rows_extracted = extract_parallel(mode)
            log_finish(db_engine, run_id, "SUCCESS", rows_extracted=rows_extracted)
        except Exception as error:
            log_finish(db_engine, run_id, "FAILED", error=str(error))
            return False
    else:
        saved = list(RAW_DIR.glob("*.json")) if RAW_DIR.exists() else []

    run_id = log_start(db_engine, "transform")
    try:
        weather = all_weather_frames(RAW_DIR)
        air = all_air_frames(RAW_DIR)
        log_finish(
            db_engine,
            run_id,
            "SUCCESS",
            rows_extracted=len(weather) + len(air),
        )
    except Exception as error:
        log_finish(db_engine, run_id, "FAILED", error=str(error))
        return False

    run_id = log_start(db_engine, "load")
    try:
        weather_loaded = upsert(
            db_engine, weather, "fact_weather_daily",
            ["city_id", "date_key"],
        )
        air_loaded = upsert(
            db_engine, air, "fact_air_hourly",
            ["city_id", "ts_utc"],
        )
        log_finish(
            db_engine,
            run_id,
            "SUCCESS",
            rows_loaded=weather_loaded + air_loaded,
        )
    except Exception as error:
        log_finish(db_engine, run_id, "FAILED", error=str(error))
        return False

    run_id = log_start(db_engine, "quality")
    try:
        results, stop_load = run_quality(db_engine, run_id)
        errors = [row for row in results if row["severity"] == "ERROR"]
        failed_errors = [row for row in errors if not row["passed"]]
        log_finish(
            db_engine,
            run_id,
            "SUCCESS" if not failed_errors else "FAILED",
            rows_loaded=len(results),
        )
    except Exception as error:
        log_finish(db_engine, run_id, "FAILED", error=str(error))
        return False

    run_id = log_start(db_engine, "mart_refresh")
    if stop_load:
        log_finish(
            db_engine,
            run_id,
            "FAILED",
            error="An ERROR data-quality rule failed; mart refresh stopped.",
        )
        print("Mart refresh stopped: failed ERROR data-quality rule.")
        return False
    try:
        mart_rows = refresh_air_daily(db_engine)
        log_finish(db_engine, run_id, "SUCCESS", rows_loaded=mart_rows)
    except Exception as error:
        log_finish(db_engine, run_id, "FAILED", error=str(error))
        return False

    print("Pipeline completed successfully.")
    return overall_success


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    parser.add_argument(
        "--raw-only",
        action="store_true",
        help="Load the database from existing data/raw files without API calls.",
    )
    args = parser.parse_args()
    if not run(args.mode, args.raw_only):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
