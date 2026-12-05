import json
import os
import sys
from pathlib import Path

import keyring
from dotenv import load_dotenv

APP = "DeyeSolarFloat"
CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP
CONFIG_FILE = CONFIG_DIR / "config.json"

KEYS = ("base_url", "app_id", "app_secret", "email", "password", "station_id")
SECRET_KEYS = ("app_secret", "password")
ENV_MAP = {
    "base_url": "DEYE_BASE_URL",
    "app_id": "DEYE_APP_ID",
    "app_secret": "DEYE_APP_SECRET",
    "email": "DEYE_EMAIL",
    "password": "DEYE_PASSWORD",
    "station_id": "DEYE_STATION_ID",
}

BASE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
load_dotenv(BASE_DIR / ".env")  # optional fallback for development


def load() -> dict:
    cfg = {}
    if CONFIG_FILE.exists():
        cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    for key in SECRET_KEYS:
        value = keyring.get_password(APP, key)
        if value:
            cfg[key] = value
    for key, env_name in ENV_MAP.items():
        if not cfg.get(key) and os.environ.get(env_name):
            cfg[key] = os.environ[env_name]
    return cfg


def save(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    public = {k: v for k, v in cfg.items() if k in KEYS and k not in SECRET_KEYS}
    CONFIG_FILE.write_text(json.dumps(public, indent=2), encoding="utf-8")
    for key in SECRET_KEYS:
        keyring.set_password(APP, key, cfg[key])


def is_complete(cfg: dict) -> bool:
    return all(cfg.get(k) for k in KEYS)


def clear() -> None:
    CONFIG_FILE.unlink(missing_ok=True)
    for key in SECRET_KEYS:
        try:
            keyring.delete_password(APP, key)
        except keyring.errors.PasswordDeleteError:
            pass