"""Rebuild the test database from scratch: python seed.py

Everyone gets the same schema, users and station data. Secrets (the three real flags and the
admin password) never live in this public repo. They are read, in this order, from:
  1. environment variables LAZARUS_FLAG_MILLER, LAZARUS_FLAG_MANN, LAZARUS_FLAG_EDMUNDS,
     LAZARUS_ADMIN_PASSWORD
  2. secrets.local.json next to this file (git-ignored; copy secrets.example.json)
Missing flags fall back to obvious placeholders; a missing admin password is generated and printed.
"""
import json
import os
import secrets
from pathlib import Path

from werkzeug.security import generate_password_hash

from database import DATABASE, get_db, init_db
from planets import PLANETS

SECRETS_FILE = Path(__file__).parent / "secrets.local.json"

# The crew passwords are part of the challenge (the player logs in as cooper), so they may be public.
USERS = [
    # (username, password or None for the secret admin password, role)
    ("cooper", "endurance", "crew"),
    ("romilly", "wormhole", "crew"),
    ("mann", "lazarus", "crew"),
    ("tars", None, "admin"),
]


def load_secrets():
    found = json.loads(SECRETS_FILE.read_text(encoding="utf-8")) if SECRETS_FILE.exists() else {}
    for planet in ("miller", "mann", "edmunds"):
        env = os.environ.get(f"LAZARUS_FLAG_{planet.upper()}")
        if env:
            found.setdefault("flags", {})[planet] = env
    if os.environ.get("LAZARUS_ADMIN_PASSWORD"):
        found["admin_password"] = os.environ["LAZARUS_ADMIN_PASSWORD"]
    return found


def main():
    if DATABASE.exists():
        DATABASE.unlink()
    init_db()

    found = load_secrets()
    flags = found.get("flags", {})
    admin_password = found.get("admin_password")
    if not admin_password:
        admin_password = secrets.token_urlsafe(12)
        print(f"No admin password set; generated one for 'tars': {admin_password}")

    conn = get_db()
    users = {}
    for username, password, role in USERS:
        users[username] = conn.execute(
            "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
            (username, generate_password_hash(password or admin_password), role)).lastrowid

    for planet in PLANETS:
        planet.seed(conn, users)

    for name in ("miller", "mann", "edmunds"):
        value = flags.get(name)
        if not value:
            value = f"FLAG{{placeholder-{name}}}"
            print(f"No real flag for {name}; using placeholder {value}")
        conn.execute("INSERT INTO flags (planet, value) VALUES (?, ?)", (name, value))

    conn.commit()
    conn.close()
    print(f"Database rebuilt at {DATABASE}")


if __name__ == "__main__":
    main()
