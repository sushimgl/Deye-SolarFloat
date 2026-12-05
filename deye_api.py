import hashlib
import os

import requests
from dotenv import load_dotenv
from datetime import datetime
from pathlib import Path

load_dotenv(Path(__file__).parent / ".env")

BASE_URL = os.environ["DEYE_BASE_URL"]
_token = None

def get_token() -> str:
    pw_hash = hashlib.sha256(os.environ["DEYE_PASSWORD"].encode()).hexdigest().lower()
    resp = requests.post(
        f"{BASE_URL}/account/token",
        params={"appId": os.environ["DEYE_APP_ID"]},
        json={
            "appSecret": os.environ["DEYE_APP_SECRET"],
            "email": os.environ["DEYE_EMAIL"],
            "password": pw_hash,
        },
        timeout=15,
    )
    data = resp.json()
    if not data.get("success", True):
        raise RuntimeError(f"Login failed: {data}")
    return data["accessToken"]


def post(path: str, token: str, body: dict | None = None) -> dict:
    resp = requests.post(
        f"{BASE_URL}{path}",
        headers={"Authorization": f"Bearer {token}"},
        json=body or {},
        timeout=15,
    )
    data = resp.json()
    if not data.get("success", True):
        raise RuntimeError(f"API error on {path}: {data}")
    return data


def get_station_latest(token: str, station_id: int) -> dict:
    return post("/station/latest", token, {"stationId": station_id})

def fetch_summary() -> dict:
    """Return the values the widget needs, logging in again if needed."""
    global _token
    station_id = int(os.environ["DEYE_STATION_ID"])
    raw = None
    for attempt in range(2):
        try:
            if _token is None:
                _token = get_token()
            raw = get_station_latest(_token, station_id)
            break
        except RuntimeError:
            _token = None
            if attempt == 1:
                raise

    charge = raw.get("chargePower") or 0
    discharge = raw.get("dischargePower") or 0
    return {
        "solar": raw.get("generationPower") or 0,
        "load": raw.get("consumptionPower") or 0,
        "soc": raw.get("batterySOC"),
        "battery_flow": charge - discharge,
        "grid": raw.get("gridPower"),
        "updated": datetime.fromtimestamp(raw["lastUpdateTime"]),
    }

if __name__ == "__main__":
    token = get_token()
    station_id = int(os.environ["DEYE_STATION_ID"])
    print(get_station_latest(token, station_id))