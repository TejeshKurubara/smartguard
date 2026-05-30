import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'incidents.db')

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''
        CREATE TABLE IF NOT EXISTS incidents (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            time      TEXT    NOT NULL,
            type      TEXT    NOT NULL,
            severity  TEXT    NOT NULL,
            zone      TEXT    DEFAULT 'Zone A',
            screenshot TEXT
        )
    ''')
    conn.commit()
    conn.close()

def log_incident(incident_type, severity="High", zone="Zone A", screenshot=None):
    import time
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT INTO incidents (time, type, severity, zone, screenshot) VALUES (?,?,?,?,?)",
        (time.strftime("%Y-%m-%d %H:%M:%S"), incident_type, severity, zone, screenshot)
    )
    conn.commit()
    conn.close()

def get_incidents(limit=50):
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, time, type, severity, zone FROM incidents ORDER BY time DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [{"id": r[0], "time": r[1], "type": r[2], "severity": r[3], "zone": r[4]} for r in rows]

def get_stats():
    conn = sqlite3.connect(DB_PATH)
    total   = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    high    = conn.execute("SELECT COUNT(*) FROM incidents WHERE severity='High'").fetchone()[0]
    today   = conn.execute(
        "SELECT COUNT(*) FROM incidents WHERE date(time) = date('now')"
    ).fetchone()[0]
    conn.close()
    return {"total": total, "high": high, "today": today}