"""
services/ntes_service.py — RapidAPI integration for live train status.
This service provides an adaptive fetcher that handles multiple RapidAPI providers,
converts responses to a standard internal format, and calculates local arrival
delays specifically for Coimbatore Junction (CBE).
"""

import requests
from datetime import datetime
from config import RAPIDAPI_KEY, RAPIDAPI_HOST, DEFAULT_STATION_CODE

def fetch_live_status(train_no: str):
    """
    Fetch live train status from RapidAPI and extract data for the target station (CBE).
    
    Args:
        train_no (str): The 5-digit Indian Railway train number.
        
    Returns:
        dict or None: A standardized dictionary containing train name, number,
                     origin, destination, platform, arrival time, departure time,
                     delay duration, and status. Returns None on failure.
    """
    
    # Check for missing API Key configuration
    if not RAPIDAPI_KEY or RAPIDAPI_KEY == "your_rapidapi_key_here":
        print("[ntes_service] ERROR: RAPIDAPI_KEY is not configured in .env.")
        return None

    # ── ADAPTIVE HOST CONFIGURATION ───────────────────────────────────────────
    # Each RapidAPI provider uses different endpoints and parameter names.
    # config_map defines how to talk to each supported host.
    
    config_map = {
        "indian-railway1.p.rapidapi.com": {
            "endpoint": "/getLiveTrainStatus",
            "train_param": "trainNo",
            "extra_params": {}
        },
        "indian-railway-irctc.p.rapidapi.com": {
            "endpoint": "/api/trains/v1/train/status",
            "train_param": "train_number",
            "extra_params": {
                "departure_date": datetime.now().strftime("%Y%m%d"),
                "isH5": "true",
                "client": "web",
                "deviceIdentifier": "Mozilla%20Firefox-138.0.0.0"
            },
            "extra_headers": {
                "Content-Type": "application/json",
                "x-rapid-api": "rapid-api-database"
            }
        },
        "irctc1.p.rapidapi.com": {
            "endpoint": "/api/v3/getLiveTrainStatus",
            "train_param": "trainNo",
            "extra_params": {
                "startDay": "0"
            }
        },
        "irctc-api2.p.rapidapi.com": {
            "endpoint": "/liveTrain",
            "train_param": "trainNumber",
            "extra_params": {
                "startDay": "0"
            }
        }
    }

    # Default to generic settings if the host is not in the map
    cfg = config_map.get(RAPIDAPI_HOST, {
        "endpoint": "/getLiveTrainStatus",
        "train_param": "trainNo",
        "extra_params": {}
    })

    # Prepare URL and Parameters
    url = f"https://{RAPIDAPI_HOST}{cfg['endpoint']}"
    params = {cfg["train_param"]: train_no}
    params.update(cfg["extra_params"])
    
    # Headers for RapidAPI authentication
    headers = {
        "x-rapidapi-key": RAPIDAPI_KEY,
        "x-rapidapi-host": RAPIDAPI_HOST
    }
    headers.update(cfg.get("extra_headers", {}))

    try:
        print(f"[ntes_service] Fetching status for {train_no} via {RAPIDAPI_HOST}...")
        response = requests.get(url, headers=headers, params=params, timeout=10)
        
        # Log error body if request fails for debugging (e.g., 400 Bad Request)
        if not response.ok:
            print(f"[ntes_service] HTTP Error {response.status_code}: {response.text}")
        response.raise_for_status()
        
        data = response.json()
        print(f"[ntes_service] RAW DATA: {data}")

        # ── SUCCESS DETECTION ──────────────────────────────────────────────────
        # Handle various ways providers indicate a successful request.
        status_obj = data.get("status", {})
        is_success = (
            data.get("success") is True or 
            data.get("status") == "success" or 
            (isinstance(status_obj, dict) and status_obj.get("result") == "success") or
            data.get("code") == 200
        )
        
        if not is_success:
            msg = data.get("message") or (status_obj.get("message") if isinstance(status_obj, dict) else "Unknown Error")
            print(f"[ntes_service] API returned failure: {msg}")
            return None

        # ── DATA EXTRACTION ────────────────────────────────────────────────────
        # Extract the main train data body (some use 'data', some use 'body')
        train_data = data.get("data") or data.get("body") or {}

        # ── STRATEGY 1: FLAT RESPONSE (irctc-api2.p.rapidapi.com) ─────────────
        # This provider gives eta/etd/delay directly at the train_data level
        # and provides next_stoppage_info for the next upcoming station.
        # We use this if there is no stations/route list.
        
        stations = (
            train_data.get("stations") or 
            train_data.get("route") or 
            (train_data.get("train_status", {}) if isinstance(train_data.get("train_status"), dict) else {}).get("stations") or
            []
        )

        if not stations:
            # ── FLAT RESPONSE (irctc-api2.p.rapidapi.com) ─────────────────────
            # eta/etd in this response are for the CURRENT station, NOT for CBE.
            # Use next_stoppage_info to calculate Coimbatore-specific times.

            next_info   = train_data.get("next_stoppage_info") or {}
            next_stop   = (next_info.get("next_stoppage") or "").upper().replace(" ", "")
            cbe_names   = {"COIMBATOREJN", "COIMBATORE", "CBE"}
            is_for_cbe  = any(name in next_stop for name in cbe_names)

            if not is_for_cbe:
                print(f"[ntes_service] Next stoppage is '{next_info.get('next_stoppage')}', not CBE. Data still returned.")

            # ── DELAY AT CBE ───────────────────────────────────────────────────
            # next_stoppage_delay is the expected delay specifically at CBE,
            # which may differ from the current running delay.
            cbe_delay_val = next_info.get("next_stoppage_delay") or train_data.get("delay") or 0
            delay_min     = str(int(float(cbe_delay_val)))

            # ── COMPUTE CBE ARRIVAL TIME FROM CURRENTLY REPORTED TIME DIFF ────
            # next_stoppage_time_diff is "in N mins" or "in N hr M mins".
            # We add that offset to the current server time to get the
            # expected moment the train reaches CBE.
            import re as _re
            time_diff_str = next_info.get("next_stoppage_time_diff") or ""
            total_mins_to_cbe = 0
            hr_m  = _re.search(r'(\d+)\s*hr', time_diff_str, _re.IGNORECASE)
            min_m = _re.search(r'(\d+)\s*min', time_diff_str, _re.IGNORECASE)
            if hr_m:
                total_mins_to_cbe += int(hr_m.group(1)) * 60
            if min_m:
                total_mins_to_cbe += int(min_m.group(1))

            from datetime import datetime as _dt, timedelta as _td
            now          = _dt.now()
            cbe_arr_dt   = now + _td(minutes=total_mins_to_cbe)
            # Standard station stop at CBE is ~3 minutes
            cbe_dep_dt   = cbe_arr_dt + _td(minutes=3)
            
            cbe_arr_str  = cbe_arr_dt.strftime("%H:%M")
            cbe_dep_str  = cbe_dep_dt.strftime("%H:%M")

            print(f"[ntes_service] CBE ETA computed: {cbe_arr_str} (in {total_mins_to_cbe} mins), ETD: {cbe_dep_str}, Delay at CBE: {delay_min} min")

            # ── TRAIN NAME / ORIGIN / DESTINATION ─────────────────────────────
            raw_name    = train_data.get("train_name") or ""
            parts       = raw_name.split(" - ", 1) if " - " in raw_name else []
            origin      = parts[0].strip() if len(parts) > 0 else ""
            destination = parts[1].strip() if len(parts) > 1 else ""

            # Check if originating or terminating at Coimbatore (CBE)
            cbe_names = {"COIMBATORE", "CBE", "COIMBATORE JN", "COIMBATORE JUNCTION"}
            is_originating = any(name in origin.upper().replace(" ", "") for name in cbe_names)
            is_terminating = any(name in destination.upper().replace(" ", "") for name in cbe_names)

            if is_originating:
                cbe_arr_str = ""
                status = "originating"
            elif is_terminating:
                cbe_dep_str = ""
                status = "terminating"
            else:
                status = "delayed" if int(float(delay_min)) > 0 else "on_time"

            return {
                "train_name":     raw_name,
                "train_no":       train_data.get("train_number") or train_no,
                "origin":         origin,
                "destination":    destination,
                "platform":       str(train_data.get("platform") or "TBA"),
                "arrival_time":   cbe_arr_str,
                "departure_time": cbe_dep_str,
                "delay_duration": f"{delay_min} minutes" if delay_min != "0" else "0",
                "status":         status
            }

        # ── STRATEGY 2: ROUTE-BASED RESPONSE (classical APIs) ─────────────────
        # Find local status specifically for Coimbatore Junction (CBE)
        local_status = next(
            (s for s in stations if (s.get("station_code") or s.get("stationCode")) == DEFAULT_STATION_CODE),
            None
        )

        if not local_status:
            print(f"[ntes_service] Station {DEFAULT_STATION_CODE} not found in route for train {train_no}")
            print(f"[ntes_service] Available station codes: {[s.get('stationCode') or s.get('station_code') for s in stations]}")
            return None

        # ── DELAY & TIME MAPPING ───────────────────────────────────────────────
        sched_arr  = local_status.get("sa") or local_status.get("sta") or local_status.get("arrivalTime") or local_status.get("scheduled_arrival") or ""
        sched_dep  = local_status.get("sd") or local_status.get("std") or local_status.get("departureTime") or local_status.get("scheduled_departure") or ""
        actual_arr = local_status.get("eta") or local_status.get("actual_arrival_time") or local_status.get("actual_arrival") or sched_arr
        actual_dep = local_status.get("etd") or local_status.get("actual_departure_time") or local_status.get("actual_departure") or sched_dep
        
        delay_min = "0"
        try:
            delay_val = local_status.get("delay_arrival") or local_status.get("delay")
            if delay_val is not None:
                delay_min = str(delay_val)
            elif sched_arr and actual_arr and (sched_arr != actual_arr):
                fmt = "%H:%M"
                t_sched  = datetime.strptime(sched_arr, fmt)
                t_actual = datetime.strptime(actual_arr, fmt)
                diff_min = (t_actual - t_sched).total_seconds() / 60
                if diff_min < 0:
                    diff_min += 1440
                delay_min = str(int(diff_min))
        except Exception:
            pass

        source = stations[0].get("stationName") or stations[0].get("station_name", "Source") if stations else "Source"
        dest   = stations[-1].get("stationName") or stations[-1].get("station_name", "Destination") if stations else "Destination"

        idx = stations.index(local_status)

        # Clean "--" or "--:--" values
        if actual_arr in ("--", "--:--"):
            actual_arr = ""
        if actual_dep in ("--", "--:--"):
            actual_dep = ""

        # Determine status and adjust blank times
        if idx == 0:
            # Originating from CBE
            actual_arr = ""
            status = "originating"
        elif idx == len(stations) - 1:
            # Terminating at CBE
            actual_dep = ""
            status = "terminating"
        else:
            # Passing through
            status = "delayed" if int(float(delay_min)) > 0 else "on_time"

        return {
            "train_name":     train_data.get("train_name") or train_data.get("train_name_full") or f"{source} - {dest} Express",
            "train_no":       train_no,
            "origin":         source,
            "destination":    dest,
            "platform":       str(local_status.get("expected_platform") or local_status.get("platform_number") or local_status.get("platform", "TBA")),
            "arrival_time":   actual_arr,
            "departure_time": actual_dep,
            "delay_duration": f"{delay_min} minutes" if delay_min != "0" else "0",
            "status":         status
        }

    except requests.exceptions.RequestException as e:
        status_code = e.response.status_code if e.response else "???"
        if status_code == 429:
            print(f"[ntes_service] ERROR: RapidAPI Quota Exceeded (429). Please check your plan.")
        else:
            print(f"[ntes_service] API Error ({status_code}): {e}")
        return None
    except Exception as e:
        print(f"[ntes_service] Unexpected Error: {e}")
        return None

