"""Rebuild the test database from scratch: python seed.py

Deletes database.db, creates every table, adds the two test users and calls seed(conn) of each
planet. Running it again resets everything, mission progress included. All data is fictional.
Flags are not seeded: the backend reads them from FLAG_MILLER, FLAG_MANN and FLAG_EDMUNDS.
"""
import secrets

from werkzeug.security import generate_password_hash

from database import DATABASE, get_db, init_db, planets

# rookie is the player's account; its password is public and goes in the TryHackMe room.
# commander may change things; its password is random on every seed and shown once.
PLAYER_PASSWORD = "rookie"


def main():
    if DATABASE.exists():
        DATABASE.unlink()
    init_db()

    commander_password = secrets.token_urlsafe(12)
    conn = get_db()
    conn.executemany(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        # pbkdf2, not werkzeug's default scrypt: macOS system Python has no hashlib.scrypt
        [("rookie", generate_password_hash(PLAYER_PASSWORD, method="pbkdf2:sha256"), "crew"),
         ("commander", generate_password_hash(commander_password, method="pbkdf2:sha256"), "officer")])
    for planet in planets():
        planet.seed(conn)
    conn.commit()
    conn.close()

    print(f"Database rebuilt at {DATABASE}")
    print(f"  rookie    / {PLAYER_PASSWORD}  (crew)")
    print(f"  commander / {commander_password}  (officer, shown only now)")


if __name__ == "__main__":
    main()
