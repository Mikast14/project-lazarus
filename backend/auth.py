"""Logging in with Flask's session cookie. Shared by all three planets.

POST /api/login   {"username": ..., "password": ...}
POST /api/logout
GET  /api/me

Use @login_required on an endpoint that needs a logged-in user; current_user() tells you who it is.
"""
from functools import wraps

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash

from database import get_db

bp = Blueprint("auth", __name__, url_prefix="/api")


def current_user():
    """The logged-in user as {"id", "username", "role"}, or None."""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    conn = get_db()
    row = conn.execute("SELECT id, username, role FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return jsonify({"error": "login required"}), 401
        return view(*args, **kwargs)
    return wrapper


@bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    row = conn.execute(
        "SELECT id, username, role, password_hash FROM users WHERE username = ?",
        (data.get("username", ""),)).fetchone()
    conn.close()
    # Same answer for an unknown user and a wrong password, so the login does not reveal usernames.
    if row is None or not check_password_hash(row["password_hash"], data.get("password", "")):
        return jsonify({"error": "invalid username or password"}), 401
    session.clear()
    session["user_id"] = row["id"]
    return jsonify({"id": row["id"], "username": row["username"], "role": row["role"]})


@bp.post("/logout")
def logout():
    session.clear()
    return jsonify({"status": "logged out"})


@bp.get("/me")
def me():
    user = current_user()
    if user is None:
        return jsonify({"error": "not logged in"}), 401
    return jsonify(user)
