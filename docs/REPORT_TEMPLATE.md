# Climate and Air Quality Germany - Project Report

## Workflow

1. Start PostgreSQL.
2. Print and approve the request plan.
3. Extract two source grains into raw JSON.
4. Parse daily weather and hourly air data.
5. Upsert dimensions and facts.
6. Run 12 data-quality checks.
7. Refresh `fact_air_daily` in SQL only if ERROR rules pass.
8. Explore the 16 analysis queries and Streamlit dashboard.

## Key definitions

- Heatwave: consecutive run of at least three days with maximum temperature at least 30 C.
- PM2.5 day: daily mean greater than 15 ug/m3.
- Ozone metric: maximum 8-hour rolling mean.
- Air completeness: at least 18 hourly values for a daily mean and 90 percent of expected hours for a city-month.

## Honest trend statement

Eleven years is useful for describing a short historical sample, but it is too short
to establish a climate trend or separate structural warming from natural variability.
At least 30 years is a more conventional climate normal/trend horizon.

## EXPLAIN ANALYZE evidence

Run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT city_id,
       (ts_utc AT TIME ZONE 'UTC')::date AS date_key,
       MAX(rolling_o3) AS o3_max8h
FROM (
  SELECT city_id, ts_utc,
         AVG(o3_ugm3) OVER (
           PARTITION BY city_id ORDER BY ts_utc
           ROWS BETWEEN 7 PRECEDING AND CURRENT ROW
         ) rolling_o3
  FROM fact_air_hourly
) q
GROUP BY city_id, (ts_utc AT TIME ZONE 'UTC')::date;
```

Paste actual `Execution Time` before and after `02_indexes.sql` here. Also paste
screenshots of `etl_run_log` and `dq_results`.

## Challenges

- Different weather and air-quality history lengths
- Hourly-to-daily completeness rules
- UTC timestamps
- Revised incremental observations
- API request budget and missing model/sensor values

## Findings

Populate this section after the full load with the hottest day, longest
heatwave, strongest warming city, highest PM2.5 burden, and one weather/pollution
finding. Do not report a result that was not produced by the SQL warehouse.
