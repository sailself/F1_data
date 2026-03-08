#!/usr/bin/env python3
"""
Fetch entire season data (Race and Sprint) and store in SQLite database.
"""

import argparse
import logging
import sys
from pathlib import Path
import fastf1
import pandas as pd
from fetch_f1_data import fetch_session

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")

def fetch_season(year: int, sessions: list[str], output_dir: Path, cache_dir: Path):
    """
    Fetch all specified sessions for the given year.
    """
    logging.info(f"Fetching schedule for {year}...")
    fastf1.Cache.enable_cache(str(cache_dir))
    
    try:
        schedule = fastf1.get_event_schedule(year)
    except Exception as e:
        logging.error(f"Failed to fetch schedule: {e}")
        return

    # Filter for completed events
    # In 2025, we might be in the future or past. 
    # If the user asks for 2025 and it's not started, this might be empty or fail.
    # But assuming the user knows what they are doing (maybe they have data or it's a simulation).
    # Or maybe they mean 2024? The user explicitly said "2025". 
    # If 2025 data is not available, FastF1 might return empty or error.
    # We'll try to fetch what's available.
    
    # Note: fastf1 usually only has data for completed sessions.
    # We will iterate through all rounds.
    
    for i, row in schedule.iterrows():
        round_number = row['RoundNumber']
        event_name = row['EventName']
        country = row['Country']
        
        if round_number == 0: # Pre-season testing usually round 0
            continue
            
        logging.info(f"Processing Round {round_number}: {event_name} ({country})")
        
        # Check if event has happened (simplified check, fastf1 might handle it)
        # We'll just try to fetch and catch errors if it's not available.
        
        for session_type in sessions:
            # Check if this event has this session type (e.g. Sprint)
            # FastF1 schedule has columns like 'Session1', 'Session2', etc. and 'F1ApiSupport'
            
            # Simple approach: Try to fetch. FastF1 will raise error if session doesn't exist.
            try:
                logging.info(f"  Fetching {session_type}...")
                fetch_session(
                    year=year,
                    round_number=round_number,
                    session_type=session_type,
                    output_dir=output_dir,
                    cache_dir=cache_dir,
                    store_db=True,
                    skip_telemetry=False # We want telemetry for DB (fastest lap)
                )
            except Exception as e:
                logging.warning(f"  Could not fetch {session_type} for Round {round_number}: {e}")
                # It might be that the session hasn't happened yet or doesn't exist (e.g. no Sprint)

def main():
    parser = argparse.ArgumentParser(description="Bulk fetch F1 season data.")
    parser.add_argument("--year", type=int, default=2025, help="Season year")
    parser.add_argument("--sessions", type=str, default="Race,Sprint", help="Comma-separated session types")
    parser.add_argument("--output-dir", type=Path, default=Path("data"), help="Output directory")
    parser.add_argument("--cache-dir", type=Path, default=Path(".fastf1-cache"), help="Cache directory")
    
    args = parser.parse_args()
    
    session_types = [s.strip() for s in args.sessions.split(",")]
    
    fetch_season(args.year, session_types, args.output_dir, args.cache_dir)

if __name__ == "__main__":
    main()
