# Optional Flask API

This directory contains a separate Flask implementation of the Artem Clava API. It is an alternative backend for development and evaluation; the main Docker Compose stack continues to use the existing FastAPI service in `backend/`.

## Features

- Customer registration, login, logout and session lookup.
- Password hashing with PBKDF2-HMAC-SHA256 and random salts.
- HTTP-only, SameSite=Lax session cookies.
- Customer-specific enquiry history.
- Enquiry submission and admin-only enquiry management.
- API-key-protected legacy enquiry routes.
- SQLite persistence, request validation, rate limiting and security response headers.

## Local setup (Windows PowerShell)

```powershell
cd backend-flask
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and replace the ARTEM_API_KEY placeholder.
python -m flask --app app run --host 127.0.0.1 --port 5000
```

The Flask API root is `http://127.0.0.1:5000/`. The public health/info routes are `/` and `/about`.

## Run tests

Run the test suite from this directory:

```powershell
python -m unittest discover -s tests -v
```

The tests use a temporary SQLite database and test-only API key.

## Docker

Create a private `.env` file from `.env.example`, then build and run the Flask API separately from the main Compose stack:

```powershell
docker build -t artem-clava-flask ./backend-flask
docker run -d --name artem-clava-flask -p 5000:5000 --env-file backend-flask/.env -e DATABASE_PATH=/app/data/artem_clava_flask.db -v artem-clava-flask-data:/app/data artem-clava-flask:latest
```

The named volume keeps the Flask SQLite database when the container is recreated. To stop and remove the container without deleting its database volume:

```powershell
docker stop artem-clava-flask
docker rm artem-clava-flask
```

## Environment and security

- Keep `.env`, database files and credentials private; they are excluded from Git.
- Set a unique, strong `ARTEM_API_KEY`.
- Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` only when an admin account is required. The password must be at least 12 characters.
- Set `COOKIE_SECURE=true` behind HTTPS.
- Set `CORS_ORIGINS` to exact trusted frontend origins when the frontend is hosted separately.
- The default rate-limit store is in-memory. Use Redis for multi-worker production deployments.
- This Flask API is not wired into the main frontend Compose stack by default. Configure and test the frontend API base URL and cookie/CORS behavior before switching from FastAPI.
