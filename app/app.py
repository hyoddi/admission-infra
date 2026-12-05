import json
import os
import socket
from pathlib import Path

import psycopg
import redis
from psycopg.rows import dict_row
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096

BASE = Path(__file__).resolve().parent
SERVER = socket.gethostname()
DUMMY_HASH = generate_password_hash("unused-dummy-password")
CACHE_ENABLED = os.getenv("RESULT_CACHE_ENABLED", "1") == "1"
CACHE_TTL = 60

cache = redis.Redis(
    host="192.168.50.30",
    port=6379,
    password=(BASE / ".redis-password").read_text(),
    decode_responses=True,
    socket_connect_timeout=0.3,
    socket_timeout=0.3,
)


def connect_db():
    return psycopg.connect(
        host="192.168.50.30",
        port=5432,
        dbname="project_db",
        user="project_app",
        passfile=str(BASE / "db.pgpass"),
        connect_timeout=3,
        options="-c statement_timeout=3000",
        row_factory=dict_row,
    )


def get_announcement(conn):
    return conn.execute("""
        SELECT title, release_at,
               clock_timestamp() AS server_time,
               clock_timestamp() >= release_at AS is_open
        FROM announcement WHERE id = 1
    """).fetchone()


@app.after_request
def prevent_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.error("Database operation failed: %s", type(error).__name__)
    return jsonify(error="database_unavailable"), 503


@app.get("/healthz")
def healthz():
    return jsonify(status="ok", server=SERVER)


@app.get("/readyz")
def readyz():
    with connect_db() as conn:
        conn.execute("SELECT 1").fetchone()
    return jsonify(status="ready", database="ok", server=SERVER)


@app.get("/api/announcement")
def announcement():
    with connect_db() as conn:
        info = get_announcement(conn)

    if info is None:
        return jsonify(error="announcement_not_configured"), 503

    return jsonify(
        title=info["title"],
        release_at=info["release_at"].isoformat(),
        server_time=info["server_time"].isoformat(),
        is_open=info["is_open"],
    )


@app.post("/api/results/lookup")
def lookup():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="invalid_request"), 400

    application_no = body.get("application_no")
    password = body.get("password")

    if (
        not isinstance(application_no, str)
        or not isinstance(password, str)
        or not 1 <= len(application_no) <= 32
        or not 1 <= len(password) <= 256
    ):
        return jsonify(error="invalid_request"), 400

    with connect_db() as conn:
        info = get_announcement(conn)
        if info is None:
            return jsonify(error="announcement_not_configured"), 503

        if not info["is_open"]:
            return jsonify(
                error="not_released",
                release_at=info["release_at"].isoformat(),
            ), 403

        auth = conn.execute("""
            SELECT password_hash FROM applicants
            WHERE application_no = %s
        """, (application_no,)).fetchone()

        stored_hash = auth["password_hash"] if auth else DUMMY_HASH
        password_matches = check_password_hash(stored_hash, password)
        if auth is None or not password_matches:
            return jsonify(error="invalid_credentials"), 401

        key = (
            f"project:result:v1:{info['release_at'].isoformat()}"
            f":{application_no}"
        )
        data = None
        cache_status = "OFF"

        if CACHE_ENABLED:
            cache_status = "MISS"
            try:
                cached = cache.get(key)
                if cached is not None:
                    candidate = json.loads(cached)
                    fields = {
                        "application_no", "applicant_name",
                        "department", "result", "waitlist_no",
                    }
                    if (
                        isinstance(candidate, dict)
                        and fields <= candidate.keys()
                        and candidate["application_no"] == application_no
                    ):
                        data = candidate
                        cache_status = "HIT"
            except (redis.RedisError, ValueError, UnicodeError):
                cache_status = "BYPASS"
                app.logger.warning("Result cache unavailable or invalid")

        if data is None:
            data = conn.execute("""
                SELECT application_no, applicant_name, department,
                       result, waitlist_no
                FROM applicants WHERE application_no = %s
            """, (application_no,)).fetchone()

            if data is None:
                return jsonify(error="invalid_credentials"), 401

            if CACHE_ENABLED and cache_status == "MISS":
                try:
                    cache.set(key, json.dumps(data), ex=CACHE_TTL)
                except redis.RedisError:
                    cache_status = "BYPASS"
                    app.logger.warning("Result cache write failed")

    response = jsonify(**data, server=SERVER)
    response.headers["X-Cache"] = cache_status
    return response


@app.get("/")
def index():
    return app.send_static_file("index.html")
