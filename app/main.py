from __future__ import annotations

import os
import re
import string
from collections import Counter
from typing import List, Dict, Any
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
import feedparser


APP_TITLE = "F1 Reddit Trends"
DEFAULT_SUBS = ["formula1"]
USER_AGENT = "F1TrendsApp/1.1 (by u/example)"


app = FastAPI(title=APP_TITLE)


static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Mount the data directory to serve generated images/CSVs
# In a real production app, you might want to use a signed URL or specific endpoint
# to avoid exposing everything, but for this local dashboard, this is efficient.
data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
if os.path.exists(data_dir):
    app.mount("/data", StaticFiles(directory=data_dir), name="data")


from fastapi import BackgroundTasks

# Import our tools (assuming they are in the python path or same dir)
import sys
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
try:
    from fetch_f1_data import fetch_session
    import subprocess
except ImportError:
    pass

@app.post("/api/f1/sync")
async def sync_data(background_tasks: BackgroundTasks):
    """
    Trigger a background task to fetch the latest race data.
    """
    background_tasks.add_task(run_sync_process)
    return {"status": "Sync started"}

def run_sync_process():
    """
    Logic to find the next race and fetch it.
    For simplicity, we'll fetch the current year's latest completed race.
    """
    import fastf1
    from datetime import datetime
    
    # Enable cache
    cache_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".fastf1-cache")
    if not os.path.exists(cache_dir):
        os.makedirs(cache_dir)
    fastf1.Cache.enable_cache(cache_dir)
    
    now = datetime.now()
    year = now.year
    
    try:
        schedule = fastf1.get_event_schedule(year)
        # Filter for races that have happened
        past_races = schedule[schedule['EventDate'] < now]
        
        if past_races.empty:
            return
            
        # Get the last one
        last_race = past_races.iloc[-1]
        round_num = int(last_race['RoundNumber'])
        event_name = last_race['EventName']
        
        print(f"Syncing: {year} Round {round_num} - {event_name}")
        
        # Fetch
        output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        
        session_dir = fetch_session(
            year=year,
            round_number=round_num,
            session_type="Race",
            output_dir=Path(output_dir),
            cache_dir=Path(cache_dir)
        )
        
        # Analyze
        analyze_script = os.path.join(os.path.dirname(os.path.dirname(__file__)), "analyze_f1_data.py")
        subprocess.run([sys.executable, analyze_script, "--session-dir", str(session_dir)], check=True)
        
    except Exception as e:
        print(f"Sync failed: {e}")


@app.get("/api/f1/sessions")
async def list_sessions():
    """List all analyzed sessions found in the data directory."""
    if not os.path.exists(data_dir):
        return []
    
    sessions = []
    for entry in os.scandir(data_dir):
        if entry.is_dir() and not entry.name.startswith('.'):
            # Check if it looks like a session dir (has analysis folder or basic files)
            # We'll just list all non-hidden dirs for now
            sessions.append(entry.name)
    
    # Sort most recent first (assuming naming convention year_...)
    sessions.sort(reverse=True)
    return sessions


def _normalize_text(text: str) -> str:
    table = str.maketrans("", "", string.punctuation)
    return text.translate(table).lower()


DRIVER_NAMES = [
    "Max Verstappen","Sergio Perez","Lewis Hamilton","George Russell","Charles Leclerc","Carlos Sainz",
    "Lando Norris","Oscar Piastri","Fernando Alonso","Lance Stroll","Esteban Ocon","Pierre Gasly",
    "Yuki Tsunoda","Daniel Ricciardo","Valtteri Bottas","Guanyu Zhou","Nico Hulkenberg","Kevin Magnussen",
    "Oliver Bearman","Logan Sargeant","Liam Lawson","Alex Albon"
]

TEAM_NAMES = [
    "Red Bull","Ferrari","Mercedes","McLaren","Aston Martin","RB","Visa Cash App RB","Sauber",
    "Stake","Haas","Williams","Alpine","Renault"
]


