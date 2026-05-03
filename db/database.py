import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv()


def get_connection():
    return mysql.connector.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''),
        database=os.getenv('DB_NAME', 'cagerank')
    )


def insert_fighter(fighter):
    conn = get_connection()
    cursor = conn.cursor()
    sql = """
    INSERT IGNORE INTO fighters
    (first_name, last_name, full_name, nickname, nationality, height_cm, weight_kg,
     reach_cm, weight_class, stance, date_of_birth, place_of_birth, team, trainer,
     wins, losses, draws, no_contest, status, wiki_url, sherdog_url)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    try:
        cursor.execute(sql, (
            fighter.get("first_name"),
            fighter.get("last_name"),
            fighter.get("full_name"),
            fighter.get("nickname"),
            fighter.get("nationality"),
            fighter.get("height_cm"),
            fighter.get("weight_kg"),
            fighter.get("reach_cm"),
            fighter.get("weight_class"),
            fighter.get("stance"),
            fighter.get("date_of_birth"),
            fighter.get("place_of_birth"),
            fighter.get("team"),
            fighter.get("trainer"),
            fighter.get("wins", 0),
            fighter.get("losses", 0),
            fighter.get("draws", 0),
            fighter.get("no_contest", 0),
            fighter.get("status", "Unknown"),
            fighter.get("wiki_url"),
            fighter.get("sherdog_url")
        ))
        conn.commit()
        last_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()
    # INSERT IGNORE returns lastrowid=0 when a duplicate is skipped; fetch the real ID
    if not last_id:
        return get_fighter_by_wiki_url(fighter.get("wiki_url")) or get_fighter_by_name(fighter.get("full_name"))
    return last_id


# Insert a minimal fighter stub (used when a fight references an unscraped fighter)
def insert_fighter_stub(fighter_name, fighter_url):
    parts = fighter_name.split(None, 1)
    first = parts[0] if parts else fighter_name
    last = parts[1] if len(parts) > 1 else ''

    conn = get_connection()
    cursor = conn.cursor()
    sql = """
    INSERT IGNORE INTO fighters (first_name, last_name, full_name, wiki_url, status)
    VALUES (%s, %s, %s, %s, 'Unknown')
    """
    try:
        cursor.execute(sql, (first, last, fighter_name, fighter_url))
        conn.commit()
        last_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()

    if not last_id:
        return get_fighter_by_wiki_url(fighter_url) or get_fighter_by_name(fighter_name)
    return last_id


def insert_event(event):
    conn = get_connection()
    cursor = conn.cursor()
    sql = """
    INSERT IGNORE INTO events (name, location, event_date, status, wiki_url, event_number)
    VALUES (%s, %s, %s, %s, %s, %s)
    """
    try:
        cursor.execute(sql, (
            event.get("name"),
            event.get("location"),
            event.get("event_date"),
            event.get("status"),
            event.get("wiki_url"),
            event.get("event_number")
        ))
        conn.commit()
        last_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()
    return last_id


def insert_fight(fight):
    conn = get_connection()
    cursor = conn.cursor()
    sql = """
    INSERT IGNORE INTO fights
    (event_id, fighter1_id, fighter2_id, winner_id, method, method_details, round, time,
     weight_class, fight_order, is_title_fight, is_main_event, referee, bonus_award)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    try:
        cursor.execute(sql, (
            fight.get("event_id"),
            fight.get("fighter1_id"),
            fight.get("fighter2_id"),
            fight.get("winner_id"),
            fight.get("method"),
            fight.get("method_details"),
            fight.get("round"),
            fight.get("time"),
            fight.get("weight_class"),
            fight.get("fight_order"),
            fight.get("is_title_fight", False),
            fight.get("is_main_event", False),
            fight.get("referee"),
            fight.get("bonus_award")
        ))
        conn.commit()
        last_id = cursor.lastrowid
    finally:
        cursor.close()
        conn.close()
    return last_id


def get_fighter_by_wiki_url(wiki_url):
    if not wiki_url:
        return None
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM fighters WHERE wiki_url = %s", (wiki_url,))
        result = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()
    return result[0] if result else None


def get_fighter_by_name(full_name):
    if not full_name:
        return None
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT id FROM fighters WHERE full_name = %s", (full_name,))
        result = cursor.fetchone()
    finally:
        cursor.close()
        conn.close()
    return result[0] if result else None
