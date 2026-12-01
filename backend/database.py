import sqlite3
from pathlib import Path

DATABASE = Path(__file__).parent / "database.db"

# One schema for all three stations. Each planet fills its own rows from planets/<name>.py;
# seed.py rebuilds the whole database from scratch.
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('crew', 'admin'))
);

-- Miller: internal emergency messages. 'internal' ones are meant for admins only.
CREATE TABLE IF NOT EXISTS emergency_messages (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    station        TEXT NOT NULL,
    sender         TEXT NOT NULL,
    recipient      TEXT NOT NULL,
    subject        TEXT NOT NULL,
    body           TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (classification IN ('public', 'internal')),
    sent_at        TEXT NOT NULL
);

-- Sensor data for every station. 'source' separates real measurements from simulation runs.
CREATE TABLE IF NOT EXISTS sensor_readings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    station     TEXT NOT NULL,
    sensor      TEXT NOT NULL,
    value       REAL NOT NULL,
    unit        TEXT NOT NULL,
    source      TEXT NOT NULL CHECK (source IN ('measured', 'simulation')),
    recorded_at TEXT NOT NULL
);

-- Reports keep every version, so changes can (or, on Mann, cannot) be traced.
CREATE TABLE IF NOT EXISTS reports (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    station    TEXT NOT NULL,
    title      TEXT NOT NULL,
    author_id  INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_versions (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER NOT NULL REFERENCES reports(id),
    version   INTEGER NOT NULL,
    body      TEXT NOT NULL,
    edited_by INTEGER NOT NULL REFERENCES users(id),
    edited_at TEXT NOT NULL,
    UNIQUE (report_id, version)
);

-- Landing advice per station. 'signature' and 'source' are what Edmunds should verify.
CREATE TABLE IF NOT EXISTS landing_advisories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    station    TEXT NOT NULL,
    verdict    TEXT NOT NULL CHECK (verdict IN ('go', 'no-go')),
    body       TEXT NOT NULL,
    source     TEXT NOT NULL,
    signature  TEXT,
    issued_by  INTEGER REFERENCES users(id),
    issued_at  TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- The real flags. Filled by seed.py from a local file or environment variables, never from the repo.
CREATE TABLE IF NOT EXISTS flags (
    planet TEXT PRIMARY KEY CHECK (planet IN ('miller', 'mann', 'edmunds')),
    value  TEXT NOT NULL
);
"""

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