def _extract_keywords(posts: List[Dict[str, Any]], top_n: int = 5) -> List[str]:
    stopwords = {
        "the", "a", "an", "and", "or", "but", "if", "then", "so", "for", "of", "in", "on",
        "to", "with", "by", "from", "at", "is", "are", "was", "were", "be", "been", "it", "this",
        "that", "as", "about", "vs", "gp", "race", "grand", "prix", "f1", "formula", "one", "round",
        "post", "discussion", "thread", "official", "practice", "qualifying", "press", "conference",
        "free", "session", "day", "year", "week", "today", "yesterday", "tomorrow"
    }

    text_parts: List[str] = []
    for p in posts:
        title = p.get("data", {}).get("title", "")
        selftext = p.get("data", {}).get("selftext", "")
        text_parts.append(title)
        if selftext:
            text_parts.append(selftext[:500])

    all_text = _normalize_text("\n".join(text_parts))
    tokens = [t for t in re.split(r"\s+", all_text) if t and t not in stopwords and not t.isdigit()]

    # Emphasize proper nouns commonly used in F1 context by allowing capitalized names to count more
    name_boost = {
        "verstappen","perez","hamilton","russell","leclerc","sainz","norris","piastri","alonso",
        "stroll","ocon","gasly","tsunoda","ricciardo","bottas","zhou","hulkenberg","bearman",
        "sargeant","lawson","mercedes","ferrari","red","bull","mclaren","aston","martin","rb",
        "sauber","haas","williams","renault","alpine"
    }

    counts: Counter[str] = Counter(tokens)
    for k in list(counts.keys()):
        if k in name_boost:
            counts[k] += counts[k] // 2 + 1

    common = [w for w, _ in counts.most_common(100)]

    # Build simple bigrams from the original token list to find phrases like "red bull", "team orders"
    bigrams = Counter()
    for i in range(len(tokens) - 1):
        pair = f"{tokens[i]} {tokens[i+1]}"
        if any(part in stopwords for part in pair.split()):
            continue
        bigrams[pair] += 1

    combined: List[str] = [bg for bg, _ in bigrams.most_common(top_n * 3)] + common
    # Deduplicate while preserving order
    seen = set()
    ordered: List[str] = []
    for item in combined:
        if item not in seen:
            seen.add(item)
            ordered.append(item)

    return ordered[:top_n]


