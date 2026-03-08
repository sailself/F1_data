import sys
import os
import sqlite3
from fastapi.testclient import TestClient

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.main import app
import db_manager

def verify_database():
    print("Verifying Database Content...")
    conn = db_manager.get_connection()
    cursor = conn.cursor()
    
    tables = ["sessions", "drivers", "laps", "telemetry", "weather", "results"]
    for table in tables:
        count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  - {table}: {count} rows")
        if count == 0:
            print(f"    WARNING: Table {table} is empty!")
            
    conn.close()
    print("Database verification complete.\n")

def verify_api():
    print("Verifying API Endpoints...")
    client = TestClient(app)
    
    # Get a session ID from DB
    conn = db_manager.get_connection()
    session_id = conn.execute("SELECT session_id FROM sessions LIMIT 1").fetchone()
    conn.close()
    
    if not session_id:
        print("  SKIPPING API TESTS: No sessions found in DB.")
        return
        
    session_id = session_id['session_id']
    print(f"  Using session_id: {session_id}")
    
    endpoints = [
        f"/api/f1/session-data/{session_id}",
        f"/api/f1/lap-times/{session_id}",
        f"/api/f1/tyre-usage/{session_id}",
        "/api/f1/season-standings-data"
    ]
    
    for endpoint in endpoints:
        print(f"  Testing {endpoint}...", end=" ")
        response = client.get(endpoint)
        if response.status_code == 200:
            print("OK")
            # Optional: Print first few keys to verify structure
            # print(list(response.json().keys())[:3])
        else:
            print(f"FAILED ({response.status_code})")
            print(response.text)

    # Test Telemetry & Comparison (needs driver IDs)
    conn = db_manager.get_connection()
    drivers = conn.execute("SELECT driver_id FROM results WHERE session_id = ? LIMIT 2", (session_id,)).fetchall()
    conn.close()
    
    if len(drivers) >= 2:
        d1 = drivers[0]['driver_id']
        d2 = drivers[1]['driver_id']
        
        print(f"  Testing Telemetry for {d1}...", end=" ")
        resp = client.get(f"/api/f1/telemetry/{session_id}/{d1}")
        if resp.status_code == 200:
            print("OK")
        else:
            print(f"FAILED ({resp.status_code})")
            
        print(f"  Testing Comparison {d1} vs {d2}...", end=" ")
        resp = client.get(f"/api/f1/comparison/{session_id}/{d1}/{d2}")
        if resp.status_code == 200:
            print("OK")
        else:
            print(f"FAILED ({resp.status_code})")

    print("API verification complete.")

if __name__ == "__main__":
    verify_database()
    verify_api()
