import json
from pathlib import Path

import pandas as pd
import pytest

from src.transform.clean import parse_air_file, parse_weather_file


def test_parse_weather_units(tmp_path: Path):
    payload = {
        "daily": {
            "time": ["2024-01-01", "2024-01-02"],
            "temperature_2m_max": [5.0, 6.0],
            "temperature_2m_min": [-1.0, 0.0],
            "temperature_2m_mean": [2.0, 3.0],
            "precipitation_sum": [1.5, None],
            "wind_speed_10m_max": [20.0, 18.0],
            "sunshine_duration": [3600.0, 7200.0],
        }
    }
    path = tmp_path / "weather.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    frame = parse_weather_file(path, 1)
    assert len(frame) == 2
    assert frame.iloc[0]["sunshine_hours"] == 1.0
    assert frame.iloc[1]["sunshine_hours"] == 2.0


def test_parse_weather_deduplicates_keys(tmp_path: Path):
    payload = {"daily": {"time": ["2024-01-01", "2024-01-01"], "temperature_2m_max": [1, 2]}}
    path = tmp_path / "weather.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    frame = parse_weather_file(path, 1)
    assert len(frame) == 1


def test_parse_air_utc(tmp_path: Path):
    payload = {
        "hourly": {
            "time": ["2024-01-01T00:00", "2024-01-01T01:00"],
            "pm10": [10.0, 11.0],
            "pm2_5": [5.0, 6.0],
            "nitrogen_dioxide": [7.0, 8.0],
            "ozone": [40.0, 41.0],
        }
    }
    path = tmp_path / "air.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    frame = parse_air_file(path, 1)
    assert list(frame.columns)[1] == "ts_utc"
    assert str(frame.iloc[0]["ts_utc"].tzinfo) == "UTC"


def test_parse_air_missing_hourly_returns_empty(tmp_path: Path):
    path = tmp_path / "air.json"
    path.write_text(json.dumps({"reason": "missing"}), encoding="utf-8")
    assert parse_air_file(path, 1).empty


def test_parse_weather_missing_daily_returns_empty(tmp_path: Path):
    path = tmp_path / "weather.json"
    path.write_text(json.dumps({"reason": "missing"}), encoding="utf-8")
    assert parse_weather_file(path, 1).empty


def test_sunshine_missing_is_preserved(tmp_path: Path):
    payload = {"daily": {"time": ["2024-01-01"], "sunshine_duration": [None]}}
    path = tmp_path / "weather.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    frame = parse_weather_file(path, 1)
    assert pd.isna(frame.iloc[0]["sunshine_hours"])


def test_hand_calculated_hot_days():
    frame = pd.DataFrame({"temp_max_c": [29.9, 30.0, 31.0, None]})
    assert int((frame["temp_max_c"] >= 30).sum()) == 2


def test_hand_calculated_8_hour_rolling_ozone():
    values = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0])
    rolling = values.rolling(8, min_periods=8).mean()
    assert rolling.iloc[-1] == 4.5


def test_hand_calculated_pm25_exceedance():
    frame = pd.DataFrame({"pm25_mean": [14.9, 15.0, 15.1, None]})
    assert int((frame["pm25_mean"] > 15).sum()) == 1


def test_hand_calculated_temperature_range():
    frame = pd.DataFrame({"temp_max_c": [30.0, 20.0], "temp_min_c": [20.0, 5.0]})
    assert float((frame["temp_max_c"] - frame["temp_min_c"]).mean()) == 12.5
