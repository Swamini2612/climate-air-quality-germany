from src.cities import CITIES
from src.extract.openmeteo import plan_requests


def test_request_plan_full_count():
    plan = plan_requests("full")
    assert len(plan) == 240


def test_request_plan_has_all_cities():
    plan = plan_requests("full")
    weather = [city.city_name for city, source, _, _ in plan if source == "weather"]
    assert set(weather) == {city.city_name for city in CITIES}


def test_request_plan_incremental_count():
    plan = plan_requests("incremental")
    assert len(plan) == 32


def test_request_plan_air_starts_after_2022_08_01():
    plan = plan_requests("full")
    air_starts = [
        start for city, source, start, end in plan
        if source == "air" and city.city_id == 1
    ]
    assert air_starts[0] == "2022-08-01"
