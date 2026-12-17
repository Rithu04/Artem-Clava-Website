"""Artem Clava FastAPI backend. Existing enquiry data is preserved."""
from __future__ import annotations
import hashlib, hmac, os, secrets, sqlite3, time
from pathlib import Path
from typing import Any
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field, field_validator

load_dotenv()
APP_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("DATABASE_PATH", str(APP_DIR / "artem_clava.db")))
API_KEY = os.getenv("ARTEM_API_KEY", "")
SESSION_COOKIE = "artem_session"
SESSION_DAYS = 7
PASSWORD_ITERATIONS = 240_000

app = FastAPI(title="Artem Clava API", description="Backend API for the Artem Clava website.", version="1.1.0")
allowed_origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware, allow_origins=allowed_origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key"],
)

def get_db_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn

def init_db() -> None:
    conn = get_db_connection()
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
            expires_at INTEGER NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        # Ensure fresh installations also have the enquiries table.
        conn.execute("""CREATE TABLE IF NOT EXISTS enquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL, service TEXT NOT NULL, message TEXT NOT NULL,
            user_id INTEGER
        )""")
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(enquiries)")}
        if "user_id" not in columns:
            conn.execute("ALTER TABLE enquiries ADD COLUMN user_id INTEGER")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_enquiries_user_id ON enquiries(user_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_enquiries_email ON enquiries(email)")
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))

        # Never create an administrator with a hard-coded/default password.
        admin_password = os.getenv("ADMIN_PASSWORD", "")
        if admin_password:
            if len(admin_password) < 12:
                raise RuntimeError("ADMIN_PASSWORD must contain at least 12 characters.")
            admin_email = os.getenv("ADMIN_EMAIL", "admin@example.com").strip().lower()
            existing = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'admin')",
                    (os.getenv("ADMIN_NAME", "Artem Clava Admin").strip(), admin_email, hash_password(admin_password)),
                )
        conn.commit()
    finally:
        conn.close()

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return salt.hex() + "$" + digest.hex()

def check_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PASSWORD_ITERATIONS)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False

def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

def current_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Please log in")
    conn = get_db_connection()
    try:
        row = conn.execute("""SELECT users.id,users.name,users.email,users.role
            FROM sessions JOIN users ON users.id=sessions.user_id
            WHERE sessions.token_hash=? AND sessions.expires_at>?""",
            (token_digest(token), int(time.time()))).fetchone()
        if row is None:
            raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
        return dict(row)
    finally:
        conn.close()

def require_admin(request: Request) -> dict[str, Any]:
    user = current_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access only")
    return user

def verify_api_key(x_api_key: str = Header(default="", alias="X-API-Key")) -> None:
    if not API_KEY or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

class RegisterInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least 2 characters")
        return value

class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class Enquiry(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    service: str = Field(min_length=2, max_length=100)
    message: str = Field(min_length=5, max_length=2000)
    @field_validator("name", "service", "message")
    @classmethod
    def trim_text(cls, value: str) -> str:
        return value.strip()

class EnquiryServiceUpdate(BaseModel):
    service: str = Field(min_length=2, max_length=100)
    @field_validator("service")
    @classmethod
    def trim_service(cls, value: str) -> str:
        return value.strip()

@app.on_event("startup")
def startup() -> None:
    init_db()

@app.get("/")
def home() -> dict[str, str]:
    return {"message": "Welcome to Artem Clava Backend!", "status": "Backend is running successfully"}

@app.get("/health")
def health() -> dict[str, str]:
    conn = get_db_connection()
    try:
        conn.execute("SELECT 1")
    finally:
        conn.close()
    return {"status": "healthy", "database": "connected"}

@app.get("/about")
def about() -> dict[str, str]:
    return {"project": "Artem Clava", "technology": "Python FastAPI + SQLite"}

@app.post("/auth/register", status_code=201)
def register(data: RegisterInput) -> dict[str, Any]:
    email = str(data.email).strip().lower()
    conn = get_db_connection()
    try:
        if conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        cursor = conn.execute(
            "INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'customer')",
            (data.name, email, hash_password(data.password)))
        conn.commit()
        return {"success": True, "message": "Your account has been created. Please log in.", "user_id": cursor.lastrowid}
    except sqlite3.IntegrityError:
        conn.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    finally:
        conn.close()

@app.post("/auth/login")
def login(data: LoginInput, response: Response) -> dict[str, Any]:
    email = str(data.email).strip().lower()
    conn = get_db_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user is None or not check_password(data.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Email or password is incorrect")
        token = secrets.token_urlsafe(36)
        conn.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
                     (token_digest(token), user["id"], int(time.time()) + SESSION_DAYS * 86400))
        conn.commit()
        response.set_cookie(
            key=SESSION_COOKIE, value=token, httponly=True,
            secure=os.getenv("COOKIE_SECURE", "false").lower() == "true",
            samesite="lax", max_age=SESSION_DAYS * 86400, path="/")
        return {"success": True, "role": user["role"], "name": user["name"]}
    finally:
        conn.close()

@app.get("/auth/me")
def me(request: Request) -> dict[str, Any]:
    return {"user": current_user(request)}

@app.post("/auth/logout")
def logout(request: Request, response: Response) -> dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        conn = get_db_connection()
        try:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))
            conn.commit()
        finally:
            conn.close()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"success": True, "message": "You have been logged out"}

