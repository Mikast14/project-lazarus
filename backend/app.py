from flask import Flask, jsonify

from database import get_db, init_db
from planets import PLANETS

app = Flask(__name__)
init_db()   # creates empty tables if needed; run seed.py once to fill them

for planet in PLANETS:
    app.register_blueprint(planet.bp)

@app.get("/api/status")
def status():
    return jsonify({
        "mission": "Lazarus",
        "status": "online",
        "planets": ["Miller", "Mann", "Edmunds"]
    })

@app.get("/api/users")
def users():
    conn = get_db()
    result = conn.execute("SELECT id, username, role FROM users").fetchall()
    conn.close()

    return jsonify([dict(user) for user in result])

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5001)
