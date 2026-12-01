import os
import secrets

from flask import Flask, jsonify

import auth
from database import get_db, init_db, planets

app = Flask(__name__)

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

if __name__ == "__main__":
    # Debug mode (auto-reload and the in-browser debugger) only when asked for with FLASK_DEBUG=1.
    # It must stay off on the VM: the debugger lets a visitor run code on the server.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", host="127.0.0.1", port=5001)
