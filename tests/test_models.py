from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from support import BERLIN, NOW, payload, report

from klima.models import AirQuality, Forecast, Place


def test_place_survives_a_round_trip() -> None:
    assert Place.from_payload(BERLIN.to_payload()) == BERLIN


def test_place_reads_history_written_by_version_1() -> None:
    old = {"label": "Berlin, Germany (DE)", "latitude": 52.5, "longitude": 13.4, "timezone": "auto"}
    place = Place.from_payload(old)
    assert place is not None
    assert place.name == "Berlin, Germany (DE)"


@pytest.mark.parametrize("raw", [None, "x", {}, {"latitude": "52", "longitude": 13.4}])
def test_place_without_coordinates_is_rejected(raw: object) -> None:
    assert Place.from_payload(raw) is None


def test_place_labels() -> None:
    assert BERLIN.label == "Berlin, Germany"
    assert BERLIN.area == "Land Berlin, Germany"
    assert Place("Tokyo", 0, 0, country="Japan", region="Tokyo").area == "Japan"
    assert Place("Atlantis", 0, 0).label == "Atlantis"


def test_local_time_is_the_citys_not_the_machines() -> None:
    tokyo = Forecast.from_payload(payload("Asia/Tokyo")["forecast"])
    assert tokyo.local_time(NOW) == datetime(2026, 5, 4, 21, 27)


def test_local_time_falls_back_to_the_offset_for_unknown_zones() -> None:
    forecast = Forecast.from_payload({"timezone": "Not/AZone", "utc_offset_seconds": 3600})
    assert forecast.local_time(NOW) == datetime(2026, 5, 4, 13, 27)


def test_upcoming_hours_start_with_the_hour_in_progress() -> None:
    hours = report().forecast.upcoming_hours(NOW, 25)
    assert hours[0].time == datetime(2026, 5, 4, 14)
    assert len(hours) == 25


def test_stale_forecast_drops_days_that_are_over() -> None:
    days = report().forecast.upcoming_days(NOW + timedelta(days=2))
    assert len(days) == 5
    assert f"{days[0].date}" == "2026-05-06"


def test_daytime_follows_the_citys_sun() -> None:
    forecast = report().forecast
    assert forecast.is_daytime(NOW)
    assert not forecast.is_daytime(datetime(2026, 5, 4, 20, 0, tzinfo=UTC))


def test_daytime_without_a_usable_sunrise_uses_the_api_flag() -> None:
    assert not Forecast.from_payload({"current": {"is_day": 0}}).is_daytime(NOW)
    assert Forecast.from_payload({}).is_daytime(NOW)


def test_malformed_forecasts_become_missing_values() -> None:
    forecast = Forecast.from_payload(
        {
            "current": {"temperature_2m": None, "weather_code": "wet", "cloud_cover": True},
            "hourly": {"time": ["2026-05-04T00:00", "bad", None], "temperature_2m": [None]},
            "daily": {"time": "nope"},
        }
    )
    assert forecast.current.temperature is None
    assert forecast.current.code == -1
    assert forecast.current.cloud_cover is None
    assert [hour.temperature for hour in forecast.hours] == [None]
    assert forecast.days == ()


def test_air_quality_tolerates_absence() -> None:
    assert AirQuality.from_payload(None) == AirQuality()
    assert AirQuality.from_payload({"current": {"us_aqi": 42}}).us_aqi == 42


def test_todays_rain_is_what_is_left_of_today() -> None:
    morning = report(chances=[90] * 10 + [0] * 158)
    today, tomorrow, *_ = morning.forecast.upcoming_days(NOW)
    assert (today.rain_chance, today.code) == (0, 2)
    assert tomorrow.code == 3, "later days keep their own headline"
