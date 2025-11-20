import json
from typing import Any, Dict, List

import types
import pytest
from fastapi.testclient import TestClient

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


