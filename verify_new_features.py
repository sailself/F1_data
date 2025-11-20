import requests
import sys

BASE_URL = "http://127.0.0.1:8000"

def test_season_analysis():
    print("Testing Season Analysis...")
    try:
        r = requests.get(f"{BASE_URL}/api/f1/season-analysis")
        if r.status_code == 200:
            data = r.json()
            print("Season Analysis OK")
            print("Charts:", data.keys())
        else:
            print(f"Season Analysis Failed: {r.status_code} - {r.text}")
    except Exception as e:
        print(f"Season Analysis Error: {e}")

def test_head_to_head():
    print("\nTesting Head-to-Head...")
    # First get a session
    try:
        r = requests.get(f"{BASE_URL}/api/f1/sessions")
        sessions = r.json()
        if not sessions:
            print("No sessions found to test H2H")
            return
        
        session = sessions[0]
        print(f"Using session: {session}")
        
        # Get drivers
        r = requests.get(f"{BASE_URL}/api/f1/drivers/{session}")
        drivers = r.json()
        if len(drivers) < 2:
            print("Not enough drivers to test H2H")
            return
            
        d1 = drivers[0]
        d2 = drivers[1]
        print(f"Comparing {d1} vs {d2}")
        
        # Run comparison
        r = requests.get(f"{BASE_URL}/api/f1/compare/{session}/{d1}/{d2}")
        if r.status_code == 200:
            data = r.json()
            print("Head-to-Head OK")
            print("Charts:", data.keys())
        else:
            print(f"Head-to-Head Failed: {r.status_code} - {r.text}")
            
    except Exception as e:
        print(f"Head-to-Head Error: {e}")

if __name__ == "__main__":
    test_season_analysis()
    test_head_to_head()
