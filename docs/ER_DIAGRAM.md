# Entity Relationship Diagram

```mermaid
erDiagram
    dim_city ||--o{ fact_weather_daily : contains
    dim_date ||--o{ fact_weather_daily : dates
    dim_city ||--o{ fact_air_hourly : contains
    dim_city ||--o{ fact_air_daily : contains
    dim_date ||--o{ fact_air_daily : dates
    etl_run_log ||--o{ dq_results : checks

    dim_city {
      smallint city_id PK
      varchar city_name
      varchar state_name
      numeric latitude
      numeric longitude
      numeric elevation_m
    }
    dim_date {
      date date_key PK
      smallint year
      smallint month
      smallint day_of_year
      varchar meteorological_season
    }
    fact_weather_daily {
      smallint city_id PK
      date date_key PK
      numeric temp_max_c
      numeric temp_min_c
      numeric temp_mean_c
      numeric precipitation_mm
      numeric wind_max_kmh
      numeric sunshine_hours
    }
    fact_air_hourly {
      smallint city_id PK
      timestamptz ts_utc PK
      numeric pm10_ugm3
      numeric pm25_ugm3
      numeric no2_ugm3
      numeric o3_ugm3
    }
    fact_air_daily {
      smallint city_id PK
      date date_key PK
      numeric pm10_mean
      numeric pm25_mean
      numeric no2_mean
      numeric o3_max8h
      smallint hours_present
    }
```
