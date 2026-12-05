# Deye SolarFloat

A small always-on-top desktop widget for Windows that shows live data from your Deye solar system, using the [Deye Cloud OpenAPI](https://developer.deyecloud.com/).

> **Unofficial project.** Not affiliated with or endorsed by Deye. Use your own API credentials and follow the Deye Developer Agreement.

<!-- Add a screenshot or GIF here, with your location and device details hidden:
![Deye SolarFloat screenshot](docs/screenshot.png)
-->

## Features

- Live **solar**, **home load**, **battery** (percentage and charge/discharge power), and **grid** values
- Frameless, always-on-top card that you can drag anywhere on your screen
- Remembers its position between launches
- Battery line is coloured by state (green when charging, orange when discharging)
- Optional **Start with Windows** toggle in the right-click menu
- Data is fetched on a background thread, so the UI never freezes
- Automatic re-login if the API token expires
- Everything runs locally. Your credentials never leave your machine except to talk to Deye's API

## Requirements

- Windows 10 or 11
- Python 3.12 or newer
- A Deye Cloud account with at least one plant (solar system)
- A Deye developer application (free) for your **AppID** and **AppSecret**

## Setup

### 1. Get your API credentials

1. Sign in at [developer.deyecloud.com](https://developer.deyecloud.com/) with your Deye Cloud account.
2. Open **Application** and create a new application.
3. Tick **Station Monitoring** and **Device Monitoring**. The widget only reads data, so you don't need Commission Control.
4. Verify your email, accept the terms, and create the application.
5. Copy the **AppID** and **AppSecret**. Treat the secret like a password.

### 2. Install

```bash
git clone https://github.com/sushimgl/Deye-SolarFloat.git
cd Deye-SolarFloat.git

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure

Copy `.env.example` to `.env` and fill in your values:

```
DEYE_BASE_URL=https://eu1-developer.deyecloud.com/v1.0
DEYE_APP_ID=your_app_id
DEYE_APP_SECRET=your_app_secret
DEYE_EMAIL=your_deye_cloud_email
DEYE_PASSWORD=your_deye_cloud_password
DEYE_STATION_ID=your_station_id
```

| Variable | Description |
|---|---|
| `DEYE_BASE_URL` | API address for your data center (check the developer portal's API documentation) |
| `DEYE_APP_ID` / `DEYE_APP_SECRET` | From the developer portal |
| `DEYE_EMAIL` / `DEYE_PASSWORD` | Your Deye Cloud login |
| `DEYE_STATION_ID` | Your plant's ID (see below) |

**Finding your station ID:** run `python deye_api.py` once while it still prints the station list. The `id` field of your plant is the value you need.

> `.env` holds secrets and is ignored by git. Never commit it.

### 4. Run

```bash
python widget.py
```

## Usage

| Action | How |
|---|---|
| Move the widget | Left-click and drag |
| Refresh now | Right-click, then **Refresh now** |
| Start with Windows | Right-click, then tick **Start with Windows** |
| Quit | Right-click, then **Quit** |

The refresh interval is set by `REFRESH_MS` in `widget.py`.

## How it works

- `deye_api.py` logs in (the password is sent as a lowercase SHA-256 hash, as Deye requires), caches the token, and reads live station data from `/station/latest`.
- `widget.py` is a PySide6 (Qt) window. A timer triggers a background fetch, and the result updates the labels.
- Battery power follows the Deye app's convention: negative means charging, positive means discharging.

## Limitations

- **Cloud data is not real time.** Deye's cloud typically updates every few minutes, so polling faster won't give you fresher numbers and may hit API rate limits.
- Values can differ slightly from the Deye web app because of timing.
- The grid value depends on what your system reports to the API. It shows "—" when no value is available.
- Tested with a hybrid inverter and battery system. Other setups may report different fields.

## Project structure

```
.
├── deye_api.py       # API client: login and data fetching
├── widget.py         # PySide6 desktop widget
├── startup.py        # "Start with Windows" helper
├── requirements.txt
├── .env.example
└── README.md
```

## Roadmap

- Package as a standalone `.exe`
- Settings window instead of editing `.env`
- Optional compact and expanded layouts
- Local (non-cloud) data source for faster updates

## License

MIT. See [LICENSE](LICENSE).
