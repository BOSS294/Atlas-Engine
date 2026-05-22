# USA Scrapper v2

USA Scrapper v2 is a free-data local business collector for USA and Canada regions.

## What it does

- Collects public business records from OpenStreetMap via Overpass and Nominatim
- Targets a state, province, or territory
- Captures business name, category, address, website URL, email, and phone when available
- Can visit business websites to discover emails from public contact pages
- Exports results to CSV or JSON

## Data source

This version is designed around free public sources:

- OpenStreetMap / Overpass API
- Nominatim for region geocoding
- Public business websites when website URLs are available

## Run

```bash
pip install -r requirements.txt
python main.py
```

## Notes

- Results depend on the completeness of OpenStreetMap data in the selected region.
- Website and email discovery only works when a business has a public website or public contact page.
- Use the app responsibly and follow the source site terms and local regulations.
