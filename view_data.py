"""
View sample data from the database.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from db.database import get_connection


def main():
    conn = get_connection()
    cursor = conn.cursor()

    print("="*80)
    print("UFC DATABASE - SUMMARY")
    print("="*80)

    cursor.execute("SELECT COUNT(*) FROM events")
    events_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM fighters")
    fighters_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM fights")
    fights_count = cursor.fetchone()[0]

    print(f"\nTotal Events: {events_count}")
    print(f"Total Fighters: {fighters_count}")
    print(f"Total Fights: {fights_count}")

    print(f"\n{'='*80}")
    print("RECENT EVENTS (last 10):")
    print(f"{'='*80}")
    cursor.execute("""
        SELECT name, event_date, (SELECT COUNT(*) FROM fights WHERE event_id = e.id) as fight_count
        FROM events e
        ORDER BY event_date DESC
        LIMIT 10
    """)
    for name, date, count in cursor.fetchall():
        print(f"{date} - {name:<50} ({count} fights)")

    print(f"\n{'='*80}")
    print("SAMPLE FIGHTS (random 10):")
    print(f"{'='*80}")
    cursor.execute("""
        SELECT
            e.name as event,
            f1.full_name as fighter1,
            f2.full_name as fighter2,
            fw.full_name as winner,
            f.method
        FROM fights f
        JOIN events e ON f.event_id = e.id
        LEFT JOIN fighters f1 ON f.fighter1_id = f1.id
        LEFT JOIN fighters f2 ON f.fighter2_id = f2.id
        LEFT JOIN fighters fw ON f.winner_id = fw.id
        ORDER BY RAND()
        LIMIT 10
    """)
    for event, f1, f2, winner, method in cursor.fetchall():
        print(f"{event[:39]:<40} {f1[:24]:<25} vs {f2[:24]:<25}")

    cursor.close()
    conn.close()

    print(f"\n{'='*80}")


if __name__ == "__main__":
    main()
