import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path
from functools import wraps

from dotenv import load_dotenv
from email_validator import EmailNotValidError, validate_email
from flask import Flask, g, jsonify, make_response, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

app = Flask(__name__)
app.config.update(
    JSON_SORT_KEYS=False,
    SESSION_COOKIE_NAME="artem_session",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    MAX_CONTENT_LENGTH=1024 * 1024,
)

CORS_ORIGINS = [origin.strip() for origin in os.getenv("CORS_ORIGINS", "").split(",") if origin.strip()]

CORS(
    app,
    origins=CORS_ORIGINS or re.compile(r"https?://(localhost|127\.0\.0\.1)(:\d+)?$"),
    supports_credentials=True,
    allow_headers=["Content-Type", "X-API-Key"],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
)

DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "artem_clava_flask.db")))
SESSION_COOKIE = "artem_session"
SESSION_DAYS = 7
PASSWORD_ITERATIONS = 240000
API_KEY = os.getenv("ARTEM_API_KEY", "")


def get_db():
    if "db" not in g:
        DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(DATABASE_PATH), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DATABASE_PATH), timeout=15)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS enquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            service TEXT,
            message TEXT NOT NULL,
            user_id INTEGER,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE SET NULL
        )""")
        columns = [row[1] for row in conn.execute("PRAGMA table_info(enquiries)")]
        if "user_id" not in columns:
            conn.execute("ALTER TABLE enquiries ADD COLUMN user_id INTEGER")
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))

        # Create an admin only when explicit credentials are supplied in .env.
        admin_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if admin_email and admin_password:
            try:
                admin_email = normalize_email(admin_email)
                if len(admin_password) < 12:
                    raise ValueError("ADMIN_PASSWORD must contain at least 12 characters")
                existing = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
                if not existing:
                    conn.execute(
                        "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                        ("Artem Clava Admin", admin_email, hash_password(admin_password), "admin"),
                    )
            except (ValueError, EmailNotValidError):
                raise
        conn.commit()
    finally:
        conn.close()


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return salt.hex() + "$" + digest.hex()


def check_password(password, stored):
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PASSWORD_ITERATIONS
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def token_digest(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def normalize_email(value):
    if not isinstance(value, str):
        raise ValueError("A valid email address is required")
    return validate_email(value.strip(), check_deliverability=False).normalized.lower()


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object")
    return data


def required_text(data, key, minimum=1, maximum=2000):
    value = data.get(key)
    if not isinstance(value, str):
        raise ValueError(f"{key} is required")
    value = value.strip()
    if len(value) < minimum or len(value) > maximum:
        raise ValueError(f"{key} must be between {minimum} and {maximum} characters")
    return value


def current_user():
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    row = get_db().execute(
        """SELECT users.id, users.name, users.email, users.role
           FROM sessions JOIN users ON users.id=sessions.user_id
           WHERE sessions.token_hash=? AND sessions.expires_at>?""",
        (token_digest(token), int(time.time())),
    ).fetchone()
    return dict(row) if row else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            return jsonify({"detail": "Please log in"}), 401
        g.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapper(*args, **kwargs):
        if g.current_user["role"] != "admin":
            return jsonify({"detail": "Admin access only"}), 403
        return fn(*args, **kwargs)
    return wrapper


def verify_api_key(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        supplied = request.headers.get("X-API-Key", "")
        if not API_KEY or not hmac.compare_digest(supplied, API_KEY):
            return jsonify({"detail": "Invalid or missing API key"}), 401
        return fn(*args, **kwargs)
    return wrapper


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"detail": "Request body is too large (1 MB maximum)"}), 413


@app.errorhandler(429)
def rate_limited(_error):
    return jsonify({"detail": "Too many requests. Please try again later."}), 429


@app.errorhandler(EmailNotValidError)
def invalid_email(_error):
    return jsonify({"detail": "Please provide a valid email address"}), 400


@app.get("/")
def home():
    return jsonify({"message": "Artem Clava Flask API is running", "status": "success"})


@app.get("/about")
def about():
    return jsonify({"project": "Artem Clava", "backend": "Flask", "database": "SQLite", "version": "1.0"})


@app.post("/auth/register")
@limiter.limit("5 per minute")
def register():
    try:
        data = json_body()
        name = required_text(data, "name", 2, 100)
        email = normalize_email(data.get("email"))
        password = required_text(data, "password", 8, 128)
        db = get_db()
        if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            return jsonify({"detail": "An account with this email already exists"}), 409
        cursor = db.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
            (name, email, hash_password(password), "customer"),
        )
        db.commit()
        return jsonify({"success": True, "message": "Your account is ready. Please log in.",
                        "user_id": cursor.lastrowid}), 201
    except (ValueError, EmailNotValidError) as exc:
        return jsonify({"detail": str(exc)}), 400


@app.post("/auth/login")
@limiter.limit("10 per minute")
def login():
    try:
        data = json_body()
        email = normalize_email(data.get("email"))
        password = required_text(data, "password", 1, 128)
    except (ValueError, EmailNotValidError) as exc:
        return jsonify({"detail": str(exc)}), 400

    user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password(password, user["password_hash"]):
        return jsonify({"detail": "Email or password is incorrect"}), 401

    token = secrets.token_urlsafe(36)
    db = get_db()
    db.execute(
        "INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
        (token_digest(token), user["id"], int(time.time()) + SESSION_DAYS * 86400),
    )
    db.commit()
    response = make_response(jsonify({"success": True, "role": user["role"], "name": user["name"]}))
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, samesite="Lax",
        secure=app.config["SESSION_COOKIE_SECURE"], max_age=SESSION_DAYS * 86400, path="/"
    )
    return response


@app.get("/auth/me")
@login_required
def me():
    return jsonify({"user": g.current_user})


@app.post("/auth/logout")
def logout():
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        get_db().execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))
        get_db().commit()
    response = make_response(jsonify({"success": True, "message": "You have been logged out"}))
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="Lax",
                           secure=app.config["SESSION_COOKIE_SECURE"])
    return response


@app.get("/auth/my-enquiries")
@login_required
def my_enquiries():
    user = g.current_user
    rows = get_db().execute(
        """SELECT id,name,email,service,message FROM enquiries
           WHERE user_id=? OR (user_id IS NULL AND lower(email)=?)
           ORDER BY id DESC""",
        (user["id"], user["email"].lower()),
    ).fetchall()
    return jsonify({"total": len(rows), "enquiries": [dict(row) for row in rows]})


@app.post("/enquiries")
@limiter.limit("10 per minute")
def create_enquiry():
    try:
        data = json_body()
        name = required_text(data, "name", 2, 100)
        email = normalize_email(data.get("email"))
        service = required_text(data, "service", 2, 100)
        message = required_text(data, "message", 5, 2000)
    except (ValueError, EmailNotValidError) as exc:
        return jsonify({"detail": str(exc)}), 400

    user = current_user()
    cursor = get_db().execute(
        "INSERT INTO enquiries(name,email,service,message,user_id) VALUES(?,?,?,?,?)",
        (name, email, service, message, user["id"] if user else None),
    )
    get_db().commit()
    return jsonify({
        "success": True,
        "message": "Your enquiry has been submitted successfully!",
        "enquiry": {"id": cursor.lastrowid, "name": name, "email": email,
                    "service": service, "message": message},
    }), 201


@app.get("/admin/enquiries")
@admin_required
def admin_enquiries():
    rows = get_db().execute(
        "SELECT id,name,email,service,message FROM enquiries ORDER BY id DESC"
    ).fetchall()
    return jsonify({"total": len(rows), "enquiries": [dict(row) for row in rows]})


@app.put("/admin/enquiries/<int:enquiry_id>")
@admin_required
def admin_update_enquiry(enquiry_id):
    try:
        service = required_text(json_body(), "service", 2, 100)
    except ValueError as exc:
        return jsonify({"detail": str(exc)}), 400
    cursor = get_db().execute("UPDATE enquiries SET service=? WHERE id=?", (service, enquiry_id))
    get_db().commit()
    if cursor.rowcount == 0:
        return jsonify({"detail": "Enquiry not found"}), 404
    return jsonify({"success": True, "message": "Enquiry updated"})


@app.delete("/admin/enquiries/<int:enquiry_id>")
@admin_required
def admin_delete_enquiry(enquiry_id):
    cursor = get_db().execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
    get_db().commit()
    if cursor.rowcount == 0:
        return jsonify({"detail": "Enquiry not found"}), 404
    return jsonify({"success": True, "message": "Enquiry deleted"})


# Legacy API-key-protected routes retained for the existing DevOps integration.
@app.get("/enquiries")
@verify_api_key
def get_enquiries():
    rows = get_db().execute("SELECT * FROM enquiries ORDER BY id").fetchall()
    return jsonify({"total": len(rows), "enquiries": [dict(row) for row in rows]})


@app.put("/enquiries/<int:enquiry_id>")
@verify_api_key
def update_enquiry_service(enquiry_id):
    try:
        service = required_text(json_body(), "service", 2, 100)
    except ValueError as exc:
        return jsonify({"detail": str(exc)}), 400
    cursor = get_db().execute("UPDATE enquiries SET service=? WHERE id=?", (service, enquiry_id))
    get_db().commit()
    if cursor.rowcount == 0:
        return jsonify({"detail": "Enquiry not found"}), 404
    return jsonify({"success": True, "message": "Enquiry updated successfully!"})


@app.delete("/enquiries/<int:enquiry_id>")
@verify_api_key
def delete_enquiry(enquiry_id):
    cursor = get_db().execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
    get_db().commit()
    if cursor.rowcount == 0:
        return jsonify({"detail": "Enquiry not found"}), 404
    return jsonify({"success": True, "message": f"Enquiry {enquiry_id} deleted successfully!"})


# Initialize the isolated Flask database. The existing FastAPI database is untouched.
init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=False)
