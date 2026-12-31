from __future__ import annotations

import json
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

import requests

from src.cities import CITIES, City
from src.config import RAW_DIR

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
DAILY = (
    "temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
    "precipitation_sum,wind_speed_10m_max,sunshine_duration"
)
HOURLY = "pm10,pm2_5,nitrogen_dioxide,ozone"


def plan_requests(mode: str = "full") -> list[tuple[City, str, str, str]]:
    """Return every API request before any network call is made."""
    today = date.today()
    plan: list[tuple[City, str, str, str]] = []
    if mode == "incremental":
        start = (today - timedelta(days=10)).isoformat()
        end = today.isoformat()
        for city in CITIES:
            plan.append((city, "weather", start, end))
            plan.append((city, "air", start, end))
        return plan

    for city in CITIES:
        for year in range(2015, 2026):
            start = f"{year}-01-01"
            end = f"{year}-12-31"
            plan.append((city, "weather", start, end))

    air_periods = [(2022, "08-01", "12-31")]
    for year in range(2023, 2026):
        air_periods.append((year, "01-01", "12-31"))
    for city in CITIES:
        for year, start_suffix, end_suffix in air_periods:
            plan.append(
                (city, "air", f"{year}-{start_suffix}", f"{year}-{end_suffix}")
            )
    return plan


def get_json(url: str, params: dict, retries: int = 5):
    """GET JSON with retry/backoff; never raises beyond the retry loop."""
    for attempt in range(retries):
        try:
            response = requests.get(url, params=params, timeout=60)
            if response.status_code == 429:
                time.sleep(10 * (2**attempt))
                continue
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as error:
            print(f"Attempt {attempt + 1} failed: {error}")
            time.sleep(2**attempt)
        finally:
            time.sleep(1)
    return None


def raw_filename(city: City, source: str, start: str, end: str) -> Path:
    period = f"{start}_{end}" if start[:4] != end[:4] or start[:7] != end[:7] else start[:4]
    return RAW_DIR / f"{source}_{city.city_name}_{period}.json"


def extract_request(city: City, source: str, start: str, end: str) -> Path | None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    target = raw_filename(city, source, start, end)
    if target.exists():
        return target

    if source == "weather":
        url, fields = ARCHIVE_URL, {"daily": DAILY}
    else:
        url, fields = AIR_URL, {"hourly": HOURLY}

    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "start_date": start,
        "end_date": end,
        "timezone": "UTC",
        **fields,
    }
    data = get_json(url, params)
    if data:
        target.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return target
    return None


def run_extraction(mode: str = "full") -> list[Path]:
    plan = plan_requests(mode)
    print(f"Request plan: {len(plan)} calls")
    saved: list[Path] = []
    for city, source, start, end in plan:
        target = extract_request(city, source, start, end)
        if target:
            saved.append(target)
    return saved
