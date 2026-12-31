from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@st.cache_resource
def get_engine():
    return create_engine(
        os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg2://analyst:change_me@localhost:5432/capstone",
        )
    )


@st.cache_data(ttl=300)
def query(sql: str, params: dict | None = None) -> pd.DataFrame:
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


st.set_page_config(
    page_title="Climate and Air Quality Germany",
    page_icon=":thermometer:",
    layout="wide",
)
st.title("Climate and Air Quality Germany")

page = st.sidebar.radio(
    "Page",
    [
        "Overview",
        "Heatwave Calendar",
        "Warming Stripes",
        "City Comparison",
        "Air Quality",
        "Weather vs Pollution",
        "Data Health",
    ],
)

try:
    city_rows = query("SELECT city_id, city_name FROM dim_city ORDER BY city_name")
except Exception as error:
    st.error(
        "Database connection failed. Start PostgreSQL and run the pipeline "
        "before starting Streamlit."
    )
    st.code(
        "docker compose up -d\n"
        "copy .env.example .env\n"
        "python -m src.pipeline --mode full",
        language="powershell",
    )
    st.caption(str(error))
    st.stop()

city_names = city_rows["city_name"].tolist()
if not city_names:
    st.warning("No cities found. Run python -m src.pipeline --mode full first.")
    st.stop()
selected_city = st.sidebar.selectbox("City", city_names)

