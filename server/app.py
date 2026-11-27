"""Plant Care Tracker API: user accounts and each user's plants.

Environment variables:
  DATABASE_URL    PostgreSQL connection string (Azure), including sslmode=require
  JWT_SECRET      long random string used to sign login tokens (32+ characters)
  ALLOWED_ORIGIN  address of the website, e.g. https://my-site.onrender.com
  ALLOW_SQLITE=1  local testing only: use a SQLite file instead of PostgreSQL
"""
import os
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jwt
from flask import Flask, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

DATABASE_URL = os.getenv("DATABASE_URL", "")
SQLITE_PATH = os.getenv("SQLITE_PATH", str(Path(__file__).with_name("local.db")))
JWT_SECRET = os.getenv("JWT_SECRET", "")
ALLOWED_ORIGIN = os.getenv("ALLOWED_ORIGIN", "http://localhost:3000").rstrip("/")

if len(JWT_SECRET) < 32:
    raise RuntimeError("Set JWT_SECRET to a random string of at least 32 characters.")
if not DATABASE_URL and os.getenv("ALLOW_SQLITE") != "1":
    raise RuntimeError("Set DATABASE_URL (or ALLOW_SQLITE=1 for local testing).")

EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
HEALTH = {"Healthy", "Need Attention", "Unhealthy"}
ICONS = {"sprout", "leaf", "flower", "tree", "fern", "succulent"}

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        id {serial},
        email TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        garden_version INTEGER NOT NULL DEFAULT 0,
        next_plant_id INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE TABLE IF NOT EXISTS plants (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        id INTEGER NOT NULL,
        name TEXT NOT NULL,
        plant_type TEXT NOT NULL,
        watering_days INTEGER NOT NULL CHECK (watering_days > 0),
        sunlight TEXT NOT NULL,
        health TEXT NOT NULL,
        last_watered TEXT,
        image_url TEXT,
        icon TEXT NOT NULL,
        PRIMARY KEY (user_id, id)
    )""",
    """CREATE TABLE IF NOT EXISTS watering_events (
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        id TEXT NOT NULL,
        plant_id INTEGER NOT NULL,
        watered_on TEXT NOT NULL,
        PRIMARY KEY (user_id, id)
    )""",
]


class Database:
    """Same SQL for PostgreSQL and SQLite; only the placeholder differs."""

    def __init__(self, connection, postgres):
        self.connection = connection
        self.postgres = postgres

    def run(self, sql, params=()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        cursor = self.connection.cursor()
        cursor.execute(sql, params)
        return cursor


@contextmanager
def database():
    """One transaction: commit on success, roll back on any error."""
    if DATABASE_URL:
        import psycopg

        connection = psycopg.connect(DATABASE_URL, connect_timeout=10)
    else:
        connection = sqlite3.connect(SQLITE_PATH)
        connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield Database(connection, bool(DATABASE_URL))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_tables():
    serial = "SERIAL PRIMARY KEY" if DATABASE_URL else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with database() as db:
        for statement in SCHEMA:
            db.run(statement.replace("{serial}", serial))


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
create_tables()

attempts = {}  # per-process brute-force brake for sign-in


def error(message, status=400):
    return jsonify(error=message), status


@app.after_request
def cors(response):
    if request.headers.get("Origin") == ALLOWED_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, OPTIONS"
    response.headers["Vary"] = "Origin"
    response.headers["Cache-Control"] = "no-store"
    return response


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) else ""


def session_for(user_id, name, email):
    expires = datetime.now(timezone.utc) + timedelta(days=7)
    token = jwt.encode({"sub": str(user_id), "exp": expires}, JWT_SECRET, algorithm="HS256")
    return jsonify(token=token, user={"id": user_id, "name": name, "email": email})


def current_user_id():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        claims = jwt.decode(header[7:], JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None


@app.get("/api/health")
def health():
    with database() as db:
        db.run("SELECT 1").fetchone()
    return jsonify(ok=True)


@app.post("/api/register")
def register():
    data = body()
    name = text(data.get("name"), 80)
    email = text(data.get("email"), 200).lower()
    password = data.get("password")
    if not name:
        return error("Enter your name.")
    if not EMAIL.match(email):
        return error("Enter a valid email address.")
    if not isinstance(password, str) or not 8 <= len(password) <= 200:
        return error("Use a password of 8 to 200 characters.")
    with database() as db:
        row = db.run(
            "INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?) "
            "ON CONFLICT (email) DO NOTHING RETURNING id",
            (email, name, generate_password_hash(password)),
        ).fetchone()
    if row is None:
        return error("An account with this email already exists.", 409)
    return session_for(row[0], name, email), 201


@app.post("/api/login")
def login():
    data = body()
    email = text(data.get("email"), 200).lower()
    password = data.get("password") if isinstance(data.get("password"), str) else ""
    now = time.time()
    recent = [t for t in attempts.get(email, []) if now - t < 900]
    if len(recent) >= 10:
        return error("Too many attempts. Try again in 15 minutes.", 429)
    with database() as db:
        row = db.run("SELECT id, name, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if row is None or not check_password_hash(row[2], password[:200]):
        attempts[email] = recent + [now]
        return error("Email or password is incorrect.", 401)
    attempts.pop(email, None)
    return session_for(row[0], row[1], email)


@app.before_request
def require_login():
    if request.path == "/api/garden" and request.method != "OPTIONS":
        g.user_id = current_user_id()
        if g.user_id is None:
            return error("Please sign in again.", 401)


@app.get("/api/garden")
def get_garden():
    with database() as db:
        user = db.run("SELECT garden_version, next_plant_id FROM users WHERE id = ?", (g.user_id,)).fetchone()
        if user is None:
            return error("Please sign in again.", 401)
        plants = db.run(
            "SELECT id, name, plant_type, watering_days, sunlight, health, last_watered, image_url, icon "
            "FROM plants WHERE user_id = ? ORDER BY id", (g.user_id,)
        ).fetchall()
        events = db.run(
            "SELECT id, plant_id, watered_on FROM watering_events WHERE user_id = ?", (g.user_id,)
        ).fetchall()
    keys = ["id", "name", "plant_type", "watering_days", "sunlight", "health", "last_watered", "image_url", "icon"]
    return jsonify(
        version=user[0],
        nextId=user[1],
        plants=[dict(zip(keys, row)) for row in plants],
        wateringEvents=[{"id": e[0], "plantId": e[1], "date": e[2]} for e in events],
    )


def whole_number(value):
    if type(value) is not int or not 0 < value < 2_000_000_000:
        raise ValueError("Numbers must be positive whole numbers.")
    return value


def iso_date(value):
    return date.fromisoformat(value).isoformat()


def plant_row(p):
    name = text(p.get("name"), 120)
    if not name or p.get("health") not in HEALTH:
        raise ValueError("Each plant needs a name and a valid health value.")
    return (
        whole_number(p.get("id")),
        name,
        text(p.get("plant_type"), 120),
        whole_number(p.get("watering_days")),
        text(p.get("sunlight"), 120),
        p["health"],
        iso_date(p["last_watered"]) if p.get("last_watered") else None,
        text(p.get("image_url"), 500_000) or None,
        p.get("icon") if p.get("icon") in ICONS else "sprout",
    )


@app.put("/api/garden")
def save_garden():
    data = body()
    try:
        version = data["version"]
        next_id = whole_number(data["nextId"])
        if type(version) is not int or len(data["plants"]) > 500 or len(data["wateringEvents"]) > 10_000:
            raise ValueError("Too much data.")
        plants = [plant_row(p) for p in data["plants"]]
        events = [
            (text(e["id"], 100), whole_number(e["plantId"]), iso_date(e["date"]))
            for e in data["wateringEvents"]
        ]
        if len({p[0] for p in plants}) != len(plants) or len({e[0] for e in events}) != len(events):
            raise ValueError("Duplicate IDs.")
    except (KeyError, TypeError, ValueError, AttributeError):
        return error("The garden data is not valid.")

    with database() as db:
        # Only save if nobody else saved since this browser loaded the garden.
        updated = db.run(
            "UPDATE users SET garden_version = garden_version + 1, next_plant_id = ? "
            "WHERE id = ? AND garden_version = ?",
            (next_id, g.user_id, version),
        )
        if updated.rowcount != 1:
            return error("Your garden changed on another device. Reload the page.", 409)
        db.run("DELETE FROM plants WHERE user_id = ?", (g.user_id,))
        db.run("DELETE FROM watering_events WHERE user_id = ?", (g.user_id,))
        for row in plants:
            db.run(
                "INSERT INTO plants (user_id, id, name, plant_type, watering_days, sunlight, health, "
                "last_watered, image_url, icon) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (g.user_id, *row),
            )
        for row in events:
            db.run(
                "INSERT INTO watering_events (user_id, id, plant_id, watered_on) VALUES (?, ?, ?, ?)",
                (g.user_id, *row),
            )
    return jsonify(version=version + 1)


if __name__ == "__main__":
    app.run(port=5000)
