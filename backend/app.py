from flask import Flask, jsonify

app = Flask(__name__)

@app.get("/api/status")
def status():
    return jsonify({
        "mission": "Lazarus",
        "status": "online",
        "planets": ["Miller", "Mann", "Edmunds"]
    })

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)