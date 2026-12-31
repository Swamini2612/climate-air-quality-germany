from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

PAGES = [
    "Overview",
    "Heatwave Calendar",
    "Warming Stripes",
    "City Comparison",
    "Air Quality",
    "Weather vs Pollution",
    "Data Health",
]
PAGE_ICONS = {
    "Overview": "🌍",
    "Heatwave Calendar": "☀️",
    "Warming Stripes": "🌡️",
    "City Comparison": "🏙️",
    "Air Quality": "💨",
    "Weather vs Pollution": "🔎",
    "Data Health": "🩺",
}
PLOTLY_CONFIG = {"displayModeBar": True, "displaylogo": False, "scrollZoom": True}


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


def style_chart(fig, key: str) -> None:
    fig.update_layout(
        template="plotly_white",
        margin=dict(l=12, r=12, t=58, b=12),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", color="#243447"),
        title=dict(font=dict(size=19, color="#183B56")),
        hoverlabel=dict(bgcolor="#183B56", font_color="white"),
    )
    st.plotly_chart(
        fig,
        width="stretch",
        config=PLOTLY_CONFIG,
        key=key,
    )


def download_csv(frame: pd.DataFrame, filename: str, key: str) -> None:
    st.download_button(
        "⬇ Download data",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv",
        key=key,
    )