async def fetch_reddit_top_posts(client: httpx.AsyncClient, subs: List[str], t: str = "week", limit: int = 50) -> List[Dict[str, Any]]:
    headers = {"User-Agent": USER_AGENT}
    all_children: List[Dict[str, Any]] = []
    for sub in subs:
        url = f"https://www.reddit.com/r/{sub}/top.json"
        params = {"t": t, "limit": str(limit)}
        try:
            resp = await client.get(url, params=params, headers=headers, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            children = data.get("data", {}).get("children", [])
            all_children.extend(children)
        except Exception:
            continue
    # sort by score desc
    all_children.sort(key=lambda p: p.get("data", {}).get("score", 0), reverse=True)
    return all_children


import urllib.parse

def google_news_rss_url(query: str) -> str:
    encoded_q = urllib.parse.quote(f"F1 {query}")
    return f"https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q={encoded_q}"


async def fetch_driver_standings(client: httpx.AsyncClient) -> Dict[str, Any]:
    # Try Ergast first; if it fails, provide a graceful fallback
    ergast_url = "https://ergast.com/api/f1/current/driverStandings.json"
    try:
        r = await client.get(ergast_url, timeout=20)
        r.raise_for_status()
        data = r.json()
        lists = data.get("MRData", {}).get("StandingsTable", {}).get("StandingsLists", [])
        if lists:
            return {"source": "ergast", "data": lists[0].get("DriverStandings", [])}
    except Exception:
        pass

    # Fallback: empty with a note
    return {"source": "fallback", "data": [], "note": "Standings unavailable from Ergast right now."}


@app.get("/", response_class=HTMLResponse)
async def index_page() -> HTMLResponse:
    index_path = os.path.join(static_dir, "index.html")
    if not os.path.exists(index_path):
        return HTMLResponse("<h1>F1 Reddit Trends</h1>")
    with open(index_path, "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


@app.get("/api/reddit/top-topic")
async def reddit_top_topic(subs: str | None = None, t: str = "week", limit: int = 75,
                           filter_type: str | None = None, filter_name: str | None = None) -> Dict[str, Any]:
    sub_list = [s.strip() for s in (subs.split(",") if subs else DEFAULT_SUBS) if s.strip()]
    async with httpx.AsyncClient() as client:
        posts = await fetch_reddit_top_posts(client, sub_list, t=t, limit=limit)
    if not posts:
        raise HTTPException(502, "Failed to fetch Reddit posts")

    keywords = _extract_keywords(posts, top_n=5)

    # Rule-based entity extraction
    text_joined = "\n".join([
        p.get("data", {}).get("title", "") + "\n" + p.get("data", {}).get("selftext", "")
        for p in posts
    ]).lower()
    drivers = sorted({name for name in DRIVER_NAMES if name.lower() in text_joined})
    teams = sorted({name for name in TEAM_NAMES if name.lower() in text_joined})

    # Optional filtering of posts by entity
    if filter_type and filter_name:
        fn = filter_name.lower()
        def matches(post: Dict[str, Any]) -> bool:
            title = post.get("data", {}).get("title", "").lower()
            selftext = post.get("data", {}).get("selftext", "").lower()
            return fn in title or fn in selftext
        posts = [p for p in posts if matches(p)]

    sample = [
        {
            "title": p.get("data", {}).get("title", ""),
            "permalink": "https://www.reddit.com" + p.get("data", {}).get("permalink", ""),
            "score": p.get("data", {}).get("score", 0),
            "subreddit": p.get("data", {}).get("subreddit", "")
        }
        for p in posts[:10]
    ]
    return {
        "keywords": keywords,
        "entities": {"drivers": drivers, "teams": teams},
        "subreddits": sub_list,
        "timeRange": t,
        "samplePosts": sample
    }


@app.get("/api/news")
async def news(topic: str) -> Dict[str, Any]:
    url = google_news_rss_url(topic)
    parsed = feedparser.parse(url)
    items = []
    for entry in parsed.entries[:15]:
        items.append({
            "title": entry.get("title", ""),
            "link": entry.get("link", ""),
            "published": entry.get("published", ""),
            "source": getattr(entry, "source", {}).get("title", "") if hasattr(entry, "source") else "",
        })
    return {"topic": topic, "items": items}


@app.get("/api/f1/standings")
async def standings() -> Dict[str, Any]:
    async with httpx.AsyncClient() as client:
        data = await fetch_driver_standings(client)
    return data


@app.get("/api/metadata")
async def metadata() -> Dict[str, Any]:
    return {
        "drivers": DRIVER_NAMES,
        "teams": TEAM_NAMES,
        "defaultSubreddits": DEFAULT_SUBS + ["F1Technical", "F1DataAnalysis"],
        "timeRanges": ["day", "week", "month", "year", "all"]
    }



@app.get("/api/f1/drivers/{session_id}")
async def list_session_drivers(session_id: str):
    """List drivers available in a specific session."""
    session_dir = os.path.join(data_dir, session_id)
    if not os.path.exists(session_dir):
        raise HTTPException(404, "Session not found")
    
    # Try to read from laps.csv or parquet to get unique drivers
    # We'll use pandas for quick reading if available, or just scan the file
    import pandas as pd
    
    laps_path = os.path.join(session_dir, "laps.csv")
    if not os.path.exists(laps_path):
        # Try parquet
        laps_path = os.path.join(session_dir, "laps.parquet")
        if not os.path.exists(laps_path):
             raise HTTPException(404, "Laps data not found")
        df = pd.read_parquet(laps_path)
    else:
        df = pd.read_csv(laps_path)
        
    if "Driver" in df.columns:
        drivers = sorted(df["Driver"].unique().tolist())
        return drivers
    return []


@app.get("/api/f1/compare/{session_id}/{driver1}/{driver2}")
async def compare_drivers(session_id: str, driver1: str, driver2: str):
    """Generate comparison charts for two drivers."""
    session_dir = os.path.join(data_dir, session_id)
    if not os.path.exists(session_dir):
        raise HTTPException(404, "Session not found")
        
    # We'll use a script call similar to sync, but we might want to expose a specific function
    # For now, let's just call a small inline script or import the module if possible.
    # Importing is better for performance.
    
    try:
        from analyze_f1_data import plot_head_to_head, plot_telemetry_comparison, read_table, set_plot_style
        import matplotlib.pyplot as plt
        import pandas as pd
        
        # Load data
        laps = read_table(Path(session_dir), "laps", prefer_csv=True)
        if laps is None:
             raise HTTPException(404, "Laps data not found")
             
        output_dir = os.path.join(session_dir, "analysis")
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate Head-to-Head Chart
        h2h_filename = f"head_to_head_{driver1}_{driver2}.png"
        h2h_path = os.path.join(output_dir, h2h_filename)
        plot_head_to_head(laps, driver1, driver2, Path(h2h_path))
        
        # Generate Telemetry Comparison
        tel_filename = f"telemetry_{driver1}_{driver2}.png"
        tel_path = os.path.join(output_dir, tel_filename)
        telemetry_dir = os.path.join(session_dir, "telemetry")
        plot_telemetry_comparison(Path(telemetry_dir), driver1, driver2, Path(tel_path))
        
        return {
            "head_to_head_url": f"/data/{session_id}/analysis/{h2h_filename}",
            "telemetry_url": f"/data/{session_id}/analysis/{tel_filename}"
        }
        
    except Exception as e:
        print(f"Comparison failed: {e}")
        raise HTTPException(500, f"Analysis failed: {str(e)}")


@app.get("/api/f1/season-analysis")
async def season_analysis():
    """Generate and return season-wide analysis charts."""
    try:
        from analyze_f1_data import analyze_season
        
        output_dir = os.path.join(data_dir, "season_analysis")
        analyze_season(Path(data_dir), Path(output_dir))
        
        return {
            "driver_standings": "/data/season_analysis/season_driver_standings.png",
            "constructor_standings": "/data/season_analysis/season_constructor_standings.png",
            "positions_gained": "/data/season_analysis/season_positions_gained.png",
            "reliability": "/data/season_analysis/season_reliability.png"
        }
    except Exception as e:
        print(f"Season analysis failed: {e}")
        raise HTTPException(500, f"Season analysis failed: {str(e)}")
