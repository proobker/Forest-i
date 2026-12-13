"""SQLite storage for readings, alerts and events. stdlib only so it runs on a Pi 3."""
import json
import sqlite3
import threading
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "forest_i.db"
_lock = threading.Lock()
_conn = None


def conn():
    global _conn
    if _conn is None:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.executescript("""
        CREATE TABLE IF NOT EXISTS readings(
            id INTEGER PRIMARY KEY, ts REAL, device_id TEXT, source TEXT, data TEXT);
        CREATE INDEX IF NOT EXISTS ix_readings_dev_ts ON readings(device_id, ts);
        CREATE TABLE IF NOT EXISTS alerts(
            id INTEGER PRIMARY KEY, ts REAL, source TEXT, kind TEXT, severity TEXT,
            message TEXT, acked_ts REAL);
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY, ts REAL, kind TEXT, message TEXT);
        """)
    return _conn


def add_reading(device_id, source, data, ts=None):
    ts = ts or time.time()
    with _lock:
        conn().execute("INSERT INTO readings(ts,device_id,source,data) VALUES(?,?,?,?)",
                       (ts, device_id, source, json.dumps(data)))
        conn().commit()
    return ts


def _reading(r):
    return {"ts": r["ts"], "device_id": r["device_id"], "source": r["source"], **json.loads(r["data"])}


def latest_readings():
    rows = conn().execute("""SELECT r.* FROM readings r JOIN
        (SELECT device_id, MAX(ts) m FROM readings GROUP BY device_id) x
        ON r.device_id=x.device_id AND r.ts=x.m""").fetchall()
    return [_reading(r) for r in rows]


def history(device_id, since):
    rows = conn().execute("SELECT * FROM readings WHERE device_id=? AND ts>=? ORDER BY ts",
                          (device_id, since)).fetchall()
    return [_reading(r) for r in rows]


def add_alert(source, kind, severity, message, dedupe_s=60):
    """Insert unless an unacknowledged alert of the same source/kind is newer than dedupe_s."""
    with _lock:
        c = conn()
        dup = c.execute("SELECT id FROM alerts WHERE source=? AND kind=? AND acked_ts IS NULL AND ts>?",
                        (source, kind, time.time() - dedupe_s)).fetchone()
        if dup:
            return None
        cur = c.execute("INSERT INTO alerts(ts,source,kind,severity,message) VALUES(?,?,?,?,?)",
                        (time.time(), source, kind, severity, message))
        c.commit()
        return cur.lastrowid


def alerts(limit=50):
    return [dict(r) for r in conn().execute("SELECT * FROM alerts ORDER BY ts DESC LIMIT ?", (limit,))]


def open_alert_count():
    return conn().execute("SELECT COUNT(*) FROM alerts WHERE acked_ts IS NULL").fetchone()[0]


def ack_alert(alert_id=None):
    """Ack one alert, or all open ones when alert_id is None. Returns rows changed."""
    with _lock:
        if alert_id is None:
            cur = conn().execute("UPDATE alerts SET acked_ts=? WHERE acked_ts IS NULL", (time.time(),))
        else:
            cur = conn().execute("UPDATE alerts SET acked_ts=? WHERE id=? AND acked_ts IS NULL",
                                 (time.time(), alert_id))
        conn().commit()
        return cur.rowcount


def log(kind, message):
    with _lock:
        conn().execute("INSERT INTO events(ts,kind,message) VALUES(?,?,?)", (time.time(), kind, message))
        conn().commit()


def events(limit=40):
    return [dict(r) for r in conn().execute("SELECT * FROM events ORDER BY ts DESC LIMIT ?", (limit,))]


def stats(since):
    """Message counts per device since a time — used for delivery/uptime metrics."""
    rows = conn().execute("""SELECT device_id, source, COUNT(*) n, MIN(ts) first, MAX(ts) last
        FROM readings WHERE ts>=? GROUP BY device_id, source""", (since,)).fetchall()
    return [dict(r) for r in rows]