st.set_page_config(
    page_title="Germany Climate & Air Quality",
    page_icon="🌍",
    layout="wide",
)
st.markdown(
    """
    <style>
    .block-container {max-width: 1480px; padding-top: 1.7rem; padding-bottom: 3rem;}
    [data-testid="stAppViewContainer"] {background: #f5f8fc;}
    [data-testid="stHeader"] {background: rgba(245,248,252,.85);}
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #edf5f8 0%, #f7f9fc 100%);
        border-right: 1px solid #dce6ee;
    }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #ffffff 0%, #f4f9fc 100%);
        border: 1px solid #dce8f0;
        border-radius: 16px;
        padding: 18px 20px;
        box-shadow: 0 5px 18px rgba(24,59,86,.06);
    }
    [data-testid="stMetricLabel"] {color: #557184;}
    [data-testid="stMetricValue"] {color: #183b56;}
    .hero {
        background: linear-gradient(115deg, #123b55 0%, #167d86 58%, #61a98e 100%);
        padding: 30px 34px;
        border-radius: 22px;
        color: white;
        margin: 0 0 24px 0;
        box-shadow: 0 12px 30px rgba(18,59,85,.16);
    }
    .hero .eyebrow {font-size: .76rem; letter-spacing: .16em; font-weight: 700; opacity: .8;}
    .hero h1 {color: white; font-size: 2.15rem; margin: .25rem 0 .4rem 0;}
    .hero p {color: #e4f2f2; font-size: 1rem; margin: 0; max-width: 760px;}
    .section-label {
        color: #167d86; font-size: .72rem; font-weight: 700;
        letter-spacing: .13em; text-transform: uppercase; margin-bottom: -.5rem;
    }
    div.stButton > button, div.stDownloadButton > button {
        border-radius: 10px; border: 1px solid #c9dce6; color: #183b56;
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        border-color: #167d86; color: #116c74;
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    """
    <div class="hero">
      <div class="eyebrow">GERMANY · 16 STATE CAPITALS</div>
      <h1>Climate &amp; Air Quality Explorer</h1>
      <p>Explore local weather, heat events, and air quality across Germany.
      Choose a view and adjust the year range to uncover patterns.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    city_rows = query("SELECT city_id, city_name FROM dim_city ORDER BY city_name")
    year_rows = query("""
        SELECT DISTINCT EXTRACT(YEAR FROM date_key)::INT AS year
        FROM fact_weather_daily ORDER BY year
    """)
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
years = [int(year) for year in year_rows["year"].dropna().tolist()]
if not years:
    st.warning("Weather data is not loaded. Run python -m src.pipeline --mode full first.")
    st.stop()

with st.sidebar:
    st.markdown("## 🌿 Explore")
    page = st.radio(
        "Dashboard",
        PAGES,
        format_func=lambda item: f"{PAGE_ICONS[item]}  {item}",
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("### Filters")
    selected_city = st.selectbox("City", city_names)
    year_range = st.select_slider(
        "Year range",
        options=years,
        value=(years[0], years[-1]),
        help="Drag either handle to focus the dashboard on selected years.",
    )
    if st.button("↻ Refresh from database", width="stretch"):
        st.cache_data.clear()
        st.rerun()
    st.caption("Weather and air-quality data · Open-Meteo")

if isinstance(year_range, tuple):
    start_year, end_year = year_range
else:
    start_year = end_year = year_range
start_date = date(int(start_year), 1, 1)
end_date = date(int(end_year), 12, 31)
period_params = {"start_date": start_date, "end_date": end_date}

st.caption(f"Showing data for **{start_year}–{end_year}** · City focus: **{selected_city}**")

try:
    if page == "Overview":
        hottest = query("""
            SELECT c.city_name, w.date_key, w.temp_max_c
            FROM fact_weather_daily w JOIN dim_city c ON c.city_id=w.city_id
            WHERE w.temp_max_c IS NOT NULL
              AND w.date_key BETWEEN :start_date AND :end_date
            ORDER BY w.temp_max_c DESC LIMIT 1
        """, period_params)
        if hottest.empty:
            st.warning("Weather data is not loaded. Run the pipeline first.")
            st.stop()
        heatwaves = query("""
            WITH hot AS (
              SELECT city_id, date_key,
                     date_key - (ROW_NUMBER() OVER (PARTITION BY city_id ORDER BY date_key))::INT island
              FROM fact_weather_daily
              WHERE temp_max_c >= 30
                AND date_key BETWEEN :start_date AND :end_date
            ), groups AS (
              SELECT city_id, island, MIN(date_key) start_date,
                     COUNT(*) length
              FROM hot GROUP BY city_id, island
            )
            SELECT COUNT(*) count FROM groups WHERE length >= 3
        """, period_params)
        hot_days = query("""
            SELECT COUNT(*) FILTER (WHERE temp_max_c >= 30) AS count
            FROM fact_weather_daily
            WHERE date_key BETWEEN :start_date AND :end_date
        """, period_params)
        st.markdown('<div class="section-label">At a glance</div>', unsafe_allow_html=True)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Hottest day", f"{hottest.iloc[0]['temp_max_c']:.1f} °C")
        k2.metric("Hot days", f"{hot_days.iloc[0]['count']:,}", help="Days with a maximum temperature of at least 30 °C.")
        k3.metric("Heatwaves", f"{heatwaves.iloc[0]['count']:,}", help="Runs of at least three consecutive days at or above 30 °C.")
        k4.metric("Cities covered", len(city_names))
        st.caption(f"Peak temperature: {hottest.iloc[0]['city_name']} · {hottest.iloc[0]['date_key']}")

        summary = query("""
            SELECT c.city_name,
                   COUNT(*) FILTER (WHERE w.temp_max_c >= 30) hot_days,
                   ROUND(AVG(a.pm25_mean), 2) avg_pm25
            FROM dim_city c
            JOIN fact_weather_daily w ON w.city_id=c.city_id
            LEFT JOIN fact_air_daily a ON a.city_id=w.city_id AND a.date_key=w.date_key
            WHERE w.date_key BETWEEN :start_date AND :end_date
            GROUP BY c.city_name ORDER BY hot_days DESC
        """, period_params)
        left, right = st.columns(2)
        with left:
            fig = px.bar(
                summary,
                x="city_name",
                y="hot_days",
                color="hot_days",
                color_continuous_scale="YlOrRd",
                title="Days reaching 30 °C by city",
                labels={"city_name": "", "hot_days": "Hot days"},
                hover_data={"hot_days": True, "avg_pm25": False},
            )
            fig.update_xaxes(tickangle=-35)
            style_chart(fig, "overview-hot-days")
        with right:
            pm_summary = summary.dropna(subset=["avg_pm25"]).sort_values("avg_pm25")
            fig = px.bar(
                pm_summary,
                x="avg_pm25",
                y="city_name",
                orientation="h",
                color="avg_pm25",
                color_continuous_scale="Teal",
                title="Average PM2.5 by city",
                labels={"city_name": "", "avg_pm25": "PM2.5 (µg/m³)"},
            )
            style_chart(fig, "overview-pm25")
        with st.expander("View and download city summary"):
            st.dataframe(summary, width="stretch", hide_index=True)
            download_csv(summary, "germany-city-summary.csv", "download-overview")

    elif page == "Heatwave Calendar":
        weather = query("""
            SELECT w.date_key, w.temp_max_c
            FROM fact_weather_daily w
            JOIN dim_city c ON c.city_id=w.city_id
            WHERE c.city_name=:city
              AND w.date_key BETWEEN :start_date AND :end_date
            ORDER BY w.date_key
        """, {"city": selected_city, **period_params})
        weather["date_key"] = pd.to_datetime(weather["date_key"])
        heatwaves = query("""
            WITH hot AS (
              SELECT w.city_id, w.date_key,
                     w.date_key - (ROW_NUMBER() OVER (PARTITION BY w.city_id ORDER BY w.date_key))::INT island
              FROM fact_weather_daily w JOIN dim_city c ON c.city_id=w.city_id
              WHERE c.city_name=:city AND w.temp_max_c >= 30
                AND w.date_key BETWEEN :start_date AND :end_date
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
        """, {"city": selected_city, **period_params})
        st.markdown('<div class="section-label">Temperature timeline</div>', unsafe_allow_html=True)
        if weather.empty:
            st.info("No weather observations are available for this city and year range.")
        else:
            fig = px.line(
                weather,
                x="date_key",
                y="temp_max_c",
                title=f"Daily maximum temperature · {selected_city}",
                labels={"temp_max_c": "Temperature (°C)", "date_key": "Date"},
            )
            fig.add_hline(
                y=30,
                line_dash="dash",
                line_color="#e76f51",
                annotation_text="Hot day · 30 °C",
            )
            fig.add_scatter(
                x=weather.loc[weather["temp_max_c"] >= 30, "date_key"],
                y=weather.loc[weather["temp_max_c"] >= 30, "temp_max_c"],
                mode="markers",
                name="Hot days",
                marker=dict(color="#e76f51", size=6),
            )
            fig.update_xaxes(rangeslider_visible=True)
            style_chart(fig, "heatwave-temperature")
            download_csv(weather, "daily-temperature.csv", "download-temperature")
        st.markdown('<div class="section-label">Heatwave events</div>', unsafe_allow_html=True)
        if heatwaves.empty:
            st.info("No 3-day heatwaves were found in this period for the selected city.")
        else:
            st.dataframe(
                heatwaves,
                width="stretch",
                hide_index=True,
                column_config={
                    "length": st.column_config.NumberColumn("Days", format="%d"),
                    "peak_temp": st.column_config.NumberColumn("Peak (°C)", format="%.1f"),
                },
            )
            download_csv(heatwaves, "heatwave-events.csv", "download-heatwaves")

    elif page == "Warming Stripes":
        annual = query("""
            SELECT d.year, AVG(w.temp_mean_c) temperature
            FROM fact_weather_daily w
            JOIN dim_city c ON c.city_id=w.city_id
            JOIN dim_date d ON d.date_key=w.date_key
            WHERE c.city_name=:city
              AND w.date_key BETWEEN :start_date AND :end_date
            GROUP BY d.year ORDER BY d.year
        """, {"city": selected_city, **period_params})
        st.markdown('<div class="section-label">Annual temperature anomaly</div>', unsafe_allow_html=True)
        if annual.empty:
            st.info("No temperature data is available for this city and year range.")
        else:
            annual["anomaly"] = annual["temperature"] - annual["temperature"].mean()
            color_limit = max(float(annual["anomaly"].abs().max()), 0.1)
            stripe = px.bar(
                annual,
                x="year",
                y=[1] * len(annual),
                color="anomaly",
                color_continuous_scale="RdBu_r",
                range_color=(-color_limit, color_limit),
                title=f"Warming stripes · {selected_city}",
                labels={"color": "Anomaly (°C)", "year": "Year"},
                hover_data={"temperature": ":.2f", "anomaly": ":.2f"},
            )
            stripe.update_yaxes(showticklabels=False, title=None)
            stripe.update_layout(coloraxis_colorbar=dict(title="°C"))
            style_chart(stripe, "warming-stripes")
            st.caption("Each stripe is one year; colors show deviation from the selected period's mean.")
            st.line_chart(annual.set_index("year")["temperature"], y_label="Mean temperature (°C)")
            download_csv(annual, "annual-temperature-anomalies.csv", "download-stripes")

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
            WHERE w.date_key BETWEEN :start_date AND :end_date
            GROUP BY c.city_name
        """, period_params)
        metric_labels = {
            "Hot days (≥30 °C)": "hot_days",
            "Total precipitation (mm)": "rain_mm",
            "Total sunshine (hours)": "sunshine_hours",
            "Average PM2.5 (µg/m³)": "pm25",
        }
        controls = st.columns([2, 1])
        selected_cities = controls[0].multiselect(
            "Cities to compare",
            city_names,
            default=city_names,
        )
        metric_label = controls[1].selectbox("Compare using", list(metric_labels))
        metric = metric_labels[metric_label]
        comparison = comparison[comparison["city_name"].isin(selected_cities)]
        if comparison.empty:
            st.info("Select at least one city to display a comparison.")
        else:
            comparison = comparison.dropna(subset=[metric]).sort_values(metric)
            fig = px.bar(
                comparison,
                x=metric,
                y="city_name",
                orientation="h",
                color=metric,
                color_continuous_scale="Teal",
                title=f"{metric_label} · {start_year}–{end_year}",
                labels={"city_name": "", metric: metric_label},
                text_auto=".1f",
            )
            style_chart(fig, "city-comparison")
            with st.expander("View and download comparison data"):
                st.dataframe(comparison, width="stretch", hide_index=True)
                download_csv(comparison, "city-comparison.csv", "download-comparison")

    elif page == "Air Quality":
        pollutant_labels = {
            "PM2.5 daily mean": "pm25_mean",
            "PM10 daily mean": "pm10_mean",
            "NO₂ daily mean": "no2_mean",
            "Ozone maximum 8-hour mean": "o3_max8h",
        }
        pollutant_label = st.selectbox("Pollutant", list(pollutant_labels))
        pollutant = pollutant_labels[pollutant_label]
        data = query(f"""
            SELECT a.date_key, a.{pollutant} value
            FROM fact_air_daily a JOIN dim_city c ON c.city_id=a.city_id
            WHERE c.city_name=:city
              AND a.date_key BETWEEN :start_date AND :end_date
            ORDER BY a.date_key
        """, {"city": selected_city, **period_params})
        threshold_col, info_col = st.columns([1, 2])
        threshold = threshold_col.number_input(
            "Highlight level (µg/m³)",
            min_value=0.0,
            max_value=1000.0,
            value=15.0 if pollutant == "pm25_mean" else 50.0,
            step=1.0,
            help="Change this value to explore days above a level of interest.",
        )
        if pollutant == "pm25_mean":
            info_col.caption("The default 15 µg/m³ line is the WHO 24-hour PM2.5 guideline.")
        else:
            info_col.caption("The dashed line is your selected level, not a health-standard claim.")
        if data.empty:
            st.info("No air-quality observations are available for this city and year range.")
        else:
            data["date_key"] = pd.to_datetime(data["date_key"])
            data["above_level"] = data["value"] > threshold
            metrics = st.columns(3)
            metrics[0].metric("Average", f"{data['value'].mean():.1f} µg/m³")
            metrics[1].metric("Peak", f"{data['value'].max():.1f} µg/m³")
            metrics[2].metric("Days above level", f"{int(data['above_level'].sum()):,}")
            fig = px.line(
                data,
                x="date_key",
                y="value",
                title=f"{pollutant_label} · {selected_city}",
                labels={"date_key": "Date", "value": "Concentration (µg/m³)"},
            )
            fig.add_hline(
                y=threshold,
                line_dash="dash",
                line_color="#e76f51",
                annotation_text=f"Selected level · {threshold:g}",
            )
            style_chart(fig, "air-quality")
            download_csv(data, "air-quality-observations.csv", "download-air")

    elif page == "Weather vs Pollution":
        scatter = query("""
            SELECT w.date_key, w.wind_max_kmh wind, w.precipitation_mm rain,
                   a.pm10_mean pm10, a.pm25_mean pm25
            FROM fact_weather_daily w
            JOIN fact_air_daily a ON a.city_id=w.city_id AND a.date_key=w.date_key
            JOIN dim_city c ON c.city_id=w.city_id
            WHERE c.city_name=:city
              AND w.date_key BETWEEN :start_date AND :end_date
        """, {"city": selected_city, **period_params})
        controls = st.columns(3)
        x_axis = controls[0].radio("Weather variable", ["wind", "rain"], horizontal=True)
        pollutant = controls[1].radio("Pollutant", ["pm10", "pm25"], horizontal=True)
        trendline = controls[2].checkbox("Show trendline", value=True)
        scatter = scatter.dropna(subset=[x_axis, pollutant])
        if scatter.empty:
            st.info("No overlapping weather and air-quality observations are available for this period.")
        else:
            scatter["date_key"] = pd.to_datetime(scatter["date_key"])
            can_fit_trend = trendline and len(scatter) > 1 and scatter[x_axis].nunique() > 1
            fig = px.scatter(
                scatter,
                x=x_axis,
                y=pollutant,
                color=pollutant,
                color_continuous_scale="Teal",
                hover_data={"date_key": True, x_axis: ":.1f", pollutant: ":.1f"},
                trendline="ols" if can_fit_trend else None,
                title=f"{x_axis.title()} vs {pollutant.upper()} · {selected_city}",
                labels={
                    x_axis: f"{x_axis.title()} ({'km/h' if x_axis == 'wind' else 'mm'})",
                    pollutant: f"{pollutant.upper()} (µg/m³)",
                },
                opacity=0.75,
            )
            style_chart(fig, "weather-pollution")
            st.caption(f"{len(scatter):,} matched daily observations · Hover over a point to see its date.")
            download_csv(scatter, "weather-vs-pollution.csv", "download-scatter")

    elif page == "Data Health":
        logs = query("""
            SELECT pipeline_step,status,started_at,finished_at,rows_extracted,rows_loaded,watermark,error_message
            FROM etl_run_log ORDER BY started_at DESC LIMIT 100
        """)
        dq = query("""
            SELECT rule_name,table_name,severity,passed,failed_rows,checked_at
            FROM dq_results ORDER BY checked_at DESC LIMIT 500
        """)
        run_metrics = st.columns(3)
        run_metrics[0].metric("Recent pipeline runs", len(logs))
        run_metrics[1].metric("Successful runs", int((logs["status"] == "SUCCESS").sum()))
        run_metrics[2].metric("Failed runs", int((logs["status"] == "FAILED").sum()))
        log_tab, quality_tab = st.tabs(["Pipeline runs", "Quality checks"])
        with log_tab:
            st.dataframe(logs, width="stretch", hide_index=True)
            download_csv(logs, "pipeline-run-log.csv", "download-logs")
        with quality_tab:
            severities = sorted(dq["severity"].dropna().unique().tolist())
            selected_severities = st.multiselect(
                "Severity",
                severities,
                default=severities,
            )
            dq_view = dq[dq["severity"].isin(selected_severities)]
            checks = st.columns(3)
            checks[0].metric("Checks shown", len(dq_view))
            checks[1].metric("Passed", int(dq_view["passed"].sum()))
            checks[2].metric("Failed", int((~dq_view["passed"]).sum()))
            st.dataframe(dq_view, width="stretch", hide_index=True)
            download_csv(dq_view, "data-quality-checks.csv", "download-quality")
except Exception as error:
    st.error(
        "Database is unavailable or schema has not been loaded. "
        "Start Docker, run the SQL schema, and execute python -m src.pipeline."
    )
    st.caption(str(error))

st.divider()
st.caption("Source: Open-Meteo.com")
