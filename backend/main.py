from fastapi import FastAPI, HTTPException, Header, Depends, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from dotenv import load_dotenv
from typing import Optional
import os, secrets, sqlite3, hashlib, hmac, time

load_dotenv(override=True)
app = FastAPI(title="Artem Clava Demo API", docs_url="/docs", redoc_url="/redoc")
API_KEY = os.getenv("ARTEM_API_KEY")
SESSION_COOKIE = "artem_session"
SESSION_DAYS = 7

app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$", allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

def get_db_connection():
    conn = sqlite3.connect("artem_clava.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer', created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL,
            expires_at INTEGER NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id)
        )""")
        columns = [row["name"] for row in conn.execute("PRAGMA table_info(enquiries)").fetchall()]
        if columns and "user_id" not in columns:
            conn.execute("ALTER TABLE enquiries ADD COLUMN user_id INTEGER")
        admin_email = os.getenv("ADMIN_EMAIL", "admin@artemclava.demo").strip().lower()
        existing_admin = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
        if not existing_admin:
            admin_password = os.getenv("ADMIN_PASSWORD", "")
            if len(admin_password) < 12:
                raise RuntimeError("Set ADMIN_PASSWORD to a strong password of at least 12 characters.")
            conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                         ("Artem Clava Admin", admin_email, hash_password(admin_password), "admin"))
        conn.commit()
    finally:
        conn.close()

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 240000)
    return salt.hex() + "$" + digest.hex()

def check_password(password: str, stored: str) -> bool:
    try:
        salt_hex, digest_hex = stored.split("$", 1)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 240000)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except Exception:
        return False

def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def current_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Please log in")
    conn = get_db_connection()
    try:
        row = conn.execute("""SELECT users.id,users.name,users.email,users.role
            FROM sessions JOIN users ON users.id=sessions.user_id
            WHERE sessions.token_hash=? AND sessions.expires_at>?""",
            (token_digest(token), int(time.time()))).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
        return dict(row)
    finally:
        conn.close()

def require_admin(request: Request):
    user = current_user(request)
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access only")
    return user

def verify_api_key(x_api_key: str = Header(default="")):
    if not API_KEY or not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")

class RegisterInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class Enquiry(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    service: str
    message: str = Field(min_length=5, max_length=2000)

class EnquiryServiceUpdate(BaseModel):
    service: str = Field(min_length=2, max_length=100)

@app.on_event("startup")
def startup():
    init_db()

@app.get("/")
def home():
    return {"message":"Welcome to Artem Clava Backend!", "status":"Backend is running successfully"}

@app.get("/about")
def about():
    return {"project":"Artem Clava", "technology":"Python FastAPI + SQLite"}

@app.post("/auth/register")
def register(data: RegisterInput):
    email = str(data.email).lower()
    conn = get_db_connection()
    try:
        if conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            raise HTTPException(status_code=409, detail="An account with this email already exists")
        cursor = conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                              (data.name.strip(), email, hash_password(data.password), "customer"))
        conn.commit()
        return {"success":True, "message":"Your demo account is ready. Please log in.", "user_id":cursor.lastrowid}
    finally:
        conn.close()

@app.post("/auth/login")
def login(data: LoginInput, response: Response):
    email = str(data.email).lower()
    conn = get_db_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not user or not check_password(data.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Email or password is incorrect")
        token = secrets.token_urlsafe(36)
        conn.execute("INSERT INTO sessions(token_hash,user_id,expires_at) VALUES(?,?,?)",
                     (token_digest(token), user["id"], int(time.time()) + SESSION_DAYS*86400))
        conn.commit()
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax",
                            secure=os.getenv("COOKIE_SECURE","false").lower()=="true",
                            max_age=SESSION_DAYS*86400, path="/")
        return {"success":True, "role":user["role"], "name":user["name"]}
    finally:
        conn.close()

@app.get("/auth/me")
def me(request: Request):
    return {"user":current_user(request)}

@app.post("/auth/logout")
def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        conn = get_db_connection()
        try:
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))
            conn.commit()
        finally:
            conn.close()
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"success":True, "message":"You have been logged out"}

@app.get("/auth/my-enquiries")
def my_enquiries(request: Request):
    user = current_user(request)
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT id,name,email,service,message FROM enquiries WHERE user_id=? OR (user_id IS NULL AND lower(email)=?) ORDER BY id DESC",
                            (user["id"], user["email"].lower())).fetchall()
        return {"total":len(rows), "enquiries":[dict(row) for row in rows]}
    finally:
        conn.close()

@app.get("/admin/enquiries")
def admin_enquiries(request: Request):
    require_admin(request)
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT id,name,email,service,message FROM enquiries ORDER BY id DESC").fetchall()
        return {"total":len(rows), "enquiries":[dict(row) for row in rows]}
    finally:
        conn.close()

@app.put("/admin/enquiries/{enquiry_id}")
def admin_update_enquiry(enquiry_id: int, update: EnquiryServiceUpdate, request: Request):
    require_admin(request)
    conn = get_db_connection()
    try:
        cursor = conn.execute("UPDATE enquiries SET service=? WHERE id=?", (update.service, enquiry_id))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success":True, "message":"Enquiry updated"}
    finally:
        conn.close()

@app.delete("/admin/enquiries/{enquiry_id}")
def admin_delete_enquiry(enquiry_id: int, request: Request):
    require_admin(request)
    conn = get_db_connection()
    try:
        cursor = conn.execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success":True, "message":"Enquiry deleted"}
    finally:
        conn.close()

@app.post("/enquiries")
def create_enquiry(enquiry: Enquiry, request: Request):
    user = None
    try:
        user = current_user(request)
    except HTTPException:
        pass
    conn = get_db_connection()
    try:
        cursor = conn.execute("INSERT INTO enquiries(name,email,service,message,user_id) VALUES(?,?,?,?,?)",
                              (enquiry.name, str(enquiry.email).lower(), enquiry.service, enquiry.message, user["id"] if user else None))
        conn.commit()
        return {"success":True, "message":"Your enquiry has been submitted successfully!", "enquiry":{"id":cursor.lastrowid,"name":enquiry.name,"email":str(enquiry.email),"service":enquiry.service,"message":enquiry.message}}
    finally:
        conn.close()

# Legacy API-key-protected endpoints retained for the existing DevOps demo.
@app.get("/enquiries")
def get_enquiries(api_key: str = Depends(verify_api_key)):
    conn = get_db_connection()
    try:
        rows = conn.execute("SELECT * FROM enquiries ORDER BY id").fetchall()
        return {"total":len(rows), "enquiries":[dict(row) for row in rows]}
    finally:
        conn.close()

@app.put("/enquiries/{enquiry_id}")
def update_enquiry_service(enquiry_id: int, update: EnquiryServiceUpdate, api_key: str = Depends(verify_api_key)):
    conn = get_db_connection()
    try:
        cursor = conn.execute("UPDATE enquiries SET service=? WHERE id=?", (update.service, enquiry_id))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success":True, "message":"Enquiry updated successfully!"}
    finally:
        conn.close()

@app.delete("/enquiries/{enquiry_id}")
def delete_enquiry(enquiry_id: int, api_key: str = Depends(verify_api_key)):
    conn = get_db_connection()
    try:
        cursor = conn.execute("DELETE FROM enquiries WHERE id=?", (enquiry_id,))
        conn.commit()
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Enquiry not found")
        return {"success":True, "message":f"Enquiry {enquiry_id} deleted successfully!"}
    finally:
        conn.close()