def fetch_station_live_status(station_code: str, hours: int = 4):
    """
    Fetch upcoming trains for a specific station (e.g. CBE).
    Designed specifically for the irctc-api2.p.rapidapi.com host.
    """
    if not RAPIDAPI_KEY or RAPIDAPI_KEY == "your_rapidapi_key_here":
        return []

    # Map for the board endpoint on this specific host
    url = f"https://{RAPIDAPI_HOST}/liveStation"
    params = {
        "source": station_code,
        "hours": str(hours) # Must be '2', '4', '6', or '8'
    }
    headers = {
        "x-rapidapi-key": RAPIDAPI_KEY,
        "x-rapidapi-host": RAPIDAPI_HOST
    }

    try:
        print(f"[ntes_service] Fetching Live Board for {station_code} ({hours}h window)...")
        response = requests.get(url, headers=headers, params=params, timeout=12)
        if not response.ok:
            print(f"[ntes_service] Board API Error {response.status_code}: {response.text}")
            return []
        
        data = response.json()
        if not data.get("success"):
            print(f"[ntes_service] Board API Success False: {data.get('error')}")
            return []

        # Extraction logic for irctc-api2 structure
        data_body = data.get("data") or {}
        raw_list = data_body.get("trains") or []
        
        standardized = []
        for t in raw_list:
            # Map irctc-api2 fields to our internal format
            # Response uses trainNumber, trainName, scheduledArrival, scheduledDeparture, expectedArrival, expectedDeparture, delay, platform
            standardized.append({
                "train_name":   t.get("trainName") or "Unknown",
                "train_no":     t.get("trainNumber") or "00000",
                "platform":     str(t.get("platform") or "TBA"),
                "eta":          t.get("expectedArrival") or t.get("scheduledArrival") or "--:--",
                "etd":          t.get("expectedDeparture") or t.get("scheduledDeparture") or "--:--",
                "delay":        t.get("delay") or "00:00",
                "origin":       t.get("source") or station_code,
                "destination":  t.get("destination") or "Unknown"
            })
        
        return standardized # Return upcoming
    except Exception as e:
        print(f"[ntes_service] Live Board Exception: {e}")
        return []
