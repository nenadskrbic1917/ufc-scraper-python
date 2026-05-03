# UFC Scraper

A Python web scraper that collects comprehensive UFC data from Wikipedia and stores it in a MySQL database.

## Overview

Scrapes three data types in sequence:

1. **Events** — all UFC events with dates, locations, and status
2. **Fighters** — current roster plus historical fighters from event pages
3. **Fights** — full fight results including method, round, time, and weight class

## Tech Stack

- **Python 3** — BeautifulSoup4, Requests, mysql-connector-python, python-dotenv
- **MySQL** — relational schema with foreign keys and unique constraints to prevent duplicate rows on re-runs

## Prerequisites

- Python 3.8+
- MySQL 8.0+

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd ufc-scraper-python
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure the database connection

```bash
cp .env.example .env
```

Open `.env` and fill in your MySQL credentials:

```
DB_HOST=localhost
DB_USER=root
DB_PASSWORD=your_password
DB_NAME=cagerank
```

### 4. Create the schema

```bash
mysql -u root -p < db/schema.sql
```

## Usage

### Run the full scraper

```bash
python3 run_scraper.py
```

Runs all three steps in sequence: events → fighters → fights. A full scrape takes several hours due to Wikipedia's rate limits.

### View a database summary

```bash
python3 view_data.py
```

### Export data to JSON

```bash
python3 export_to_json.py
```

Outputs records to `exported_json_data/events/`, `.../fighters/`, and `.../fights/` as individual JSON files.

### Check and remove duplicates

```bash
python3 cleanup_duplicates.py
```

## Database Schema

| Table | Key columns |
|---|---|
| `events` | `id`, `name`, `event_number`, `event_date`, `location`, `status`, `wiki_url` |
| `fighters` | `id`, `full_name`, `weight_class`, `wins`, `losses`, `draws`, `status`, `wiki_url` |
| `fights` | `id`, `event_id`, `fighter1_id`, `fighter2_id`, `winner_id`, `method`, `round`, `time` |

All three scrapers use `INSERT IGNORE` with unique constraints on `wiki_url` (events, fighters) and `(event_id, fighter1_id, fighter2_id)` (fights) — safe to re-run at any time without creating duplicates.

## Project Structure

```
ufc-scraper-python/
├── run_scraper.py              # Orchestrates all 3 scraping steps
├── view_data.py                # Print a DB summary to the terminal
├── export_to_json.py           # Export all records to JSON files
├── cleanup_duplicates.py       # Find and remove duplicate rows
├── requirements.txt
├── scraper/
│   ├── improved_events_scraper.py
│   ├── improved_fights_scraper.py
│   ├── fighters_scraper.py
│   └── utils.py                # Shared text-cleaning helpers
└── db/
    ├── schema.sql              # Full schema — run once on fresh install
    └── database.py             # All DB helper functions
```

## Design Notes

- **Insertion order**: Wikipedia's "List of UFC events" lists upcoming events first. The scraper collects all events, sorts by date ascending, then inserts — so `UFC 1` gets `id=1`.
- **Fighter stubs**: The fights scraper calls `get_or_create_fighter_id`, which creates a minimal stub record for any fighter not yet scraped. No fight is silently dropped due to a missing fighter entry.
- **Rate limiting**: `time.sleep` calls are intentionally spread throughout to be respectful to Wikipedia's servers.
