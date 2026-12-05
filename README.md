# Deye SolarFloat

A small always-on-top desktop widget for Windows that shows live data from your Deye solar system, using the [Deye Cloud OpenAPI](https://developer.deyecloud.com/).

> **Unofficial project.** Not affiliated with or endorsed by Deye. Use your own API credentials and follow the Deye Developer Agreement.

<!-- Add a screenshot or GIF here, with your location and device details hidden:
![Deye SolarFloat screenshot](docs/screenshot.png)
-->

## Features

- Live **solar**, **home load**, **battery** (percentage and charge/discharge power), and **grid** values
- Frameless, always-on-top card that you can drag anywhere on your screen
- Built-in **sign-in window**: no config files to edit, and it lists your stations so you can pick one
- Credentials stored securely: secrets go in **Windows Credential Manager**, not in a text file
- Remembers its position between launches
- Battery line is coloured by state (green when charging, orange when discharging)
- Optional **Start with Windows** toggle in the right-click menu
- Data is fetched on a background thread, so the UI never freezes
- Automatic re-login if the API token expires
- Everything runs locally. Your credentials never leave your machine except to talk to Deye's API

## Requirements

- Windows 10 or 11
- A Deye Cloud account with at least one plant (solar system)
- A free Deye developer application for your **AppID** and **AppSecret** (see below)

## Download

1. Go to the [Releases page](https://github.com/sushimgl/Deye-SolarFloat/releases) and download the latest `DeyeSolarFloat` file.
2. Unzip it if needed and run `DeyeSolarFloat.exe`.
3. Windows SmartScreen may warn about an unrecognised app because the exe isn't code-signed. Click **More info**, then **Run anyway**.
4. Sign in when the window appears (see [First run](#first-run)).

## Get your API credentials

Deye requires each user to create their own developer application. It's free and takes a minute.

1. Sign in at [developer.deyecloud.com](https://developer.deyecloud.com/) with your Deye Cloud account.
2. Open **Application** and create a new application.
3. Tick **Station Monitoring** and **Device Monitoring**. The widget only reads data, so you don't need Commission Control.
4. Verify your email, accept the terms, and create the application.
5. Copy the **AppID** and **AppSecret**. Treat the secret like a password.

## First run

When you start the app for the first time, a sign-in window asks for:

| Field | Description |
|---|---|
| Base URL | API address for your data center (check the developer portal's API documentation) |
| AppID / AppSecret | From the developer portal |
| Deye email / password | Your Deye Cloud login |

Click **Connect and load stations**, choose your plant from the dropdown, and press **Save**. The widget appears.

Your AppSecret and password are stored in Windows Credential Manager. The other settings are saved in `%APPDATA%\DeyeSolarFloat\config.json`.

## Usage

| Action | How |
|---|---|
| Move the widget | Left-click and drag |
| Refresh now | Right-click, then **Refresh now** |
| Change account or station | Right-click, then **Settings…** |
| Start with Windows | Right-click, then tick **Start with Windows** |
| Remove saved credentials | Right-click, then **Sign out and quit** |
| Quit | Right-click, then **Quit** |

The refresh interval is set by `REFRESH_MS` in `widget.py`.

## Run from source

```bash
git clone https://github.com/sushimgl/Deye-SolarFloat.git
cd Deye-SolarFloat

python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python widget.py
```

Requires Python 3.12 or newer. The sign-in window appears on first run.

For development you can also copy `.env.example` to `.env` and fill it in. It's used as a fallback when no saved settings exist. `.env` is ignored by git, so never commit it.

### Build the exe

```bash
pip install pyinstaller
pyinstaller --onefile --noconsole --hidden-import keyring.backends.Windows --name DeyeSolarFloat widget.py
```

The result is `dist\DeyeSolarFloat.exe`.

## How it works

- `deye_api.py` logs in (the password is sent as a lowercase SHA-256 hash, as Deye requires), caches the token, and reads live station data from `/station/latest`.
- `config.py` loads and saves settings, keeping secrets in Windows Credential Manager via `keyring`.
- `settings.py` is the sign-in dialog. It tests the login and lists your stations.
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
├── config.py         # Settings and credential storage
├── settings.py       # Sign-in dialog
├── widget.py         # PySide6 desktop widget
├── startup.py        # "Start with Windows" helper
├── requirements.txt
├── .env.example      # Optional developer fallback
├── LICENSE
└── README.md
```

## Roadmap

- Proper installer (Setup wizard with Start Menu shortcut)
- Optional compact and expanded layouts
- Local (non-cloud) data source for faster updates

## License

MIT. See [LICENSE](LICENSE).