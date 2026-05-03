#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export UFC data from MySQL database to JSON files.

This script exports:
1. Events to exported_json_data/events/
2. Fighters to exported_json_data/fighters/
3. Fights to exported_json_data/fights/

Each record is saved as a separate JSON file.
"""
import json
import os
import sys
import traceback
from datetime import date, datetime
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from db.database import get_connection


def json_serializer(obj):
    """JSON serializer for objects not serializable by default json code"""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj)} not serializable")


def export_events():
    """Export all events to JSON files."""
    print("\n" + "="*60)
    print("EXPORTING EVENTS")
    print("="*60)

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM events ORDER BY event_date")
    events = cursor.fetchall()
    cursor.close()
    conn.close()

    output_dir = "exported_json_data/events"
    os.makedirs(output_dir, exist_ok=True)

    for event in events:
        event_id = event['id']
        event_name = event['name'].replace('/', '-').replace(' ', '_')
        filename = f"{output_dir}/event_{event_id}_{event_name}.json"

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(event, f, indent=2, ensure_ascii=False, default=json_serializer)

    print(f"✓ Exported {len(events)} events to {output_dir}/")
    return len(events)


def export_fighters():
    """Export all fighters to JSON files."""
    print("\n" + "="*60)
    print("EXPORTING FIGHTERS")
    print("="*60)

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM fighters ORDER BY last_name, first_name")
    fighters = cursor.fetchall()
    cursor.close()
    conn.close()

    output_dir = "exported_json_data/fighters"
    os.makedirs(output_dir, exist_ok=True)

    for fighter in fighters:
        fighter_id = fighter['id']
        full_name = fighter.get('full_name', 'Unknown').replace('/', '-').replace(' ', '_')
        filename = f"{output_dir}/fighter_{fighter_id}_{full_name}.json"

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(fighter, f, indent=2, ensure_ascii=False, default=json_serializer)

    print(f"✓ Exported {len(fighters)} fighters to {output_dir}/")
    return len(fighters)


def export_fights():
    """Export all fights to JSON files with fighter and event details."""
    print("\n" + "="*60)
    print("EXPORTING FIGHTS")
    print("="*60)

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    query = """
    SELECT
        f.*,
        e.name as event_name,
        e.event_date,
        e.location as event_location,
        f1.full_name as fighter1_name,
        f2.full_name as fighter2_name,
        w.full_name as winner_name
    FROM fights f
    LEFT JOIN events e ON f.event_id = e.id
    LEFT JOIN fighters f1 ON f.fighter1_id = f1.id
    LEFT JOIN fighters f2 ON f.fighter2_id = f2.id
    LEFT JOIN fighters w ON f.winner_id = w.id
    ORDER BY e.event_date, f.fight_order
    """

    cursor.execute(query)
    fights = cursor.fetchall()
    cursor.close()
    conn.close()

    output_dir = "exported_json_data/fights"
    os.makedirs(output_dir, exist_ok=True)

    for fight in fights:
        fight_id = fight['id']
        event_name = fight.get('event_name', 'Unknown').replace('/', '-').replace(' ', '_')
        fighter1 = fight.get('fighter1_name', 'Unknown').replace('/', '-').replace(' ', '_')
        fighter2 = fight.get('fighter2_name', 'Unknown').replace('/', '-').replace(' ', '_')
        filename = f"{output_dir}/fight_{fight_id}_{event_name}_{fighter1}_vs_{fighter2}.json"

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(fight, f, indent=2, ensure_ascii=False, default=json_serializer)

    print(f"✓ Exported {len(fights)} fights to {output_dir}/")
    return len(fights)


def main():
    """Main export function."""
    print("\n" + "#"*60)
    print("UFC DATA EXPORT TO JSON")
    print("#"*60)
    print("\nThis will export all data from the MySQL database to JSON files.")
    print("\nOutput structure:")
    print("  - exported_json_data/events/")
    print("  - exported_json_data/fighters/")
    print("  - exported_json_data/fights/")
    print("#"*60)

    try:
        events_count = export_events()
        fighters_count = export_fighters()
        fights_count = export_fights()

        print("\n" + "#"*60)
        print("EXPORT COMPLETE!")
        print("#"*60)
        print(f"Total exported:")
        print(f"  - Events: {events_count}")
        print(f"  - Fighters: {fighters_count}")
        print(f"  - Fights: {fights_count}")
        print("#"*60 + "\n")

    except Exception as e:
        print(f"\n✗ Error during export: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    main()
