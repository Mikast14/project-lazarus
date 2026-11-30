
from flask import Flask, jsonify
from database import init_db, get_db

app = Flask(__name__)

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
    result = conn.execute("SELECT * FROM users").fetchall()
    conn.close()

    return jsonify([dict(user) for user in result])

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="127.0.0.1", port=5000)
