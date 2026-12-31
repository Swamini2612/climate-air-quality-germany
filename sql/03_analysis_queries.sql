-- 1. Per city and year climate summary
SELECT c.city_name, d.year,
       ROUND(AVG(w.temp_mean_c), 2) AS avg_temp_c,
       COUNT(*) FILTER (WHERE w.temp_max_c >= 30) AS hot_days,
       COUNT(*) FILTER (WHERE w.temp_max_c >= 25) AS summer_days,
       COUNT(*) FILTER (WHERE w.temp_min_c < 0) AS frost_days,
       ROUND(SUM(COALESCE(w.precipitation_mm, 0)), 2) AS total_rain_mm
FROM fact_weather_daily w
JOIN dim_city c ON c.city_id = w.city_id
JOIN dim_date d ON d.date_key = w.date_key
GROUP BY c.city_name, d.year
ORDER BY c.city_name, d.year;

-- 2. 20 hottest observations
SELECT c.city_name, w.date_key, w.temp_max_c
FROM fact_weather_daily w JOIN dim_city c ON c.city_id = w.city_id
ORDER BY w.temp_max_c DESC NULLS LAST
LIMIT 20;

-- 3. Decade-half averages and difference
WITH annual AS (
  SELECT city_id,
         CASE WHEN d.year BETWEEN 2015 AND 2019 THEN '2015-2019'
              ELSE '2020-2025' END AS period,
         AVG(w.temp_mean_c) AS avg_temp
  FROM fact_weather_daily w JOIN dim_date d ON d.date_key = w.date_key
  GROUP BY city_id,
           CASE WHEN d.year BETWEEN 2015 AND 2019 THEN '2015-2019'
                ELSE '2020-2025' END
), pivoted AS (
  SELECT city_id,
         MAX(avg_temp) FILTER (WHERE period = '2015-2019') AS early_temp,
         MAX(avg_temp) FILTER (WHERE period = '2020-2025') AS late_temp
  FROM annual GROUP BY city_id
)
SELECT c.city_name, ROUND(p.early_temp, 2) AS early_temp,
       ROUND(p.late_temp, 2) AS late_temp,
       ROUND(p.late_temp - p.early_temp, 2) AS difference_c
FROM pivoted p JOIN dim_city c ON c.city_id = p.city_id
ORDER BY difference_c DESC;

-- 4. Hot days per summer and summer winner
SELECT d.year, SUM(COUNT(*) FILTER (WHERE w.temp_max_c >= 30)) AS hot_days
FROM fact_weather_daily w JOIN dim_date d ON d.date_key = w.date_key
WHERE d.meteorological_season = 'summer'
GROUP BY d.year
ORDER BY hot_days DESC;

-- 5. Monthly climate table (replace Berlin with a city parameter in app)
SELECT d.month,
       ROUND(AVG(w.temp_max_c), 2) AS avg_max_c,
       ROUND(AVG(w.temp_min_c), 2) AS avg_min_c,
       ROUND(AVG(w.precipitation_mm), 2) AS avg_rain_mm
FROM fact_weather_daily w
JOIN dim_city c ON c.city_id = w.city_id
JOIN dim_date d ON d.date_key = w.date_key
WHERE c.city_name = 'Berlin'
GROUP BY d.month ORDER BY d.month;

-- 6. City with largest average daily temperature range
SELECT c.city_name, ROUND(AVG(w.temp_max_c - w.temp_min_c), 2) AS avg_range_c
FROM fact_weather_daily w JOIN dim_city c ON c.city_id = w.city_id
GROUP BY c.city_name
ORDER BY avg_range_c DESC;

-- 7. Heatwaves as gaps-and-islands
WITH hot AS (
  SELECT city_id, date_key,
         date_key - (ROW_NUMBER() OVER (PARTITION BY city_id ORDER BY date_key))::INT AS island
  FROM fact_weather_daily
  WHERE temp_max_c >= 30
), grouped AS (
  SELECT city_id, island, MIN(date_key) AS start_date, MAX(date_key) AS end_date,
         COUNT(*) AS length,
         MAX(w.temp_max_c) AS peak_temp
  FROM hot h JOIN fact_weather_daily w
    ON w.city_id = h.city_id AND w.date_key = h.date_key
  GROUP BY city_id, island
)
SELECT c.city_name, g.start_date, g.end_date, g.length, g.peak_temp
FROM grouped g JOIN dim_city c ON c.city_id = g.city_id
WHERE g.length >= 3
ORDER BY c.city_name, g.start_date;

-- 8. Longest heatwave per year across cities
WITH hot AS (
  SELECT city_id, date_key,
         date_key - (ROW_NUMBER() OVER (PARTITION BY city_id ORDER BY date_key))::INT AS island
  FROM fact_weather_daily WHERE temp_max_c >= 30
), heatwaves AS (
  SELECT h.city_id, h.island, MIN(h.date_key) AS start_date,
         COUNT(*) AS length
  FROM hot h GROUP BY h.city_id, h.island
), ranked AS (
  SELECT c.city_name, EXTRACT(YEAR FROM start_date)::INT AS year,
         length,
         ROW_NUMBER() OVER (
           PARTITION BY EXTRACT(YEAR FROM start_date)
           ORDER BY length DESC, c.city_name
         ) AS rn
  FROM heatwaves h JOIN dim_city c ON c.city_id = h.city_id
)
SELECT year, city_name, length
FROM ranked WHERE rn = 1 ORDER BY year;

