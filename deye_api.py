import hashlib
from datetime import datetime

import requests

import config

_token = None


def reset() -> None:
    """Forget the cached token (call after settings change)."""
    global _token
    _token = None


def _post(cfg: dict, path: str, token: str | None = None,
          body: dict | None = None, params: dict | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resp = requests.post(
        f"{cfg['base_url'].rstrip('/')}{path}",
        params=params, headers=headers, json=body or {}, timeout=15,
    )
    data = resp.json()
    # Deye can report errors with HTTP 200, so check the body too
    if not data.get("success", True):
        raise RuntimeError(data.get("msg") or str(data))
    return data


def get_token(cfg: dict) -> str:
    pw_hash = hashlib.sha256(cfg["password"].encode()).hexdigest().lower()
    data = _post(
        cfg, "/account/token",
        params={"appId": cfg["app_id"]},
        body={"appSecret": cfg["app_secret"], "email": cfg["email"], "password": pw_hash},
    )
    return data["accessToken"]


def list_stations(cfg: dict) -> list:
    token = get_token(cfg)
    return _post(cfg, "/station/list", token, {"page": 1, "size": 20}).get("stationList", [])

def _battery_power(raw: dict) -> float:
    """Positive = battery is outputting power, negative = battery is charging."""
    power = raw.get("batteryPower")
    if power is not None:
        return power
    return (raw.get("dischargePower") or 0) - (raw.get("chargePower") or 0)

def fetch_summary() -> dict:
    global _token
    cfg = config.load()
    raw = None
    for attempt in range(2):
        try:
            if _token is None:
                _token = get_token(cfg)
            raw = _post(cfg, "/station/latest", _token, {"stationId": int(cfg["station_id"])})
            break
        except RuntimeError:
            _token = None  # force a fresh login, then retry once
            if attempt == 1:
                raise

    return {
        "solar": raw.get("generationPower") or 0,
        "load": raw.get("consumptionPower") or 0,
        "soc": raw.get("batterySOC"),
        "battery_flow": _battery_power(raw),
        "grid": raw.get("gridPower"),
        "updated": datetime.fromtimestamp(raw["lastUpdateTime"]),
    }