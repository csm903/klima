from __future__ import annotations

import pytest
import requests
import responses
from support import BERLIN, SPRINGFIELDS

from klima.api import (
    AIR_QUALITY_URL,
    FORECAST_URL,
    GEOCODING_URL,
    OpenMeteo,
    WeatherError,
    clear_favourite,
)
from klima.models import Place

PORTLANDS = {
    "results": [
        {"name": "Portland", "latitude": 45.5, "longitude": -122.7, "admin1": "Oregon",
         "country": "United States", "country_code": "US"},
        {"name": "Portland", "latitude": 43.7, "longitude": -70.3, "admin1": "Maine",
         "country": "United States", "country_code": "US"},
        {"name": "broken"},
    ]
}  # fmt: skip


@responses.activate
def test_search_skips_unusable_hits() -> None:
    responses.get(GEOCODING_URL, json=PORTLANDS)
    assert [p.region for p in OpenMeteo().search("Portland")] == ["Oregon", "Maine"]


@responses.activate
def test_search_narrows_by_region_or_country_code() -> None:
    responses.get(GEOCODING_URL, json=PORTLANDS)
    assert [p.region for p in OpenMeteo().search("portland, maine")] == ["Maine"]
    assert "name=portland&" in str(responses.calls[0].request.url)
    assert len(OpenMeteo().search("Portland, us")) == 2
    assert OpenMeteo().search("Portland, France") == []


@responses.activate
def test_search_without_results() -> None:
    responses.get(GEOCODING_URL, json={"generationtime_ms": 0.1})
    assert OpenMeteo().search("Nowhere") == []
    assert OpenMeteo().search("x") == []


@responses.activate
def test_fetch_combines_forecast_and_air() -> None:
    responses.get(FORECAST_URL, json={"current": {}})
    responses.get(AIR_QUALITY_URL, json={"current": {"us_aqi": 1}})
    payload = OpenMeteo().fetch(BERLIN)
    assert payload == {"forecast": {"current": {}}, "air": {"current": {"us_aqi": 1}}}
    assert "timezone=Europe%2FBerlin" in str(responses.calls[0].request.url)


@responses.activate
def test_forecast_survives_missing_air_quality() -> None:
    responses.get(FORECAST_URL, json={})
    responses.get(AIR_QUALITY_URL, status=500)
    assert OpenMeteo().fetch(BERLIN)["air"] is None


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ({"body": requests.ConnectionError("Max retries [Errno 101]")}, "check your connection"),
        ({"body": requests.Timeout()}, "too long"),
        ({"status": 429}, "too many requests"),
        ({"status": 503}, "503"),
        ({"body": "<html>"}, "unreadable"),
        ({"json": []}, "unreadable"),
    ],
)
@responses.activate
def test_failures_are_worded_for_people(answer: dict[str, object], message: str) -> None:
    responses.get(FORECAST_URL, **answer)  # type: ignore[arg-type]
    with pytest.raises(WeatherError, match=message) as caught:
        OpenMeteo().fetch(BERLIN)
    assert "Errno" not in str(caught.value)


def test_clear_favourite() -> None:
    village = Place("Berlin", 44.5, -71.2, "United States", population=9367)
    assert clear_favourite([village, BERLIN], "berlin") is BERLIN
    assert clear_favourite([village], "Berlin") is village
    assert clear_favourite(SPRINGFIELDS, "Springfield") is None
    assert clear_favourite([village, BERLIN], "Berl") is None, "partial names are worth asking"
    assert clear_favourite([], "x") is None


def test_a_city_listed_twice_is_not_ambiguous() -> None:
    city = Place("Singapore", 1.29, 103.85, "Singapore", population=5638700)
    twin = Place("Singapore", 1.37, 103.80, "Singapore", population=5638676)
    assert clear_favourite([city, twin], "Singapore") is city


def test_accents_are_optional() -> None:
    tromso = Place("Tromsø", 69.65, 18.96, "Norway", population=52436)
    zurich = Place("Zürich", 47.37, 8.55, "Switzerland", population=341730)
    hamlet = Place("Elsewhere", 0, 0)
    assert clear_favourite([tromso, hamlet], "tromso") is tromso
    assert clear_favourite([zurich, hamlet], "Zurich") is zurich


@responses.activate
def test_one_stalled_request_is_retried() -> None:
    responses.get(GEOCODING_URL, body=requests.Timeout())
    responses.get(GEOCODING_URL, json=PORTLANDS)
    assert len(OpenMeteo().search("Portland")) == 2
