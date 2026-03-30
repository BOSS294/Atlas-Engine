
# Atlas Engine

Atlas Engine is a Python lead discovery and enrichment desktop app.

## What it does

- Takes business niche, city, area, and keyword filters
- Builds lead discovery queries automatically
- Pulls business data from:
  - Google Places API (if configured)
  - Google Custom Search JSON API (if configured)
  - OpenStreetMap / Nominatim / Overpass
  - Public business websites discovered from search results
- Extracts:
  - business name
  - category
  - phone number
  - email
  - website
  - Instagram / Facebook / LinkedIn
  - address
- Scores and stores leads locally in SQLite
- Lets you review, approve, reject, edit, and export leads

## Install

```bash
py -3.13 -m pip install -r requirements.txt
```

## Run

```bash
py -3.13 main.py
```

## Default login

- Username: `root`
- Password: `1234`

## Setup for best results

Open the **Settings** tab and fill:

- Google CSE API key
- Google CSE CX
- Google Places API key
- Default country

The app can still run without Google keys, but Google-based discovery will be disabled until the keys are added.

## Recommended folders

```text
Atlas-Engine/
├─ main.py
├─ requirements.txt
├─ atlas_config.json
├─ atlas.sqlite3
├─ app/
│  ├─ api_clients.py
│  ├─ bridge.py
│  ├─ config.py
│  ├─ db.py
│  ├─ extractors.py
│  ├─ models.py
│  ├─ scraper.py
│  ├─ scoring.py
│  ├─ search_engine.py
│  ├─ utils.py
│  ├─ website_check.py
│  └─ ui/
│     ├─ app.py
│     ├─ login.py
│     ├─ main_window.py
│     └─ styles.py
```
