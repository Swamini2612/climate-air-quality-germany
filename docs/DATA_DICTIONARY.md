# Data Dictionary

| Table | Column | Meaning |
|---|---|---|
| dim_city | city_id | Stable small integer key |
| dim_city | city_name, state_name | City and federal state |
| dim_city | latitude, longitude | API coordinate used for collection |
| dim_city | elevation_m | Elevation returned by the API, nullable |
| dim_date | date_key | UTC calendar date |
| dim_date | year, month, day_of_year | Calendar components |
| dim_date | meteorological_season | Winter Dec-Feb, spring Mar-May, summer Jun-Aug, autumn Sep-Nov |
| fact_weather_daily | temp_*_c | Daily minimum, mean, and maximum temperature |
| fact_weather_daily | precipitation_mm | Rain and snow water equivalent |
| fact_weather_daily | wind_max_kmh | Daily maximum 10 m wind speed |
| fact_weather_daily | sunshine_hours | Daily sunshine seconds converted to hours |
| fact_air_hourly | ts_utc | Hour represented in UTC |
| fact_air_hourly | pm10_ugm3 | PM10 concentration, micrograms/cubic metre |
| fact_air_hourly | pm25_ugm3 | PM2.5 concentration, micrograms/cubic metre |
| fact_air_hourly | no2_ugm3 | Nitrogen dioxide concentration |
| fact_air_hourly | o3_ugm3 | Ozone concentration |
| fact_air_daily | pm*_mean | Daily mean only with at least 18 hourly values |
| fact_air_daily | o3_max8h | Maximum rolling 8-hour mean for that UTC day |
| fact_air_daily | hours_present | Hour count used to derive the day |

## Definitions

- **Hot day:** `temp_max_c >= 30`
- **Summer day:** `temp_max_c >= 25`
- **Frost day:** `temp_min_c < 0`
- **Heatwave:** at least three consecutive hot days
- **Daily PM2.5 guideline:** mean above 15 micrograms/cubic metre
- **Rain day:** precipitation at least 1 mm
- **Air completeness:** at least 90 percent of calendar hours in a city-month
