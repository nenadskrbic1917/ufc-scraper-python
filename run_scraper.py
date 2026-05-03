"""
UFC Scraper - Complete scraping script for events, fighters, and fights.

This script will:
1. Scrape all UFC events from Wikipedia
2. Scrape all fighters from each event
3. Scrape all fights from each event
4. Store everything in the MySQL database

Usage:
    python3 run_scraper.py
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scraper.improved_events_scraper import scrape_all_ufc_events
from scraper.fighters_scraper import scrape_all_fighters
from scraper.improved_fights_scraper import scrape_all_ufc_fights

def main():
    print("="*80)
    print("UFC SCRAPER - COMPLETE DATA COLLECTION")
    print("="*80)
    print("\nThis will scrape all UFC events, fighters, and fights from Wikipedia")
    print("and store them in the MySQL database.")
    print("\nSteps:")
    print("  1. Scrape all events")
    print("  2. Scrape all fighters")
    print("  3. Scrape all fights")
    print("="*80)

    print("\nStarting scraper...")

    # Step 1: Scrape events
    print("\n" + "="*80)
    print("STEP 1: SCRAPING EVENTS")
    print("="*80)
    try:
        scrape_all_ufc_events()
    except Exception as e:
        print(f"\n✗ Events scraping failed: {e}")
        sys.exit(1)

    # Step 2: Scrape fighters
    print("\n" + "="*80)
    print("STEP 2: SCRAPING FIGHTERS")
    print("="*80)
    try:
        scrape_all_fighters()
    except Exception as e:
        print(f"\n✗ Fighters scraping failed: {e}")

    # Step 3: Scrape fights
    print("\n" + "="*80)
    print("STEP 3: SCRAPING FIGHTS")
    print("="*80)
    try:
        scrape_all_ufc_fights()
    except Exception as e:
        print(f"\n✗ Fights scraping failed: {e}")

    print("\n" + "="*80)
    print("SCRAPING COMPLETE!")
    print("="*80)
    print("\nYou can now:")
    print("  - View data: python3 view_data.py")
    print("  - Export to JSON: python3 export_to_json.py")
    print("  - Check for duplicates: python3 cleanup_duplicates.py")
    print("="*80)

if __name__ == "__main__":
    main()
