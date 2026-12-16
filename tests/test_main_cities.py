"""Matching each metro to its first-named city in the Census places list."""
from pipeline.census import _city_candidates, match_main_cities, place_label


def test_city_candidates_handle_hyphenated_city_names():
    assert _city_candidates("Seattle-Tacoma-Bellevue, WA Metro Area")[-1] == "seattle"
    assert _city_candidates("Winston-Salem, NC Metro Area")[0] == "winston-salem"
    assert _city_candidates("Nashville-Davidson--Murfreesboro--Franklin, TN Metro Area")[0] == "nashville-davidson"
    assert "louisville" in _city_candidates("Louisville/Jefferson County, KY-IN Metro Area")


def test_place_label_keeps_city_in_the_name():
    assert place_label("Kansas City city, Missouri") == "Kansas City"
    assert place_label("Nashville-Davidson metropolitan government (balance), Tennessee") == "Nashville-Davidson"
    assert place_label("Urban Honolulu CDP, Hawaii") == "Urban Honolulu"


def test_match_prefers_state_and_biggest_place():
    metros = [{"cbsa_code": "1", "name": "Kansas City, MO-KS Metro Area", "primary_state": "MO"},
              {"cbsa_code": "2", "name": "Winston-Salem, NC Metro Area", "primary_state": "NC"}]
    places = [
        {"NAME": "Kansas City city, Kansas", "abbr": "KS", "population": 150000, "rent": 1000},
        {"NAME": "Kansas City city, Missouri", "abbr": "MO", "population": 510000, "rent": 1100},
        {"NAME": "Winston-Salem city, North Carolina", "abbr": "NC", "population": 250000, "rent": 1000},
    ]
    out = {r["cbsa_code"]: r for r in match_main_cities(metros, places)}
    assert out["1"]["city_name"] == "Kansas City city, Missouri"
    assert out["2"]["median_gross_rent"] == 1000
