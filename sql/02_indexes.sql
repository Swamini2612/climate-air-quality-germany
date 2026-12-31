CREATE INDEX IF NOT EXISTS idx_weather_date_city ON fact_weather_daily(date_key, city_id);
CREATE INDEX IF NOT EXISTS idx_weather_city_year ON fact_weather_daily(city_id, date_key);
CREATE INDEX IF NOT EXISTS idx_air_hour_city_ts ON fact_air_hourly(city_id, ts_utc);
CREATE INDEX IF NOT EXISTS idx_air_daily_date_city ON fact_air_daily(date_key, city_id);
