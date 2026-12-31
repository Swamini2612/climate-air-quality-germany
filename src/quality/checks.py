from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine


RULES = (
    ("weather_duplicate_keys", "fact_weather_daily", "ERROR"),
    ("weather_temp_bounds", "fact_weather_daily", "ERROR"),
    ("weather_temp_order", "fact_weather_daily", "ERROR"),
    ("weather_precipitation_negative", "fact_weather_daily", "ERROR"),
    ("weather_wind_bounds", "fact_weather_daily", "ERROR"),
    ("weather_future_dates", "fact_weather_daily", "ERROR"),
    ("weather_unknown_dates", "fact_weather_daily", "ERROR"),
    ("air_duplicate_keys", "fact_air_hourly", "ERROR"),
    ("air_pollutant_negative", "fact_air_hourly", "ERROR"),
    ("air_future_hours", "fact_air_hourly", "ERROR"),
    ("air_month_completeness", "fact_air_hourly", "WARN"),
    ("all_cities_present", "fact_weather_daily", "WARN"),
)


SQL = {
    "weather_duplicate_keys": """
        SELECT COALESCE(SUM(n - 1), 0) FROM (
          SELECT COUNT(*) n FROM fact_weather_daily
          GROUP BY city_id, date_key HAVING COUNT(*) > 1
        ) q
    """,
    "weather_temp_bounds": """
        SELECT COUNT(*) FROM fact_weather_daily
        WHERE temp_max_c NOT BETWEEN -35 AND 45
           OR temp_min_c NOT BETWEEN -35 AND 45
           OR temp_mean_c NOT BETWEEN -35 AND 45
    """,
    "weather_temp_order": """
        SELECT COUNT(*) FROM fact_weather_daily
        WHERE temp_min_c IS NOT NULL AND temp_mean_c IS NOT NULL
          AND temp_max_c IS NOT NULL
          AND NOT (temp_min_c <= temp_mean_c AND temp_mean_c <= temp_max_c)
    """,
    "weather_precipitation_negative": """
        SELECT COUNT(*) FROM fact_weather_daily
        WHERE precipitation_mm IS NOT NULL AND precipitation_mm < 0
    """,
    "weather_wind_bounds": """
        SELECT COUNT(*) FROM fact_weather_daily
        WHERE wind_max_kmh IS NOT NULL
          AND (wind_max_kmh < 0 OR wind_max_kmh > 200)
    """,
    "weather_future_dates": """
        SELECT COUNT(*) FROM fact_weather_daily
        WHERE date_key > CURRENT_DATE
    """,
    "weather_unknown_dates": """
        SELECT COUNT(*) FROM fact_weather_daily w
        LEFT JOIN dim_date d ON d.date_key = w.date_key
        WHERE d.date_key IS NULL
    """,
    "air_duplicate_keys": """
        SELECT COALESCE(SUM(n - 1), 0) FROM (
          SELECT COUNT(*) n FROM fact_air_hourly
          GROUP BY city_id, ts_utc HAVING COUNT(*) > 1
        ) q
    """,
    "air_pollutant_negative": """
        SELECT COUNT(*) FROM fact_air_hourly
        WHERE pm10_ugm3 < 0 OR pm25_ugm3 < 0
           OR no2_ugm3 < 0 OR o3_ugm3 < 0
    """,
    "air_future_hours": """
        SELECT COUNT(*) FROM fact_air_hourly
        WHERE ts_utc > now()
    """,
    "air_month_completeness": """
        WITH monthly AS (
          SELECT city_id, date_trunc('month', ts_utc) month_start,
                 COUNT(*)::NUMERIC /
                 (EXTRACT(DAY FROM (date_trunc('month', ts_utc) +
                    INTERVAL '1 month' - INTERVAL '1 day')) * 24) pct
          FROM fact_air_hourly GROUP BY city_id, date_trunc('month', ts_utc)
        )
        SELECT COUNT(*) FROM monthly WHERE pct < 0.90
    """,
    "all_cities_present": """
        WITH dates AS (
          SELECT date_key, COUNT(DISTINCT city_id) city_count
          FROM fact_weather_daily GROUP BY date_key
        )
        SELECT COUNT(*) FROM dates WHERE city_count < 16
    """,
}


def run_quality(db_engine: Engine, run_id: int) -> tuple[list[dict], bool]:
    results = []
    stop_load = False
    with db_engine.begin() as conn:
        for rule_name, table_name, severity in RULES:
            failed = conn.execute(text(SQL[rule_name])).scalar_one()
            passed = int(failed) == 0
            if severity == "ERROR" and not passed:
                stop_load = True
            conn.execute(
                text("""
                    INSERT INTO dq_results
                    (run_id, rule_name, table_name, severity, passed, failed_rows)
                    VALUES (:run_id, :rule_name, :table_name, :severity, :passed, :failed)
                """),
                {
                    "run_id": run_id,
                    "rule_name": rule_name,
                    "table_name": table_name,
                    "severity": severity,
                    "passed": passed,
                    "failed": int(failed),
                },
            )
            results.append({
                "rule_name": rule_name,
                "table_name": table_name,
                "severity": severity,
                "passed": passed,
                "failed_rows": int(failed),
            })
    return results, stop_load