@app.get("/auth/my-enquiries")
def my_enquiries(request: Request) -> dict[str, Any]:
    user = current_user(request)
    conn = get_db_connection()
    try:
        rows = conn.execute("""SELECT id,name,email,service,message FROM enquiries
            WHERE user_id=? OR (user_id IS NULL AND lower(email)=?) ORDER BY id DESC""",
            (user["id"], user["email"].lower())).fetchall()
        return {"total": len(rows), "enquiries": [dict(row) for row in rows]}
    finally:
        conn.close()

@app.get("/admin/enquiries")
def admin_enquiries(request: Request) -> dict[str, Any]:
    require_admin(request)
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT id,name,email,service,message FROM enquiries ORDER BY id DESC").fetchall()
        return {"total": len(rows), "enquiries": [dict(row) for row in rows]}
    finally:
        conn.close()

@app.put("/admin/enquiries/{enquiry_id}")
def admin_update_enquiry(enquiry_id: int, update: EnquiryServiceUpdate, request: Request) -> dict[str, Any]:
    require_admin(request)
    conn = get_db_connection()
    try:
        cursor = conn.execute("UPDATE enquiries SET service=? WHERE id=?", (update.service, enquiry_id))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success": True, "message": "Enquiry updated"}
    finally:
        conn.close()

@app.delete("/admin/enquiries/{enquiry_id}")
def admin_delete_enquiry(enquiry_id: int, request: Request) -> dict[str, Any]:
    require_admin(request)
    conn = get_db_connection()
    try:
        cursor = conn.execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success": True, "message": "Enquiry deleted"}
    finally:
        conn.close()

@app.post("/enquiries", status_code=201)
def create_enquiry(enquiry: Enquiry, request: Request) -> dict[str, Any]:
    user = None
    try:
        user = current_user(request)
    except HTTPException as exc:
        if exc.status_code != 401:
            raise
    conn = get_db_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO enquiries(name,email,service,message,user_id) VALUES(?,?,?,?,?)",
            (enquiry.name, str(enquiry.email).strip().lower(), enquiry.service, enquiry.message,
             user["id"] if user else None))
        conn.commit()
        return {"success": True, "message": "Your enquiry has been submitted successfully!",
                "enquiry": {"id": cursor.lastrowid, "name": enquiry.name,
                            "email": str(enquiry.email).lower(), "service": enquiry.service,
                            "message": enquiry.message}}
    finally:
        conn.close()

# Legacy API-key-protected endpoints retained for the existing DevOps demo.
@app.get("/enquiries")
def get_enquiries(_: None = Depends(verify_api_key)) -> dict[str, Any]:
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT id,name,email,service,message,user_id FROM enquiries ORDER BY id").fetchall()
        return {"total": len(rows), "enquiries": [dict(row) for row in rows]}
    finally:
        conn.close()

@app.put("/enquiries/{enquiry_id}")
def update_enquiry_service(enquiry_id: int, update: EnquiryServiceUpdate,
                           _: None = Depends(verify_api_key)) -> dict[str, Any]:
    conn = get_db_connection()
    try:
        cursor = conn.execute("UPDATE enquiries SET service=? WHERE id=?", (update.service, enquiry_id))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success": True, "message": "Enquiry updated successfully"}
    finally:
        conn.close()

@app.delete("/enquiries/{enquiry_id}")
def delete_enquiry(enquiry_id: int, _: None = Depends(verify_api_key)) -> dict[str, Any]:
    conn = get_db_connection()
    try:
        cursor = conn.execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success": True, "message": f"Enquiry {enquiry_id} deleted successfully"}
    finally:
        conn.close()
