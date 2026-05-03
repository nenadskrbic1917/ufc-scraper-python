import requests
from bs4 import BeautifulSoup
import sys
import os
import re
import time
from datetime import datetime
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from db.database import insert_fighter, get_connection

def scrape_all_fighters():
    """
    Scrapes all UFC fighters from Wikipedia by:
    1. Getting current fighters from the roster page
    2. Getting historical fighters from all UFC event pages
    Returns the number of fighters scraped.
    """
    fighters_count = 0
    all_fighter_links = set() 

    print(f"{'='*60}")
    print("Step 1: Collecting current UFC fighters...")
    print(f"{'='*60}\n")

    current_fighters = scrape_current_fighters_list()
    all_fighter_links.update(current_fighters)
    print(f"✓ Collected {len(current_fighters)} current fighters\n")

    print(f"{'='*60}")
    print("Step 2: Collecting fighters from all UFC events...")
    print(f"{'='*60}\n")

    event_fighters = scrape_fighters_from_events()
    all_fighter_links.update(event_fighters)
    print(f"✓ Collected {len(event_fighters)} fighters from events")
    print(f"✓ Total unique fighters: {len(all_fighter_links)}\n")

    print(f"{'='*60}")
    print("Step 3: Scraping detailed fighter information...")
    print(f"{'='*60}\n")

    for idx, (fighter_url, fighter_name) in enumerate(sorted(all_fighter_links), 1):
        try:
            if idx % 50 == 0:
                print(f"[{idx}/{len(all_fighter_links)}] Progress update...")

            fighter_data = scrape_fighter_page(fighter_url)

            if fighter_data:
                fighter_id = insert_fighter(fighter_data)
                if fighter_id:
                    fighters_count += 1
                    if fighters_count % 10 == 0:
                        print(f"  ✓ Inserted {fighters_count} fighters so far...")

            if idx % 10 == 0:
                time.sleep(0.5)

        except Exception as e:
            print(f"  ✗ Error with {fighter_name}: {e}")
            continue

    print(f"\n{'='*60}")
    print(f"Total fighters inserted: {fighters_count}")
    print(f"{'='*60}")

    return fighters_count

def scrape_current_fighters_list():
    """
    Scrapes the current UFC fighters roster page.
    Returns a set of (url, name) tuples.
    """
    url = "https://en.wikipedia.org/wiki/List_of_current_UFC_fighters"
    fighter_links = set()

    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'lxml')

        tables = soup.find_all('table', class_='wikitable')

        for table in tables:
            rows = table.find_all('tr')[1:] 

            for row in rows:
                cells = row.find_all(['td', 'th'])
                if len(cells) < 3:
                    continue

                name_cell = cells[2]
                fighter_link = name_cell.find('a')

                if fighter_link and fighter_link.get('href'):
                    href = fighter_link.get('href')
                    if '/wiki/' in href and not any(skip in href for skip in ['File:', 'Category:', 'Portal:', 'Help:']):
                        fighter_url = "https://en.wikipedia.org" + href
                        fighter_name = fighter_link.get_text(strip=True)
                        fighter_links.add((fighter_url, fighter_name))

    except Exception as e:
        print(f"✗ Error scraping current fighters: {e}")

    return fighter_links

def scrape_fighters_from_events():
    """
    Scrapes fighter links from all UFC event pages stored in the database.
    Returns a set of (url, name) tuples.
    """
    fighter_links = set()

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT wiki_url FROM events WHERE wiki_url IS NOT NULL")
    event_urls = [row[0] for row in cursor.fetchall()]
    cursor.close()
    conn.close()

    print(f"Processing {len(event_urls)} events...")

    for idx, event_url in enumerate(event_urls, 1):
        try:
            if idx % 20 == 0:
                print(f"  Progress: {idx}/{len(event_urls)} events processed, {len(fighter_links)} fighters found")

            response = requests.get(event_url, headers={'User-Agent': 'Mozilla/5.0'})
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'lxml')

            tables = soup.find_all('table', class_=['wikitable', 'toccolours'])

            for table in tables:
                rows = table.find_all('tr')
                for row in rows:
                    cells = row.find_all(['td', 'th'])
                    for cell in cells:
                        links = cell.find_all('a')
                        for link in links:
                            href = link.get('href', '')
                            if '/wiki/' in href and not any(skip in href for skip in ['File:', 'Category:', 'Portal:', 'Help:', '#', 'Template:', 'Talk:']):
                                fighter_url = "https://en.wikipedia.org" + href
                                fighter_name = link.get_text(strip=True)
                                if fighter_name and (len(fighter_name) >= 3 or ' ' in fighter_name):
                                    fighter_links.add((fighter_url, fighter_name))

            if idx % 10 == 0:
                time.sleep(0.5)

        except Exception as e:
            print(f"  ✗ Error scraping {event_url}: {e}")
            continue

    return fighter_links

