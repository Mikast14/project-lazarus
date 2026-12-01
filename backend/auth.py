"""Logging in, shared by all stations.

Put @login_required above an endpoint; inside it, g.user is the logged-in user (id, username, role).
"""
from functools import wraps

from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash

from database import get_db

bp = Blueprint("auth", __name__, url_prefix="/api")


# shortcut: no limit on login attempts; add one if this ever runs outside the training VM.
@bp.post("/login")
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        data = {}
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "username and password are required"}), 400

    conn = get_db()
    user = conn.execute(
        "SELECT id, username, role, password_hash FROM users WHERE username = ?", (username,)).fetchone()
    conn.close()

    # One answer for an unknown user and a wrong password, so it does not reveal which names exist.
    if user is None or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "wrong username or password"}), 401

    session.clear()
    session["user_id"] = user["id"]
    return jsonify({"id": user["id"], "username": user["username"], "role": user["role"]})


@bp.get("/me")
def me():
    """The logged-in user, or null. Not a 401: the frontend asks this on every page load."""
    user = current_user()
    return jsonify(dict(user) if user else None)


def current_user():
    conn = get_db()
    user = conn.execute(
        "SELECT id, username, role FROM users WHERE id = ?", (session.get("user_id"),)).fetchone()
    conn.close()
    return user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        g.user = current_user()
        if g.user is None:
            return jsonify({"error": "log in first"}), 401
        return view(*args, **kwargs)
    return wrapped
