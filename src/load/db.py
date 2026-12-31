from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.cities import CITIES
from src.config import DATABASE_URL, PROJECT_ROOT


def engine() -> Engine:
    return create_engine(DATABASE_URL)


def execute_sql_file(conn, path: Path) -> None:
    conn.execute(text(path.read_text(encoding="utf-8")))


def initialize_database(db_engine: Engine) -> None:
    schema = PROJECT_ROOT / "sql" / "01_schema.sql"
    indexes = PROJECT_ROOT / "sql" / "02_indexes.sql"
    with db_engine.begin() as conn:
        execute_sql_file(conn, schema)
        execute_sql_file(conn, indexes)
    load_cities(db_engine)
    load_dim_date(db_engine)


def load_cities(db_engine: Engine) -> None:
    frame = pd.DataFrame(
        [
            {
                "city_id": city.city_id,
                "city_name": city.city_name,
                "state_name": city.state_name,
                "latitude": city.latitude,
                "longitude": city.longitude,
                "elevation_m": float("nan"),
            }
            for city in CITIES
        ]
    )
    upsert(db_engine, frame, "dim_city", ["city_id"])


def load_dim_date(db_engine: Engine) -> None:
    start = date(2015, 1, 1)
    end = date(2026, 12, 31)
    rows = []
    current = start
    while current <= end:
        month = current.month
        if month in (12, 1, 2):
            season = "winter"
        elif month in (3, 4, 5):
            season = "spring"
        elif month in (6, 7, 8):
            season = "summer"
        else:
            season = "autumn"
        rows.append(
            {
                "date_key": current,
                "year": current.year,
                "month": month,
                "day_of_year": current.timetuple().tm_yday,
                "meteorological_season": season,
            }
        )
        current += timedelta(days=1)
    upsert(db_engine, pd.DataFrame(rows), "dim_date", ["date_key"])


def upsert(db_engine: Engine, frame: pd.DataFrame, table: str, key_cols: list[str]):
    if frame is None or frame.empty:
        return 0
    stage = f"stg_{table}"
    cols = [column for column in frame.columns]
    frame.to_sql(stage, db_engine, if_exists="replace", index=False, method="multi", chunksize=5000)
    update_cols = [column for column in cols if column not in key_cols]
    action = (
        "DO UPDATE SET " + ", ".join(f"{column} = EXCLUDED.{column}" for column in update_cols)
        if update_cols
        else "DO NOTHING"
    )
    sql = f"""
    INSERT INTO {table} ({", ".join(cols)})
    SELECT {", ".join(cols)} FROM {stage}
    ON CONFLICT ({", ".join(key_cols)}) {action};
    """
    with db_engine.begin() as conn:
        conn.execute(text(sql))
        conn.execute(text(f"DROP TABLE IF EXISTS {stage}"))
    return len(frame)


def refresh_air_daily(db_engine: Engine) -> int:
    sql = """
    TRUNCATE TABLE fact_air_daily;
    INSERT INTO fact_air_daily (
        city_id, date_key, pm10_mean, pm25_mean, no2_mean, o3_max8h, hours_present
    )
    WITH hourly AS (
        SELECT h.*,
               (h.ts_utc AT TIME ZONE 'UTC')::date AS date_key,
               AVG(h.pm10_ugm3) OVER (
                   PARTITION BY h.city_id
                   ORDER BY h.ts_utc
                   ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
               ) AS pm10_roll8,
               AVG(h.pm25_ugm3) OVER (
                   PARTITION BY h.city_id
                   ORDER BY h.ts_utc
                   ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
               ) AS pm25_roll8,
               AVG(h.no2_ugm3) OVER (
                   PARTITION BY h.city_id
                   ORDER BY h.ts_utc
                   ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
               ) AS no2_roll8,
               AVG(h.o3_ugm3) OVER (
                   PARTITION BY h.city_id
                   ORDER BY h.ts_utc
                   ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
               ) AS o3_roll8
        FROM fact_air_hourly h
    ), daily AS (
        SELECT city_id, date_key,
               CASE WHEN COUNT(pm10_ugm3) >= 18
                    THEN AVG(pm10_ugm3) END AS pm10_mean,
               CASE WHEN COUNT(pm25_ugm3) >= 18
                    THEN AVG(pm25_ugm3) END AS pm25_mean,
               CASE WHEN COUNT(no2_ugm3) >= 18
                    THEN AVG(no2_ugm3) END AS no2_mean,
               MAX(o3_roll8) AS o3_max8h,
               COUNT(*)::SMALLINT AS hours_present
        FROM hourly
        GROUP BY city_id, date_key
    )
    SELECT city_id, date_key, pm10_mean, pm25_mean, no2_mean, o3_max8h, hours_present
    FROM daily;
    """
    with db_engine.begin() as conn:
        conn.execute(text(sql))
    with db_engine.begin() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM fact_air_daily")).scalar_one()
