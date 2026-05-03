"""
Check and remove duplicates from the database.
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from db.database import get_connection

def check_duplicates():
    """Check for duplicates in all tables."""
    print("="*60)
    print("CHECKING FOR DUPLICATES")
    print("="*60)

    conn = get_connection()
    cursor = conn.cursor()

    # Check events
    cursor.execute("""
        SELECT name, COUNT(*) as count
        FROM events
        GROUP BY name
        HAVING count > 1
    """)
    dup_events = cursor.fetchall()
    print(f"\nDuplicate events: {len(dup_events)}")

    # Check fighters
    cursor.execute("""
        SELECT full_name, COUNT(*) as count
        FROM fighters
        GROUP BY full_name
        HAVING count > 1
    """)
    dup_fighters = cursor.fetchall()
    print(f"Duplicate fighters: {len(dup_fighters)}")

    # Check fights
    cursor.execute("""
        SELECT event_id, fighter1_id, fighter2_id, COUNT(*) as count
        FROM fights
        GROUP BY event_id, fighter1_id, fighter2_id
        HAVING count > 1
    """)
    dup_fights = cursor.fetchall()
    print(f"Duplicate fights: {len(dup_fights)}")

    cursor.close()
    conn.close()

    return len(dup_events) + len(dup_fighters) + len(dup_fights)

def remove_duplicates():
    """Remove duplicates from all tables."""
    print("\n" + "="*60)
    print("REMOVING DUPLICATES")
    print("="*60)

    conn = get_connection()
    cursor = conn.cursor()

    # Remove duplicate events
    cursor.execute("""
        SELECT name, COUNT(*) as count
        FROM events
        GROUP BY name
        HAVING count > 1
    """)
    for name, _ in cursor.fetchall():
        cursor.execute("SELECT id FROM events WHERE name = %s ORDER BY id", (name,))
        ids = [row[0] for row in cursor.fetchall()]
        keep_id = ids[0]
        delete_ids = ids[1:]

        for delete_id in delete_ids:
            cursor.execute("UPDATE fights SET event_id = %s WHERE event_id = %s", (keep_id, delete_id))
        # Build placeholder list dynamically — only the count varies, not user data
        cursor.execute("DELETE FROM events WHERE id IN (%s)" % ','.join(['%s'] * len(delete_ids)), delete_ids)

    # Remove duplicate fighters
    cursor.execute("""
        SELECT full_name, COUNT(*) as count
        FROM fighters
        GROUP BY full_name
        HAVING count > 1
    """)
    for name, _ in cursor.fetchall():
        cursor.execute("SELECT id FROM fighters WHERE full_name = %s ORDER BY id", (name,))
        ids = [row[0] for row in cursor.fetchall()]
        keep_id = ids[0]
        delete_ids = ids[1:]

        for delete_id in delete_ids:
            cursor.execute("UPDATE fights SET fighter1_id = %s WHERE fighter1_id = %s", (keep_id, delete_id))
            cursor.execute("UPDATE fights SET fighter2_id = %s WHERE fighter2_id = %s", (keep_id, delete_id))
            cursor.execute("UPDATE fights SET winner_id = %s WHERE winner_id = %s", (keep_id, delete_id))
        cursor.execute("DELETE FROM fighters WHERE id IN (%s)" % ','.join(['%s'] * len(delete_ids)), delete_ids)

    # Remove duplicate fights
    cursor.execute("""
        SELECT event_id, fighter1_id, fighter2_id
        FROM fights
        GROUP BY event_id, fighter1_id, fighter2_id
        HAVING COUNT(*) > 1
    """)
    for event_id, f1_id, f2_id in cursor.fetchall():
        cursor.execute("""
            SELECT id FROM fights
            WHERE event_id = %s AND fighter1_id = %s AND fighter2_id = %s
            ORDER BY id
        """, (event_id, f1_id, f2_id))
        ids = [row[0] for row in cursor.fetchall()]
        keep_id = ids[0]
        delete_ids = ids[1:]
        cursor.execute("DELETE FROM fights WHERE id IN (%s)" % ','.join(['%s'] * len(delete_ids)), delete_ids)

    conn.commit()

    # Show final counts
    cursor.execute("SELECT COUNT(*) FROM events")
    print(f"\nFinal counts:")
    print(f"  Events: {cursor.fetchone()[0]}")

    cursor.execute("SELECT COUNT(*) FROM fighters")
    print(f"  Fighters: {cursor.fetchone()[0]}")

    cursor.execute("SELECT COUNT(*) FROM fights")
    print(f"  Fights: {cursor.fetchone()[0]}")

    cursor.close()
    conn.close()

if __name__ == "__main__":
    duplicates = check_duplicates()

    if duplicates > 0:
        print(f"\n⚠ Found {duplicates} groups of duplicates")
        response = input("\nDo you want to remove them? (y/n): ")
        if response.lower() == 'y':
            remove_duplicates()
            print("\n✓ Duplicates removed!")
    else:
        print("\n✓ No duplicates found!")

    print("="*60)
