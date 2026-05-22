# Lead Scraper Pro

Public-business lead discovery for USA and Canada.

## What it does
- Uses OpenStreetMap / Overpass as the business seed source
- Enriches each business from its public website
- Extracts:
  - email addresses
  - phone numbers
  - social profile links
  - website presence
  - address / category / raw OSM tags
- Exports CSV and Excel

## Run it
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Recommended search style
Use a keyword plus a city/state/province for best quality.
Examples:
- `plumber` + `Texas`
- `dentist` + `Ontario`
- `roofing` + `California`

## Notes
- This tool only collects public business contact data.
- Website crawling is conservative and rate-limited.
- For highest quality, search in smaller regions instead of the entire country.
