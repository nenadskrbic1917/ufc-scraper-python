"""
Improved UFC Events Scraper.

Key fixes:
- Parses table headers to correctly identify number/date/venue/location columns
- Collects ALL events first, sorts by date ASC, then inserts — so UFC 1 gets id=1
- Extracts event_number from the '#' column (or event name as fallback)
- Location is built only from the venue and location columns, not all remaining cells
- Errors are printed instead of silently swallowed
"""
import requests
from bs4 import BeautifulSoup
from datetime import datetime, date
import sys
import os
import re
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import insert_event, get_connection


def scrape_all_ufc_events():
    url = "https://en.wikipedia.org/wiki/List_of_UFC_events"

    print(f"{'='*60}")
    print("UFC EVENTS SCRAPER")
    print(f"{'='*60}\n")
    print(f"Fetching: {url}\n")

    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"Error fetching page: {e}")
        return 0

    soup = BeautifulSoup(response.content, 'lxml')
    tables = soup.find_all('table', class_='wikitable')
    print(f"Found {len(tables)} tables\n")

    all_events = []
    seen_urls = set()

    for table_idx, table in enumerate(tables, 1):
        rows = table.find_all('tr')
        if not rows:
            continue

        col_map = get_column_map(rows[0])

        for row in rows[1:]:
            event = process_event_row(row, col_map)
            if event and event['wiki_url'] not in seen_urls:
                seen_urls.add(event['wiki_url'])
                all_events.append(event)

    print(f"\nTotal unique events collected: {len(all_events)}")

    all_events.sort(key=lambda e: e['event_date'] if e['event_date'] else '9999-99-99')

    print("Inserting events in chronological order...\n")

    events_inserted = 0
    for event in all_events:
        try:
            event_id = insert_event(event)
            if event_id:
                events_inserted += 1
                if events_inserted % 50 == 0:
                    print(f"  ✓ {events_inserted} events inserted...")
        except Exception as e:
            print(f"  ✗ Error inserting '{event['name']}': {e}")

    print(f"\n{'='*60}")
    print("SCRAPING COMPLETE!")
    print(f"{'='*60}")
    print(f"Events collected : {len(all_events)}")
    print(f"New events inserted: {events_inserted}")

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM events")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM events WHERE status = 'Past'")
        past = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM events WHERE status = 'Upcoming'")
        upcoming = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        print(f"\nDatabase totals — Past: {past} | Upcoming: {upcoming} | Total: {total}")
    except Exception as e:
        print(f"Could not fetch DB summary: {e}")

    print(f"{'='*60}\n")
    return events_inserted


def get_column_map(header_row):
    """
    Inspects the header row (tr with th elements) and returns a dict mapping
    semantic column names to their cell index.

    Recognised columns: 'number', 'event', 'date', 'venue', 'location'
    """
    col_map = {}
    headers = header_row.find_all(['th', 'td'])
    for idx, cell in enumerate(headers):
        text = cell.get_text(strip=True).lower()
        if text in ('#', 'no', 'no.', 'num', 'number'):
            col_map.setdefault('number', idx)
        elif 'event' in text:
            col_map.setdefault('event', idx)
        elif 'date' in text:
            col_map.setdefault('date', idx)
        elif 'venue' in text or 'arena' in text:
            col_map.setdefault('venue', idx)
        elif 'location' in text or 'city' in text or 'site' in text:
            col_map.setdefault('location', idx)
    return col_map


def process_event_row(row, col_map):
    """
    Extracts one event from a table row using the column map.
    Returns a dict or None if the row doesn't look like a valid event.
    """
    cells = row.find_all(['td', 'th'])
    if len(cells) < 3:
        return None

    event_idx = col_map.get('event')
    event_link = None

    if event_idx is not None and event_idx < len(cells):
        event_link = _find_ufc_link(cells[event_idx])

    if not event_link:
        for idx, cell in enumerate(cells):
            link = _find_ufc_link(cell)
            if link:
                event_link = link
                event_idx = idx
                break

    if not event_link:
        return None

    event_name = event_link.get_text(strip=True)
    href = event_link.get('href', '')
    if not href:
        return None
    event_wiki_url = "https://en.wikipedia.org" + href

    event_number = None
    num_idx = col_map.get('number')
    if num_idx is not None and num_idx < len(cells):
        num_text = cells[num_idx].get_text(strip=True).replace(',', '').strip()
        if num_text.isdigit():
            event_number = int(num_text)

    if event_number is None:
        match = re.match(r'^UFC\s+(\d+)\s*$', event_name)
        if match:
            event_number = int(match.group(1))

    event_date = None
    date_idx = col_map.get('date')
    if date_idx is not None and date_idx < len(cells):
        date_text = cells[date_idx].get_text(strip=True)
        event_date = parse_event_date(date_text)

    if not event_date:
        for idx, cell in enumerate(cells):
            if idx == event_idx:
                continue
            text = cell.get_text(strip=True)
            if re.search(r'(January|February|March|April|May|June|July|August|'
                         r'September|October|November|December)\s+\d{1,2},\s+\d{4}', text):
                event_date = parse_event_date(text)
                if event_date:
                    break

    parts = []
    venue_idx = col_map.get('venue')
    if venue_idx is not None and venue_idx < len(cells):
        venue = _clean(cells[venue_idx].get_text(strip=True))
        if venue:
            parts.append(venue)

    loc_idx = col_map.get('location')
    if loc_idx is not None and loc_idx < len(cells):
        loc = _clean(cells[loc_idx].get_text(strip=True))
        if loc:
            parts.append(loc)

    location = ", ".join(parts) if parts else "TBD"
    if len(location) > 255:
        location = location[:255]

    status = determine_status(event_date) if event_date else 'Unknown'

    return {
        "name": event_name,
        "event_number": event_number,
        "location": location,
        "event_date": event_date,
        "status": status,
        "wiki_url": event_wiki_url,
    }


def _find_ufc_link(cell):
    """Returns the first <a> in a cell that points to a UFC event page, or None."""
    for link in cell.find_all('a'):
        href = link.get('href', '')
        if ('/wiki/UFC' in href and
                not any(skip in href for skip in ['File:', 'Category:', 'Portal:', 'Help:', 'Template:', 'Talk:'])):
            return link
    return None


def _clean(text):
    """Remove Wikipedia citation markers and normalise whitespace."""
    text = re.sub(r'\[\d+\]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def parse_event_date(date_text):
    """Parses various date formats from Wikipedia into YYYY-MM-DD."""
    date_text = _clean(date_text)

    formats = [
        '%B %d, %Y',
        '%b %d, %Y',
        '%B %d,%Y',
        '%b %d,%Y',
        '%Y-%m-%d',
        '%d %B %Y',
        '%d %b %Y',
    ]
    for fmt in formats:
        try:
            return datetime.strptime(date_text, fmt).strftime('%Y-%m-%d')
        except ValueError:
            continue

    match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_text)
    if match:
        return match.group(0)

    return None


def determine_status(event_date):
    """Returns 'Past' or 'Upcoming' based on today's date."""
    try:
        return 'Past' if datetime.strptime(event_date, '%Y-%m-%d').date() < date.today() else 'Upcoming'
    except Exception:
        return 'Unknown'


if __name__ == "__main__":
    scrape_all_ufc_events()
