import json
from typing import Any, Dict, List
from pathlib import Path

import types
import pytest
import pandas as pd
from fastapi.testclient import TestClient

import app.main as main_module
import db_manager
import fetch_f1_data
from app.main import app


client = TestClient(app)


def test_index_serves_html():
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")


def _reddit_response(children: List[Dict[str, Any]]):
    return {
        "data": {
            "children": children
        }
    }


def _write_session_export(base_dir: Path) -> Path:
    session_dir = base_dir / "2025_test_grand_prix_race"
    telemetry_dir = session_dir / "telemetry"
    telemetry_dir.mkdir(parents=True, exist_ok=True)

    session_info = {
        "session_name": "Race",
        "session_type": "Race",
        "championship_year": 2025,
        "round_number": 1,
        "event": {
            "EventName": "Test Grand Prix",
            "OfficialEventName": "FORMULA 1 TEST GRAND PRIX 2025",
            "Country": "Testland",
            "Location": "Test City",
        },
        "session_info": {
            "StartDate": "2025-03-01T14:00:00",
            "Meeting": {
                "Name": "Test Grand Prix",
                "OfficialName": "FORMULA 1 TEST GRAND PRIX 2025",
                "Location": "Test City",
                "Country": {"Code": "TST", "Name": "Testland"},
                "Circuit": {"ShortName": "Test Circuit"},
            },
        },
        "drivers": {
            "1": {
                "DriverNumber": "1",
                "BroadcastName": "M VERSTAPPEN",
                "Abbreviation": "VER",
                "DriverId": "max_verstappen",
                "TeamName": "Red Bull Racing",
                "TeamColor": "4781D7",
                "FullName": "Max Verstappen",
                "HeadshotUrl": "http://example.com/ver.png",
                "CountryCode": "NLD",
            },
            "11": {
                "DriverNumber": "11",
                "BroadcastName": "S PEREZ",
                "Abbreviation": "PER",
                "DriverId": "perez",
                "TeamName": "Red Bull Racing",
                "TeamColor": "4781D7",
                "FullName": "Sergio Perez",
                "HeadshotUrl": "http://example.com/per.png",
                "CountryCode": "MEX",
            },
        },
    }
    (session_dir / "session_info.json").write_text(json.dumps(session_info), encoding="utf-8")

    laps = pd.DataFrame(
        [
            {
                "Driver": "VER",
                "LapNumber": 1,
                "LapTime": "0 days 00:01:28",
                "Sector1Time": "0 days 00:00:28",
                "Sector2Time": "0 days 00:00:30",
                "Sector3Time": "0 days 00:00:30",
                "Compound": "SOFT",
                "TyreLife": 1,
                "FreshTyre": True,
                "Stint": 1,
                "IsAccurate": True,
                "Position": 1,
                "Deleted": float("nan"),
                "DeletedReason": "",
                "TrackStatus": "1",
                "LapStartTime": "0 days 00:00:00",
            },
            {
                "Driver": "VER",
                "LapNumber": 2,
                "LapTime": "0 days 00:01:29",
                "Sector1Time": "0 days 00:00:28.500000",
                "Sector2Time": "0 days 00:00:30",
                "Sector3Time": "0 days 00:00:30.500000",
                "Compound": "SOFT",
                "TyreLife": 2,
                "FreshTyre": False,
                "Stint": 1,
                "IsAccurate": True,
                "Position": 1,
                "Deleted": False,
                "DeletedReason": "",
                "TrackStatus": "1",
                "LapStartTime": "0 days 00:01:30",
            },
            {
                "Driver": "PER",
                "LapNumber": 1,
                "LapTime": "0 days 00:01:30",
                "Sector1Time": "0 days 00:00:29",
                "Sector2Time": "0 days 00:00:30",
                "Sector3Time": "0 days 00:00:31",
                "Compound": "MEDIUM",
                "TyreLife": 1,
                "FreshTyre": True,
                "Stint": 1,
                "IsAccurate": True,
                "Position": 2,
                "Deleted": False,
                "DeletedReason": "",
                "TrackStatus": "1",
                "LapStartTime": "0 days 00:00:05",
            },
        ]
    )
    laps.to_csv(session_dir / "laps.csv", index=False)

    results = pd.DataFrame(
        [
            {
                "Abbreviation": "VER",
                "Position": 1,
                "Points": 25,
                "GridPosition": 1,
                "Q1": "",
                "Q2": "",
                "Q3": "",
                "Status": "Finished",
                "Time": "0 days 01:30:00",
            },
            {
                "Abbreviation": "PER",
                "Position": 2,
                "Points": 18,
                "GridPosition": 2,
                "Q1": "",
                "Q2": "",
                "Q3": "",
                "Status": "Finished",
                "Time": "0 days 01:30:05",
            },
        ]
    )
    results.to_csv(session_dir / "session_results.csv", index=False)

    weather = pd.DataFrame(
        [
            {
                "Time": "0 days 00:05:00",
                "AirTemp": 25.0,
                "Humidity": 40.0,
                "Pressure": 1013.0,
                "Rainfall": float("nan"),
                "TrackTemp": 33.0,
                "WindDirection": 180,
                "WindSpeed": 2.5,
            }
        ]
    )
    weather.to_csv(session_dir / "weather.csv", index=False)

    ver_car_data = pd.DataFrame(
        [
            {
                "Date": "2025-03-01 14:01:30",
                "SessionTime": "0 days 00:01:30",
                "Speed": 100,
                "RPM": 11000,
                "Throttle": 100,
                "Brake": False,
                "nGear": 8,
                "DRS": 1,
                "Distance": 0,
            },
            {
                "Date": "2025-03-01 14:02:10",
                "SessionTime": "0 days 00:02:10",
                "Speed": 220,
                "RPM": 12000,
                "Throttle": 90,
                "Brake": False,
                "nGear": 8,
                "DRS": 1,
                "Distance": 500,
            },
        ]
    )
    ver_car_data.to_csv(telemetry_dir / "VER_car_data.csv", index=False)

    per_car_data = pd.DataFrame(
        [
            {
                "Date": "2025-03-01 14:00:05",
                "SessionTime": "0 days 00:00:05",
                "Speed": 95,
                "RPM": 10500,
                "Throttle": 98,
                "Brake": False,
                "nGear": 8,
                "DRS": 1,
                "Distance": 0,
            },
            {
                "Date": "2025-03-01 14:01:00",
                "SessionTime": "0 days 00:01:00",
                "Speed": 210,
                "RPM": 11800,
                "Throttle": 88,
                "Brake": False,
                "nGear": 8,
                "DRS": 1,
                "Distance": 520,
            },
        ]
    )
    per_car_data.to_csv(telemetry_dir / "PER_car_data.csv", index=False)

    (base_dir / "season_analysis").mkdir(parents=True, exist_ok=True)
    return session_dir


