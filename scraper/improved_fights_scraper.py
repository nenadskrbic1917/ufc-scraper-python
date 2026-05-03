"""
Improved UFC Fights Scraper.

Key fixes:
- Collects all fights per event first, then post-processes to correctly
  identify the main event (first fight encountered on the main card)
- get_or_create_fighter_id now creates a stub record for unknown fighters
  so no fight is silently dropped due to a missing fighter
- fight_order resets to 1 for each event
- Errors are printed, not silently swallowed
"""
import requests
from bs4 import BeautifulSoup
import sys
import os
import re
import time
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import (insert_fight, get_connection, get_fighter_by_name,
                         get_fighter_by_wiki_url, insert_fighter_stub)
from scraper.utils import _clean


def scrape_all_ufc_fights():
    print(f"\n{'#'*60}")
    print("UFC FIGHTS SCRAPER")
    print(f"{'#'*60}\n")

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, wiki_url, event_date
        FROM events
        WHERE wiki_url IS NOT NULL
        ORDER BY event_date ASC
    """)
    events = cursor.fetchall()
    cursor.close()
    conn.close()

    total_events = len(events)
    print(f"Found {total_events} events to process\n")

    total_fights_inserted = 0
    events_with_fights = 0
    events_without_fights = 0

    for idx, (event_id, event_name, event_url, event_date) in enumerate(events, 1):
        try:
            print(f"\n[{idx}/{total_events}] {event_name} ({event_date})")

            fights_count = scrape_event_page(event_id, event_url)

            if fights_count > 0:
                total_fights_inserted += fights_count
                events_with_fights += 1
                print(f"  ✓ Inserted {fights_count} fights")
            else:
                events_without_fights += 1
                print(f"  ⊗ No fights found")

            if idx % 10 == 0:
                time.sleep(1)
                print(f"\n  Progress: {events_with_fights} events with fights, "
                      f"{total_fights_inserted} total fights")

        except Exception as e:
            print(f"  ✗ Error processing {event_name}: {e}")
            continue

    print(f"\n{'#'*60}")
    print("SCRAPING COMPLETE!")
    print(f"{'#'*60}")
    print(f"Total events processed : {total_events}")
    print(f"Events with fights     : {events_with_fights}")
    print(f"Events without fights  : {events_without_fights}")
    print(f"Total fights inserted  : {total_fights_inserted}")
    print(f"{'#'*60}\n")

    return total_fights_inserted


def scrape_event_page(event_id, event_url):
    """
    Scrapes all fights from a single UFC event page.

    Collects all fights into a list first, then:
    1. Identifies the main event (first fight on the main card)
    2. Inserts all fights that have both fighters resolved
    """
    try:
        response = requests.get(event_url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'lxml')
    except Exception as e:
        print(f"  ✗ Could not fetch {event_url}: {e}")
        return 0

    fight_tables = soup.find_all('table', class_='toccolours')

    if not fight_tables:
        results_header = soup.find(['h2', 'h3'], string=re.compile(r'Results?', re.I))
        if results_header:
            fight_tables = []
            for sibling in results_header.find_next_siblings():
                if sibling.name == 'table':
                    fight_tables.append(sibling)
                elif sibling.name in ['h2', 'h3']:
                    break

    collected_fights = []
    fight_order = 0
    is_main_card = True  

    for table in fight_tables:
        if not is_fight_card_table(table):
            continue

        preceding = table.find_previous(['h3', 'h4', 'caption'])
        if preceding:
            text = preceding.get_text(strip=True).lower()
            if 'prelim' in text or 'preliminary' in text or 'early' in text:
                is_main_card = False
            elif 'main' in text or 'final' in text:
                is_main_card = True

        for row in table.find_all('tr'):
            cells = row.find_all(['td', 'th'])
            if len(cells) < 3:
                continue

            if cells[0].get('colspan') or len(cells) == 1:
                row_text = row.get_text(strip=True).lower()
                if 'main' in row_text and 'prelim' not in row_text:
                    is_main_card = True
                elif 'prelim' in row_text or 'preliminary' in row_text or 'early' in row_text:
                    is_main_card = False
                continue

            fight_data = extract_fight_from_row(cells, event_id)
            if fight_data:
                fight_order += 1
                fight_data['fight_order'] = fight_order
                fight_data['_is_main_card'] = is_main_card
                fight_data['is_main_event'] = False  
                collected_fights.append(fight_data)

    main_event_marked = False
    for fight in collected_fights:
        if fight.get('_is_main_card') and not main_event_marked:
            fight['is_main_event'] = True
            main_event_marked = True

    fights_inserted = 0
    for fight_data in collected_fights:
        if fight_data.get('fighter1_id') and fight_data.get('fighter2_id'):
            try:
                insert_fight(fight_data)
                fights_inserted += 1
            except Exception as e:
                print(f"  Warning: Could not insert fight (event_id={event_id}): {e}")

    return fights_inserted


def is_fight_card_table(table):
    """Returns True if the table looks like a UFC fight card."""
    text = table.get_text().lower()
    keywords = ['method', 'round', 'time', 'weight', 'def.', 'vs', 'decision',
                'submission', 'ko', 'tko', 'bout']
    return sum(1 for kw in keywords if kw in text) >= 3


def extract_fight_from_row(cells, event_id):
    """
    Extracts fight data from a table row.
    Returns a fight dict if both fighters are found, otherwise None.
    """
    fight_data = {
        'event_id': event_id,
        'fight_order': 0,
        'is_title_fight': False,
        'fighter1_id': None,
        'fighter2_id': None,
        'winner_id': None,
        'method': None,
        'method_details': None,
        'round': None,
        'time': None,
        'weight_class': None,
        'referee': None,
        'bonus_award': None,
    }

    fighter1_idx = separator_idx = fighter2_idx = None
    method_idx = round_idx = time_idx = weight_idx = None

    for idx, cell in enumerate(cells):
        text = cell.get_text(strip=True).lower()

        if text in ('vs', 'vs.', 'v', 'def.', 'def', 'defeated'):
            separator_idx = idx
            if idx > 0:
                fighter1_idx = idx - 1
            if idx < len(cells) - 1:
                fighter2_idx = idx + 1

        if weight_idx is None and any(wc in text for wc in [
                'weight', 'heavyweight', 'lightweight', 'welterweight',
                'middleweight', 'featherweight', 'bantamweight',
                'flyweight', 'catchweight', 'n/a']):
            weight_idx = idx

        if method_idx is None and any(m in text for m in [
                'ko', 'tko', 'submission', 'decision', 'unanimous',
                'split', 'majority', 'nc', 'dq', 'draw']):
            method_idx = idx

        if round_idx is None and text.isdigit() and int(text) <= 5:
            round_idx = idx

        if time_idx is None and re.match(r'^\d{1,2}:\d{2}$', text):
            time_idx = idx

    if fighter1_idx is None or fighter2_idx is None:
        if len(cells) >= 7:
            weight_idx = weight_idx or 0
            fighter1_idx, separator_idx, fighter2_idx = 1, 2, 3
            method_idx = method_idx or 4
            round_idx = round_idx or 5
            time_idx = time_idx or 6
        elif len(cells) >= 6:
            fighter1_idx, separator_idx, fighter2_idx = 0, 1, 2
            weight_idx = weight_idx or 3
            method_idx = method_idx or 4
            round_idx = round_idx or 5
            if len(cells) > 6:
                time_idx = time_idx or 6

    if weight_idx is not None and weight_idx < len(cells):
        wt = cells[weight_idx].get_text(strip=True)
        if wt and wt.lower() != 'weight class':
            fight_data['weight_class'] = _clean(wt)
            if 'championship' in wt.lower() or 'title' in wt.lower():
                fight_data['is_title_fight'] = True

    if fighter1_idx is not None and fighter1_idx < len(cells):
        name, url = _extract_fighter_link(cells[fighter1_idx])
        if name and url:
            fight_data['fighter1_id'] = get_or_create_fighter_id(name, url)

    if fighter2_idx is not None and fighter2_idx < len(cells):
        name, url = _extract_fighter_link(cells[fighter2_idx])
        if name and url:
            fight_data['fighter2_id'] = get_or_create_fighter_id(name, url)

    if method_idx is not None and method_idx < len(cells):
        method_text = cells[method_idx].get_text(strip=True)
        fight_data['method'] = categorize_method(method_text)
        fight_data['method_details'] = method_text

    if round_idx is not None and round_idx < len(cells):
        try:
            fight_data['round'] = int(cells[round_idx].get_text(strip=True))
        except ValueError:
            pass

    if time_idx is not None and time_idx < len(cells):
        t = cells[time_idx].get_text(strip=True)
        if re.match(r'^\d{1,2}:\d{2}$', t):
            fight_data['time'] = t

    if separator_idx is not None and separator_idx < len(cells):
        sep = cells[separator_idx].get_text(strip=True).lower()
        if sep in ('def.', 'def', 'defeated'):
            fight_data['winner_id'] = fight_data['fighter1_id']
        elif fighter1_idx is not None and fighter2_idx is not None:
            f1_bold = cells[fighter1_idx].find(['b', 'strong'])
            f2_bold = cells[fighter2_idx].find(['b', 'strong'])
            if f1_bold and not f2_bold:
                fight_data['winner_id'] = fight_data['fighter1_id']
            elif f2_bold and not f1_bold:
                fight_data['winner_id'] = fight_data['fighter2_id']

    if fight_data['fighter1_id'] and fight_data['fighter2_id']:
        return fight_data
    return None


def _extract_fighter_link(cell):
    """Returns (name, full_wiki_url) from the first valid fighter link in a cell."""
    for link in cell.find_all('a'):
        href = link.get('href', '')
        if not href:
            continue
        if any(skip in href for skip in ['File:', 'Category:', 'Portal:', 'Help:',
                                          'Template:', 'Talk:', 'Wikipedia:', 'Special:', '#']):
            continue
        name = link.get_text(strip=True)
        if len(name) >= 2:
            return name, "https://en.wikipedia.org" + href
    return None, None


def get_or_create_fighter_id(fighter_name, fighter_url):
    """
    Returns the DB id for a fighter, creating a stub record if they don't exist yet.
    This prevents fights from being silently dropped when a fighter hasn't been
    fully scraped by the fighters scraper.
    """
    fighter_id = get_fighter_by_wiki_url(fighter_url)
    if fighter_id:
        return fighter_id

    fighter_id = get_fighter_by_name(fighter_name)
    if fighter_id:
        return fighter_id

    return insert_fighter_stub(fighter_name, fighter_url)


def categorize_method(method_text):
    lower = method_text.lower()
    if 'tko' in lower or 'technical knockout' in lower:
        return 'TKO'
    elif 'ko' in lower or 'knockout' in lower:
        return 'KO'
    elif 'submission' in lower or 'sub' in lower:
        return 'Submission'
    elif 'unanimous' in lower:
        return 'Unanimous Decision'
    elif 'split' in lower:
        return 'Split Decision'
    elif 'majority' in lower:
        return 'Majority Decision'
    elif 'decision' in lower:
        return 'Decision'
    elif 'dq' in lower or 'disqualification' in lower:
        return 'DQ'
    elif 'nc' in lower or 'no contest' in lower:
        return 'No Contest'
    elif 'draw' in lower:
        return 'Draw'
    return method_text


if __name__ == "__main__":
    scrape_all_ufc_fights()
