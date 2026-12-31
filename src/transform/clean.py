from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import pandas as pd

from src.cities import CITIES


def parse_weather_file(path: Path, city_id: int) -> pd.DataFrame:
    payload = json.loads(path.read_text(encoding="utf-8"))
    daily = payload.get("daily")
    if not daily:
        return pd.DataFrame()
    frame = pd.DataFrame(daily)
    if "time" not in frame:
        raise ValueError(f"No weather time field in {path}")
    frame["city_id"] = city_id
    frame["date_key"] = pd.to_datetime(frame["time"], utc=True).dt.tz_localize(None).dt.date
    frame = frame.rename(
        columns={
            "temperature_2m_max": "temp_max_c",
            "temperature_2m_min": "temp_min_c",
            "temperature_2m_mean": "temp_mean_c",
            "precipitation_sum": "precipitation_mm",
            "wind_speed_10m_max": "wind_max_kmh",
            "sunshine_duration": "sunshine_hours",
        }
    )
    if "sunshine_hours" in frame:
        frame["sunshine_hours"] = frame["sunshine_hours"] / 3600.0
    columns = [
        "city_id", "date_key", "temp_max_c", "temp_min_c", "temp_mean_c",
        "precipitation_mm", "wind_max_kmh", "sunshine_hours",
    ]
    return frame.reindex(columns=columns).drop_duplicates(
        subset=["city_id", "date_key"]
    )


def parse_air_file(path: Path, city_id: int) -> pd.DataFrame:
    payload = json.loads(path.read_text(encoding="utf-8"))
    hourly = payload.get("hourly")
    if not hourly:
        return pd.DataFrame()
    frame = pd.DataFrame(hourly)
    if "time" not in frame:
        raise ValueError(f"No air time field in {path}")
    frame["city_id"] = city_id
    frame["ts_utc"] = pd.to_datetime(frame["time"], utc=True)
    frame = frame.rename(
        columns={
            "pm10": "pm10_ugm3",
            "pm2_5": "pm25_ugm3",
            "nitrogen_dioxide": "no2_ugm3",
            "ozone": "o3_ugm3",
        }
    )
    columns = ["city_id", "ts_utc", "pm10_ugm3", "pm25_ugm3", "no2_ugm3", "o3_ugm3"]
    return frame.reindex(columns=columns).drop_duplicates(
        subset=["city_id", "ts_utc"]
    )


def all_weather_frames(raw_dir: Path) -> pd.DataFrame:
    frames = []
    for city in CITIES:
        for path in raw_dir.glob(f"weather_{city.city_name}_*.json"):
            frames.append(parse_weather_file(path, city.city_id))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def all_air_frames(raw_dir: Path) -> pd.DataFrame:
    frames = []
    for city in CITIES:
        for path in raw_dir.glob(f"air_{city.city_name}_*.json"):
            frames.append(parse_air_file(path, city.city_id))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