-- 9. Warming trend: REGR_SLOPE annual mean vs year fraction
WITH annual AS (
  SELECT w.city_id, d.year,
         AVG(w.temp_mean_c) AS annual_mean,
         d.year + 0.5 AS year_fraction
  FROM fact_weather_daily w JOIN dim_date d ON d.date_key = w.date_key
  GROUP BY w.city_id, d.year
), trends AS (
  SELECT city_id, REGR_SLOPE(annual_mean, year_fraction) AS degrees_per_year
  FROM annual GROUP BY city_id
)
SELECT c.city_name,
       ROUND(degrees_per_year, 4) AS degrees_per_year,
       ROUND(degrees_per_year * 10, 3) AS degrees_per_decade
FROM trends JOIN dim_city c ON c.city_id = trends.city_id
ORDER BY degrees_per_decade DESC;

-- 10. PM2.5 guideline exceedance days
SELECT c.city_name, d.year,
       COUNT(*) FILTER (WHERE a.pm25_mean > 15) AS exceedance_days
FROM fact_air_daily a
JOIN dim_city c ON c.city_id = a.city_id
JOIN dim_date d ON d.date_key = a.date_key
GROUP BY c.city_name, d.year
ORDER BY c.city_name, d.year;

-- 11. Rolling 8-hour ozone mean and daily maximum
WITH rolling AS (
  SELECT city_id, ts_utc,
         AVG(o3_ugm3) OVER (
           PARTITION BY city_id ORDER BY ts_utc
           ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
         ) AS o3_roll8h
  FROM fact_air_hourly
)
SELECT city_id, (ts_utc AT TIME ZONE 'UTC')::date AS date_key,
       MAX(o3_roll8h) AS o3_max8h
FROM rolling
GROUP BY city_id, (ts_utc AT TIME ZONE 'UTC')::date
ORDER BY city_id, date_key;

-- 12a. Correlation of wind and PM10
SELECT c.city_name,
       CORR(w.wind_max_kmh, a.pm10_mean) AS wind_pm10_correlation
FROM fact_weather_daily w
JOIN fact_air_daily a ON a.city_id = w.city_id AND a.date_key = w.date_key
JOIN dim_city c ON c.city_id = w.city_id
GROUP BY c.city_name
ORDER BY wind_pm10_correlation;

-- 12b. PM10 on rain vs dry days
SELECT c.city_name,
       ROUND(AVG(a.pm10_mean) FILTER (WHERE w.precipitation_mm >= 1), 2) AS rain_pm10,
       ROUND(AVG(a.pm10_mean) FILTER (WHERE w.precipitation_mm < 1), 2) AS dry_pm10
FROM fact_weather_daily w
JOIN fact_air_daily a ON a.city_id = w.city_id AND a.date_key = w.date_key
JOIN dim_city c ON c.city_id = w.city_id
GROUP BY c.city_name
ORDER BY c.city_name;

-- 13. Hot vs mild ozone burden
SELECT c.city_name,
       ROUND(AVG(a.o3_max8h) FILTER (WHERE w.temp_max_c >= 30), 2) AS hot_ozone,
       ROUND(AVG(a.o3_max8h) FILTER (WHERE w.temp_max_c < 25), 2) AS mild_ozone
FROM fact_weather_daily w
JOIN fact_air_daily a ON a.city_id = w.city_id AND a.date_key = w.date_key
JOIN dim_city c ON c.city_id = w.city_id
GROUP BY c.city_name
ORDER BY c.city_name;

-- 14. Combined burden z-scores
WITH metrics AS (
  SELECT c.city_id, c.city_name,
         COUNT(*) FILTER (WHERE w.temp_max_c >= 30)::NUMERIC AS hot_days,
         AVG(a.pm25_mean) AS avg_pm25
  FROM dim_city c
  JOIN fact_weather_daily w ON w.city_id = c.city_id
  JOIN fact_air_daily a ON a.city_id = w.city_id AND a.date_key = w.date_key
  GROUP BY c.city_id, c.city_name
), z AS (
  SELECT *,
         (hot_days - AVG(hot_days) OVER ()) / NULLIF(STDDEV_POP(hot_days) OVER (), 0) AS hot_z,
         (avg_pm25 - AVG(avg_pm25) OVER ()) / NULLIF(STDDEV_POP(avg_pm25) OVER (), 0) AS pm25_z
  FROM metrics
)
SELECT city_name, ROUND((hot_z + pm25_z) / 2, 3) AS combined_burden_z
FROM z
ORDER BY combined_burden_z DESC;

-- 15. Air-quality hour completeness per city and month
WITH monthly AS (
  SELECT city_id, date_trunc('month', ts_utc) AS month,
         COUNT(*)::NUMERIC AS present_hours,
         EXTRACT(DAY FROM (date_trunc('month', ts_utc) + INTERVAL '1 month'
                           - INTERVAL '1 day')) * 24 AS expected_hours
  FROM fact_air_hourly
  GROUP BY city_id, date_trunc('month', ts_utc)
)
SELECT c.city_name, month,
       ROUND(present_hours * 100.0 / expected_hours, 2) AS completeness_pct
FROM monthly m JOIN dim_city c ON c.city_id = m.city_id
ORDER BY c.city_name, month;

-- 16. Data-health evidence
SELECT pipeline_step, status, started_at, finished_at, rows_extracted, rows_loaded
FROM etl_run_log
ORDER BY started_at DESC
LIMIT 100;