@pytest.fixture
def rebuilt_db(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    _write_session_export(data_root)

    db_path = tmp_path / "f1_test.db"
    monkeypatch.setattr(db_manager, "DB_PATH", db_path)
    monkeypatch.setattr(main_module.db_manager, "DB_PATH", db_path)
    monkeypatch.setattr(main_module, "data_dir", data_root)

    db_manager.rebuild_database_from_exports(data_root)
    return {"data_root": data_root, "db_path": db_path}


@pytest.fixture
def mock_httpx(monkeypatch):
    class MockResp:
        def __init__(self, json_data: Dict[str, Any], status_code: int = 200):
            self._json = json_data
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                raise RuntimeError("http error")

        def json(self):
            return self._json

    class MockAsyncClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def get(self, url, params=None, headers=None, timeout=None):
            # Reddit top posts
            if "reddit.com" in url:
                # fabricate posts including multiple subreddits
                children = [
                    {"data": {"title": "Ferrari strategy wins", "selftext": "", "score": 1000, "permalink": "/r/formula1/x", "subreddit": "formula1"}},
                    {"data": {"title": "Verstappen analysis", "selftext": "", "score": 900, "permalink": "/r/F1Technical/y", "subreddit": "F1Technical"}},
                    {"data": {"title": "McLaren aero update", "selftext": "", "score": 800, "permalink": "/r/F1DataAnalysis/z", "subreddit": "F1DataAnalysis"}},
                ]
                return MockResp(_reddit_response(children))

            # Ergast standings
            if "ergast.com" in url:
                return MockResp({
                    "MRData": {
                        "StandingsTable": {
                            "StandingsLists": [
                                {"DriverStandings": [
                                    {"position": "1", "points": "300", "Driver": {"givenName": "Max", "familyName": "Verstappen"}}
                                ]}
                            ]
                        }
                    }
                })

            return MockResp({}, 404)

    monkeypatch.setattr("httpx.AsyncClient", MockAsyncClient)


def test_metadata_endpoint():
    r = client.get("/api/metadata")
    assert r.status_code == 200
    data = r.json()
    assert "drivers" in data and isinstance(data["drivers"], list)
    assert "teams" in data and isinstance(data["teams"], list)
    assert "defaultSubreddits" in data


def test_standings_ok(mock_httpx):
    r = client.get("/api/f1/standings")
    assert r.status_code == 200
    data = r.json()
    assert data["source"] in ("ergast", "fallback")
    if data["source"] == "ergast":
        assert len(data["data"]) >= 1


def test_reddit_top_topic_multi_subs_and_entities(mock_httpx):
    r = client.get("/api/reddit/top-topic", params={
        "subs": "formula1,F1Technical,F1DataAnalysis",
        "t": "week"
    })
    assert r.status_code == 200
    data = r.json()
    assert set(data["subreddits"]) == {"formula1", "F1Technical", "F1DataAnalysis"}
    assert "keywords" in data and len(data["keywords"]) > 0
    # Entities should detect Ferrari or Verstappen from mocked posts
    ents = data.get("entities", {})
    assert "drivers" in ents and isinstance(ents["drivers"], list)
    assert "teams" in ents and isinstance(ents["teams"], list)


def test_reddit_filter_by_team(mock_httpx):
    r = client.get("/api/reddit/top-topic", params={
        "subs": "formula1,F1Technical",
        "filter_type": "team",
        "filter_name": "Ferrari"
    })
    assert r.status_code == 200
    data = r.json()
    titles = [p["title"].lower() for p in data["samplePosts"]]
    # All titles should contain the filter term if filtering applied
    assert all("ferrari" in t for t in titles)
    assert "Ferrari" in data["entities"]["teams"]
    assert "Max Verstappen" not in data["entities"]["drivers"]
    assert all("verstappen" not in keyword.lower() for keyword in data["keywords"])


def test_news_endpoint(monkeypatch):
    class FakeParsed:
        entries = [
            {"title": "Ferrari signs new engineer", "link": "http://example.com/a", "published": "Today"}
        ]

    def fake_parse(url):
        return FakeParsed()

    monkeypatch.setattr("feedparser.parse", fake_parse)

    r = client.get("/api/news", params={"topic": "Ferrari"})
    assert r.status_code == 200
    data = r.json()
    assert data["topic"] == "Ferrari"
    assert len(data["items"]) == 1


def test_skip_telemetry_disables_fastf1_telemetry_load(monkeypatch):
    calls = {}

    class FakeSession:
        def load(self, telemetry, weather, messages):
            calls["args"] = {
                "telemetry": telemetry,
                "weather": weather,
                "messages": messages,
            }

    monkeypatch.setattr(fetch_f1_data.fastf1, "get_session", lambda year, identifier, normalized: FakeSession())
    fetch_f1_data.get_session(2025, None, 1, "Race", load_telemetry=False)

    assert calls["args"] == {"telemetry": False, "weather": True, "messages": True}


def test_session_listing_excludes_non_session_directories(rebuilt_db):
    sessions = client.get("/api/f1/sessions").json()
    assert sessions == ["2025_test_grand_prix_race"]


def test_rebuilt_database_populates_joined_analytics_endpoints(rebuilt_db):
    lap_times = client.get("/api/f1/lap-times/2025_test_grand_prix_race")
    assert lap_times.status_code == 200
    lap_payload = lap_times.json()
    assert set(lap_payload.keys()) == {"PER", "VER"}
    assert [lap["lap"] for lap in lap_payload["VER"]["laps"]] == [1, 2]

    tyre_usage = client.get("/api/f1/tyre-usage/2025_test_grand_prix_race")
    assert tyre_usage.status_code == 200
    tyre_payload = tyre_usage.json()
    assert set(tyre_payload.keys()) == {"PER", "VER"}

    season = client.get("/api/f1/season-standings-data")
    assert season.status_code == 200
    season_payload = season.json()
    assert season_payload["VER"]["cumulative_points"] == [25.0]
    assert season_payload["PER"]["cumulative_points"] == [18.0]


def test_season_standings_treat_null_points_as_zero(rebuilt_db):
    conn = db_manager.get_connection()
    conn.execute(
        "UPDATE results SET points = NULL WHERE session_id = ? AND driver_id = ?",
        ("2025_test_grand_prix_race", "PER"),
    )
    conn.commit()
    conn.close()

    season = client.get("/api/f1/season-standings-data")
    assert season.status_code == 200
    season_payload = season.json()
    assert season_payload["PER"]["cumulative_points"] == [0]


def test_telemetry_endpoint_uses_stored_lap_with_data(rebuilt_db):
    response = client.get("/api/f1/telemetry/2025_test_grand_prix_race/VER")
    assert response.status_code == 200
    data = response.json()
    assert data["lap"] == 2
    assert len(data["data"]) == 2


def test_compare_route_preserves_not_found_for_missing_laps(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    broken_session = data_root / "broken_session"
    broken_session.mkdir(parents=True, exist_ok=True)
    (broken_session / "session_info.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(main_module, "data_dir", data_root)

    response = client.get("/api/f1/compare/broken_session/VER/PER")
    assert response.status_code == 404
    assert response.json()["detail"] == "Laps data not found"
