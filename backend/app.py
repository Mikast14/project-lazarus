import hmac
import math
import os
import secrets
import time

from flask import Flask, jsonify, request

import auth
from database import get_db, get_flag, init_db, planets

app = Flask(__name__)

HINT_WAIT_S = 30 * 60   # a new hint at most this often; hints already given can be read again

# Signs the Flask session cookie used for logging in. On the VM it comes from the env file outside
# the repo. Locally a random key is fine: logins just reset when Flask restarts.
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
if not app.config["SECRET_KEY"]:
    app.config["SECRET_KEY"] = secrets.token_hex(32)
    print("SECRET_KEY not set; using a random key for this run.")

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"   # other sites cannot post with our login cookie

init_db()   # creates any missing tables; run seed.py once to fill them

app.register_blueprint(auth.bp)
for planet in planets():
    app.register_blueprint(planet.bp)

STATIONS = [p.__name__ for p in planets()]   # in mission order


def recovered():
    """The stations whose flag has been verified, in mission order."""
    conn = get_db()
    solved = {row["planet"] for row in conn.execute("SELECT planet FROM progress")}
    conn.close()
    return [name for name in STATIONS if name in solved]


@app.before_request
def station_lock():
    """Stations open in mission order (KAN-49): /api/mann/... answers only once Miller's flag is
    verified, /api/edmunds/... only after Mann's. The /status of a station stays open."""
    parts = request.path.split("/")   # ['', 'api', 'mann', 'reports']
    if len(parts) > 3 and parts[2] in STATIONS and parts[3] != "status":
        solved = recovered()
        for name in STATIONS[:STATIONS.index(parts[2])]:
            if name not in solved:
                return jsonify({"error": f"station locked: recover the {name.capitalize()} transmission first"}), 403


@app.get("/api/progress")
def progress():
    return jsonify({"recovered": recovered()})


@app.post("/api/verify")
@auth.login_required
def verify():
    """Checks a flag (KAN-49). A correct one marks its station as recovered; this is the only
    thing that writes mission progress."""
    data = request.get_json(silent=True)
    flag = data.get("flag") if isinstance(data, dict) else None
    if not isinstance(flag, str):
        return jsonify({"error": "flag is required (text)"}), 400
    for name in STATIONS:
        if hmac.compare_digest(flag.strip().encode(), get_flag(name).encode()):
            conn = get_db()
            conn.execute("INSERT OR IGNORE INTO progress (planet) VALUES (?)", (name,))
            conn.commit()
            conn.close()
            return jsonify({"planet": name, "recovered": recovered()})
    return jsonify({"error": "transmission key not recognised"}), 400


@app.get("/api/status")
def status():
    return jsonify({
        "mission": "Lazarus",
        "status": "online",
        "planets": ["Miller", "Mann", "Edmunds"]
    })

@app.get("/api/users")
@auth.login_required
def users():
    conn = get_db()
    result = conn.execute("SELECT id, username, role FROM users").fetchall()
    conn.close()

    return jsonify([dict(user) for user in result])

@app.get("/api/hints/<int:number>")
@auth.login_required
def hint(number):
    """One hint for where the player is now, counted from 1 (vague) upward (specific). One at a
    time, so the page never holds them all.

    Which station: ?planet= when asked from a station screen, otherwise the first one in mission
    order that is not in the progress table yet. Which step at that station: the planet file decides,
    with a function hints(conn) that returns the hints for the step the player has reached, or one
    text when there is nothing to hint at (a status line, which is free)."""
    stations = {p.__name__: p for p in planets()}   # in mission order
    conn = get_db()
    planet = request.args.get("planet")
    if planet is None:
        solved = {row["planet"] for row in conn.execute("SELECT planet FROM progress")}
        planet = next((name for name in stations if name not in solved), None)
    if planet is None:
        lines = "All three transmissions are recovered. There is nothing left for me to point at."
    else:
        station = stations.get(planet)
        lines = station.hints(conn) if hasattr(station, "hints") else []
    free = isinstance(lines, str)
    if free:
        lines = [lines]
    if not 1 <= number <= len(lines):
        conn.close()
        return jsonify({"error": f"I have no guidance on file for {str(planet).capitalize()}."}), 404
    text = lines[number - 1]
    if not free and not conn.execute("SELECT 1 FROM hints_given WHERE hint = ?", (text,)).fetchone():
        last = conn.execute("SELECT MAX(given_at) FROM hints_given").fetchone()[0]
        wait = HINT_WAIT_S - (time.time() - last) if last else 0
        if wait > 0:
            conn.close()
            minutes = math.ceil(wait / 60)
            return jsonify({"error": f"One new hint every {HINT_WAIT_S // 60} minutes. Ask me again in {minutes} "
                                     f"minute{'' if minutes == 1 else 's'}."}), 429
        conn.execute("INSERT INTO hints_given (hint, given_at) VALUES (?, ?)", (text, time.time()))
        conn.commit()
    conn.close()
    return jsonify({"planet": planet, "hint": text, "number": number, "total": len(lines)})

if __name__ == "__main__":
    # Debug mode (auto-reload and the in-browser debugger) only when asked for with FLASK_DEBUG=1.
    # It must stay off on the VM: the debugger lets a visitor run code on the server.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", host="127.0.0.1", port=5001)