try:
    if page == "Overview":
        hottest = query("""
            SELECT c.city_name, w.date_key, w.temp_max_c
            FROM fact_weather_daily w JOIN dim_city c ON c.city_id=w.city_id
            ORDER BY w.temp_max_c DESC LIMIT 1
        """)
        if hottest.empty:
            st.warning("Weather data is not loaded. Run the pipeline first.")
            st.stop()
        heatwaves = query("""
            WITH hot AS (
              SELECT city_id, date_key,
                     date_key - (ROW_NUMBER() OVER (PARTITION BY city_id ORDER BY date_key))::INT island
              FROM fact_weather_daily WHERE temp_max_c >= 30
            ), groups AS (
              SELECT city_id, island, MIN(date_key) start_date,
                     COUNT(*) length
              FROM hot GROUP BY city_id, island
            )
            SELECT COUNT(*) count FROM groups WHERE length >= 3
        """)
        k1, k2, k3 = st.columns(3)
        k1.metric("Hottest recorded day", f"{hottest.iloc[0]['temp_max_c']:.1f} C")
        k2.metric("Heatwaves", f"{heatwaves.iloc[0]['count']:,}")
        k3.metric("Cities covered", len(city_names))
        st.caption(f"{hottest.iloc[0]['city_name']} on {hottest.iloc[0]['date_key']}")

        summary = query("""
            SELECT c.city_name,
                   COUNT(*) FILTER (WHERE w.temp_max_c >= 30) hot_days,
                   ROUND(AVG(a.pm25_mean), 2) avg_pm25
            FROM dim_city c
            JOIN fact_weather_daily w ON w.city_id=c.city_id
            LEFT JOIN fact_air_daily a ON a.city_id=w.city_id AND a.date_key=w.date_key
            GROUP BY c.city_name ORDER BY hot_days DESC
        """)
        st.plotly_chart(
            px.bar(summary, x="city_name", y="hot_days", title="Hot days by city"),
            use_container_width=True,
        )

    elif page == "Heatwave Calendar":
        weather = query("""
            SELECT w.date_key, w.temp_max_c
            FROM fact_weather_daily w
            JOIN dim_city c ON c.city_id=w.city_id
            WHERE c.city_name=:city
            ORDER BY w.date_key
        """, {"city": selected_city})
        weather["date_key"] = pd.to_datetime(weather["date_key"])
        heatwaves = query("""
            WITH hot AS (
              SELECT w.city_id, w.date_key,
                     w.date_key - (ROW_NUMBER() OVER (PARTITION BY w.city_id ORDER BY w.date_key))::INT island
              FROM fact_weather_daily w JOIN dim_city c ON c.city_id=w.city_id
              WHERE c.city_name=:city AND w.temp_max_c >= 30
            ), g AS (
              SELECT h.city_id, h.island, MIN(h.date_key) start_date,
                     MAX(h.date_key) end_date, COUNT(*) length,
                     MAX(w.temp_max_c) peak_temp
              FROM hot h JOIN fact_weather_daily w
                ON w.city_id=h.city_id AND w.date_key=h.date_key
              GROUP BY h.city_id,h.island
            )
            SELECT start_date,end_date,length,peak_temp
            FROM g WHERE length>=3 ORDER BY start_date
        """, {"city": selected_city})
        st.plotly_chart(
            px.line(weather, x="date_key", y="temp_max_c",
                    title=f"Daily maximum temperature - {selected_city}",
                    labels={"temp_max_c": "Temperature (C)", "date_key": "Date"}),
            use_container_width=True,
        )
        st.subheader("Defined heatwaves")
        st.dataframe(heatwaves, use_container_width=True)

    elif page == "Warming Stripes":
        annual = query("""
            SELECT d.year, AVG(w.temp_mean_c) temperature
            FROM fact_weather_daily w
            JOIN dim_city c ON c.city_id=w.city_id
            JOIN dim_date d ON d.date_key=w.date_key
            WHERE c.city_name=:city
            GROUP BY d.year ORDER BY d.year
        """, {"city": selected_city})
        annual["anomaly"] = annual["temperature"] - annual["temperature"].mean()
        stripe = px.bar(
            annual, x="year", y=[1] * len(annual), color="anomaly",
            color_continuous_scale="RdBu_r",
            title=f"Warming stripes - {selected_city}",
            labels={"color": "Anomaly"},
        )
        stripe.update_yaxes(showticklabels=False, title=None)
        st.plotly_chart(stripe, use_container_width=True)

    elif page == "City Comparison":
        comparison = query("""
            SELECT c.city_name,
                   COUNT(*) FILTER (WHERE w.temp_max_c>=30) hot_days,
                   SUM(w.precipitation_mm) rain_mm,
                   SUM(w.sunshine_hours) sunshine_hours,
                   AVG(a.pm25_mean) pm25
            FROM dim_city c
            JOIN fact_weather_daily w ON w.city_id=c.city_id
            LEFT JOIN fact_air_daily a ON a.city_id=w.city_id AND a.date_key=w.date_key
            GROUP BY c.city_name
        """)
        metric = st.selectbox("Metric", ["hot_days", "rain_mm", "sunshine_hours", "pm25"])
        st.plotly_chart(
            px.bar(comparison.sort_values(metric, ascending=False),
                   x="city_name", y=metric, title=f"{metric} by city"),
            use_container_width=True,
        )

    elif page == "Air Quality":
        pollutant = st.selectbox("Pollutant", ["pm25_mean", "pm10_mean", "no2_mean", "o3_max8h"])
        data = query(f"""
            SELECT a.date_key, a.{pollutant} value
            FROM fact_air_daily a JOIN dim_city c ON c.city_id=a.city_id
            WHERE c.city_name=:city ORDER BY a.date_key
        """, {"city": selected_city})
        fig = px.line(data, x="date_key", y="value",
                      title=f"{pollutant} - {selected_city}")
        if pollutant == "pm25_mean":
            fig.add_hline(y=15, line_dash="dash", line_color="red",
                          annotation_text="WHO guideline: 15 ug/m3")
        st.plotly_chart(fig, use_container_width=True)
        exceedance = data.assign(above=data["value"] > 15 if pollutant == "pm25_mean" else False)
        st.metric("Days above selected threshold", int(exceedance["above"].sum()))

    elif page == "Weather vs Pollution":
        scatter = query("""
            SELECT w.wind_max_kmh wind, w.precipitation_mm rain,
                   a.pm10_mean pm10
            FROM fact_weather_daily w
            JOIN fact_air_daily a ON a.city_id=w.city_id AND a.date_key=w.date_key
            JOIN dim_city c ON c.city_id=w.city_id
            WHERE c.city_name=:city
        """, {"city": selected_city})
        x_axis = st.radio("Weather variable", ["wind", "rain"], horizontal=True)
        st.plotly_chart(
            px.scatter(scatter, x=x_axis, y="pm10",
                       trendline="ols",
                       title=f"{x_axis.title()} vs PM10 - {selected_city}",
                       labels={x_axis: f"{x_axis.title()} ({'km/h' if x_axis=='wind' else 'mm'})",
                               "pm10": "PM10 (ug/m3)"}),
            use_container_width=True,
        )

    elif page == "Data Health":
        logs = query("""
            SELECT pipeline_step,status,started_at,finished_at,rows_extracted,rows_loaded,watermark,error_message
            FROM etl_run_log ORDER BY started_at DESC LIMIT 100
        """)
        dq = query("""
            SELECT rule_name,table_name,severity,passed,failed_rows,checked_at
            FROM dq_results ORDER BY checked_at DESC LIMIT 500
        """)
        st.subheader("ETL run log")
        st.dataframe(logs, use_container_width=True)
        st.subheader("Data-quality results")
        st.dataframe(dq, use_container_width=True)
except Exception as error:
    st.error(
        "Database is unavailable or schema has not been loaded. "
        "Start Docker, run the SQL schema, and execute python -m src.pipeline."
    )
    st.caption(str(error))

st.divider()
st.caption("Source: Open-Meteo.com")
