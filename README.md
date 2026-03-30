

# Atlas Engine

Atlas Engine is a Python desktop application for automated business lead discovery, enrichment, and management. It combines API-based and web scraping techniques to gather, score, and organize business leads for review and export.

---

## Table of Contents
- [Features](#features)
- [How It Works](#how-it-works)
- [Architecture Diagram](#architecture-diagram)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Advantages](#advantages)
- [Known Issues & Limitations](#known-issues--limitations)
- [Folder Structure](#folder-structure)
- [Contributing](#contributing)
- [License](#license)

---

## Features
- **Automated lead discovery**: Input business niche, city, area, and keywords to generate search queries.
- **Multi-source data**: Pulls business data from Google Places API, Google Custom Search API, OpenStreetMap, and public websites.
- **Data extraction**: Extracts business name, category, phone, email, website, social links, and address.
- **Lead scoring**: Ranks leads based on data completeness and relevance.
- **Local storage**: Saves leads in a local SQLite database.
- **Review & management**: Approve, reject, edit, and export leads via a modern desktop UI.
- **Extensible**: Modular codebase for adding new data sources or extraction logic.

---

## How It Works
1. **User Input**: Enter business niche, city, area, and keywords in the app UI.
2. **Query Generation**: The engine builds search queries for APIs and web scraping.
3. **Data Collection**:
  - Uses Google Places API, Google Custom Search API, and OpenStreetMap to find business listings.
  - Scrapes discovered websites for additional details.
4. **Data Extraction**: Extracts structured data (name, contact, socials, address, etc.) from API results and web pages.
5. **Lead Scoring**: Assigns a score to each lead based on data quality and relevance.
6. **Storage**: Stores leads in a local SQLite database.
7. **Review & Export**: Users can review, edit, approve/reject, and export leads from the UI.

---

## Architecture Diagram

```mermaid
flowchart TD
   A[User Input: Niche, City, Area, Keywords] --> B[Lead Discovery Engine]
   B --> C[API Data Sources]
   C --> C1[Google Places API]
   C --> C2[Google Custom Search API]
   C --> C3[OpenStreetMap/Nominatim/Overpass]
   B --> D[Website Scraper]
   D --> E[Data Extraction]
   E --> F[Lead Scoring]
   F --> G[SQLite Storage]
   G --> H[Review & Export UI]
   H --> I[User Actions: Approve, Reject, Edit, Export]
   B -.->|No API Keys| D
   D -.->|Fallback| E
```

---

## Installation

1. **Clone the repository**
  ```bash
  git clone https://github.com/yourusername/Atlas-Engine.git
  cd Atlas-Engine
  ```
2. **Install dependencies**
  ```bash
  py -3.13 -m pip install -r requirements.txt
  ```
3. **Run the application**
  ```bash
  py -3.13 main.py
  ```

---

## Usage
- Launch the app and log in (default: `root` / `1234`).
- Enter your search criteria (niche, city, area, keywords).
- Click to start lead discovery.
- Review, approve, reject, or edit leads in the UI.
- Export leads as needed.

---

## Configuration
- Open the **Settings** tab in the app.
- Enter your Google CSE API key, CSE CX, and Google Places API key for best results.
- Set your default country.
- The app works without Google keys, but Google-based discovery will be disabled.

---

## Advantages
- **No cloud dependency**: All data is stored locally; no external servers required.
- **Multi-source enrichment**: Combines APIs and scraping for richer data.
- **User-friendly UI**: Modern desktop interface for easy review and export.
- **Extensible**: Easily add new data sources or extraction logic.
- **Privacy**: Your leads and data never leave your machine.

---

## Known Issues & Limitations
- **API keys required** for Google-based discovery; without them, only open data and scraping are used.
- **Scraping limitations**: Some websites may block scraping or use anti-bot measures.
- **Data quality**: Extracted data depends on source quality and may require manual review.
- **Windows-focused**: Tested primarily on Windows; Linux/Mac support may require tweaks.
- **No cloud sync**: All data is local; no built-in cloud backup.

---

## Folder Structure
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
│     ├─ main_window2.py
│     └─ styles.py
├─ extension/
│  ├─ background.js
│  ├─ content.js
│  ├─ manifest.json
│  ├─ popup.html
│  └─ popup.js
```

---

## Contributing
Pull requests and issues are welcome! Please open an issue to discuss major changes first.

---

## License
This project is licensed under the MIT License.
