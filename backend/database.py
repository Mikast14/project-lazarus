import os
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).parent / "database.db"

# Shared tables only. Each planet keeps its own tables (prefixed with its name) in its own file.
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'crew'
                  CHECK (role IN ('crew', 'officer'))
);

-- One row per solved planet. One progress per VM: every TryHackMe player gets their own VM.
-- Only the backend writes here, after it has verified a flag.
CREATE TABLE IF NOT EXISTS progress (
    planet    TEXT PRIMARY KEY
              CHECK (planet IN ('miller', 'mann', 'edmunds')),
    solved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- The hints TARS has given, by their text. One that is here can be read again at any time; a new
-- one is only given a while after the last (HINT_WAIT_S in app.py). given_at is seconds since 1970.
CREATE TABLE IF NOT EXISTS hints_given (
    hint     TEXT PRIMARY KEY,
    given_at REAL NOT NULL
);
"""

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def planets():
    # Imported here, not at the top: the planet files import get_db from this file.
    import edmunds, mann, miller
    return [miller, mann, edmunds]

def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    for planet in planets():
        conn.executescript(planet.SCHEMA)
    conn.commit()
    conn.close()

def get_flag(planet):
    """The real flag for 'miller', 'mann' or 'edmunds', from FLAG_MILLER etc. Never stored in the repo
    or the database; on the VM they come from an env file only the backend account may read.
    Without it (local development) a placeholder, so the whole mission can be played through."""
    return os.environ.get(f"FLAG_{planet.upper()}") or f"FLAG{{local-placeholder-{planet}}}"
