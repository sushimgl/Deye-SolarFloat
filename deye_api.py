import hashlib
import os

import requests
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.environ["DEYE_BASE_URL"]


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


if __name__ == "__main__":
    token = get_token()
    station_id = int(os.environ["DEYE_STATION_ID"])
    print(get_station_latest(token, station_id))