def scrape_fighter_page(url):
    """
    Scrapes a single fighter's Wikipedia page and extracts their information.
    """
    try:
        response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'lxml')

        infobox = soup.find('table', class_='infobox')
        if not infobox:
            return None

        fighter_data = {
            "wiki_url": url,
            "full_name": extract_full_name(soup),
            "first_name": None,
            "last_name": None,
            "nickname": extract_nickname(infobox),
            "nationality": extract_nationality(infobox),
            "height_cm": extract_height(infobox),
            "weight_kg": extract_weight(infobox),
            "reach_cm": extract_reach(infobox),
            "weight_class": extract_weight_class(infobox),
            "stance": extract_stance(infobox),
            "date_of_birth": extract_date_of_birth(infobox),
            "place_of_birth": extract_place_of_birth(infobox),
            "team": extract_team(infobox),
            "trainer": None,
            "wins": extract_record_stat(infobox, "wins"),
            "losses": extract_record_stat(infobox, "losses"),
            "draws": extract_record_stat(infobox, "draws"),
            "no_contest": extract_record_stat(infobox, "no_contest"),
            "status": determine_fighter_status(infobox),
            "sherdog_url": None
        }

        full_name = fighter_data["full_name"]
        if full_name:
            name_parts = full_name.split()
            if len(name_parts) >= 2:
                fighter_data["first_name"] = name_parts[0]
                fighter_data["last_name"] = " ".join(name_parts[1:])
            elif len(name_parts) == 1:
                fighter_data["first_name"] = name_parts[0]
                fighter_data["last_name"] = ""

        return fighter_data

    except Exception as e:
        return None

def extract_full_name(soup):
    """Extract fighter's full name from the page title or infobox."""
    title = soup.find('h1', class_='firstHeading')
    if title:
        name = title.get_text(strip=True)
        name = re.sub(r'\s*\([^)]*\)', '', name)
        return name
    return None

def extract_nickname(infobox):
    """Extract fighter's nickname from infobox."""
    return extract_infobox_field(infobox, ['Nickname', 'Other names'])

def extract_nationality(infobox):
    """Extract fighter's nationality from infobox."""
    return extract_infobox_field(infobox, ['Nationality', 'Born'])

def extract_height(infobox):
    """Extract fighter's height in cm from infobox."""
    height_str = extract_infobox_field(infobox, ['Height'])
    if height_str:
        cm_match = re.search(r'(\d+)\s*cm', height_str)
        if cm_match:
            return int(cm_match.group(1))
    return None

def extract_weight(infobox):
    """Extract fighter's weight in kg from infobox."""
    weight_str = extract_infobox_field(infobox, ['Weight'])
    if weight_str:
        kg_match = re.search(r'(\d+(?:\.\d+)?)\s*kg', weight_str)
        if kg_match:
            return int(float(kg_match.group(1)))
    return None

def extract_reach(infobox):
    """Extract fighter's reach in cm from infobox."""
    reach_str = extract_infobox_field(infobox, ['Reach'])
    if reach_str:
        cm_match = re.search(r'(\d+)\s*cm', reach_str)
        if cm_match:
            return int(cm_match.group(1))
    return None

def extract_weight_class(infobox):
    """Extract fighter's weight class from infobox."""
    division = extract_infobox_field(infobox, ['Division', 'Weight class'])
    if division:
        division = re.sub(r'\[\d+\]', '', division).strip()
        return division
    return None

def extract_stance(infobox):
    """Extract fighter's stance from infobox."""
    return extract_infobox_field(infobox, ['Fighting out of', 'Stance'])

def extract_date_of_birth(infobox):
    """Extract fighter's date of birth from infobox."""
    dob_str = extract_infobox_field(infobox, ['Born'])
    if dob_str:
        date_patterns = [
            r'(\d{4})-(\d{2})-(\d{2})',
            r'(\w+)\s+(\d{1,2}),\s+(\d{4})',
        ]
        for pattern in date_patterns:
            match = re.search(pattern, dob_str)
            if match:
                try:
                    if '-' in pattern:
                        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
                    else:
                        date_obj = datetime.strptime(f"{match.group(1)} {match.group(2)}, {match.group(3)}", "%B %d, %Y")
                        return date_obj.strftime("%Y-%m-%d")
                except (ValueError, AttributeError):
                    pass
    return None

def extract_place_of_birth(infobox):
    """Extract fighter's place of birth from infobox."""
    return extract_infobox_field(infobox, ['Born'])

def extract_team(infobox):
    """Extract fighter's team from infobox."""
    return extract_infobox_field(infobox, ['Team', 'Fighting out of'])

def extract_record_stat(infobox, stat):
    """Extract win/loss/draw/no contest stats from infobox."""
    record_str = extract_infobox_field(infobox, ['MMA record'])
    if record_str:
        parts = re.findall(r'\d+', record_str)
        if len(parts) >= 3:
            if stat == "wins":
                return int(parts[0])
            elif stat == "losses":
                return int(parts[1])
            elif stat == "draws":
                return int(parts[2])
            elif stat == "no_contest" and len(parts) >= 4:
                return int(parts[3])
    return 0

def determine_fighter_status(infobox):
    """Determine if fighter is active, retired, etc."""
    years_active = extract_infobox_field(infobox, ['Years active'])
    if years_active:
        if 'present' in years_active.lower() or 'active' in years_active.lower():
            return 'Active'
        else:
            return 'Retired'
    return 'Unknown'

def extract_infobox_field(infobox, field_names):
    """Helper function to extract a field from the infobox."""
    if not infobox:
        return None

    for row in infobox.find_all('tr'):
        header = row.find('th')
        if header:
            header_text = header.get_text(strip=True)
            for field_name in field_names:
                if field_name.lower() in header_text.lower():
                    data = row.find('td')
                    if data:
                        text = data.get_text(strip=True)
                        text = re.sub(r'\[\d+\]', '', text)
                        text = re.sub(r'\s+', ' ', text)
                        return text if text else None
    return None

if __name__ == "__main__":
    scrape_all_fighters()
