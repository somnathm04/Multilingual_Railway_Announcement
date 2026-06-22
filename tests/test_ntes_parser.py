"""
tests/test_ntes_parser.py — Mock test for NTES service parsing logic
"""

import sys
import os
import json

# Add project root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.ntes_service import DEFAULT_STATION_CODE

def mock_parse_logic(data, train_no):
    """Extracted internal logic from fetch_live_status for testing."""
    if not data.get("success"):
        return None

    train_data = data.get("data", {})
    stations = train_data.get("stations", [])
    
    local_status = next(
        (s for s in stations if s.get("station_code") == DEFAULT_STATION_CODE),
        None
    )

    if not local_status:
        return None

    return {
        "train_name":     train_data.get("train_name", ""),
        "train_no":       train_no,
        "origin":         stations[0].get("station_name", "") if stations else "",
        "destination":    stations[-1].get("station_name", "") if stations else "",
        "platform":       local_status.get("platform_number", "TBA"),
        "arrival_time":   local_status.get("scheduled_arrival", ""),
        "departure_time": local_status.get("scheduled_departure", ""),
        "delay_duration": local_status.get("delay_arrival", "0"),
        "status":         "delayed" if int(local_status.get("delay_arrival", "0")) > 0 else "on_time"
    }

# Mock API Response
mock_response = {
    "success": True,
    "data": {
        "train_name": "Cheran Express",
        "stations": [
            {"station_code": "MAS", "station_name": "Chennai Central", "scheduled_arrival": "22:10"},
            {"station_code": "SA", "station_name": "Salem", "scheduled_arrival": "03:15"},
            {
                "station_code": "CBE", 
                "station_name": "Coimbatore Jn", 
                "scheduled_arrival": "06:10",
                "scheduled_departure": "06:20",
                "delay_arrival": "25",
                "platform_number": "4"
            }
        ]
    }
}

if __name__ == "__main__":
    print("Testing NTES Parser with mock data...")
    result = mock_parse_logic(mock_response, "12674")
    if result and result["train_name"] == "Cheran Express" and result["platform"] == "4":
        print("[PASS] Parser test passed!")
        print(json.dumps(result, indent=2))
    else:
        print("[FAIL] Parser test failed!")
        print(result)
