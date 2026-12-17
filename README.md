# Artem Clava Website

A business website for Artem Clava, with a static HTML/CSS/JavaScript frontend and a Python FastAPI backend for account access and enquiries. The project includes Dockerfiles and Docker Compose for local containerized execution.

## Technology

- Frontend: HTML, CSS, JavaScript, Nginx
- Backend: Python, FastAPI, Uvicorn
- Database: SQLite
- Containers: Docker and Docker Compose

## Run locally with Docker

1. Install and start Docker Desktop.
2. Clone this repository and open its folder:

   ```powershell
   git clone https://github.com/Rithu04/Artem-Clava-Website.git
   cd Artem-Clava-Website
   ```

3. Create your private backend environment file:

   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```

4. Open `backend/.env`. Set a long random `ARTEM_API_KEY`. To enable the admin account, set `ADMIN_EMAIL` and a unique `ADMIN_PASSWORD` of at least 12 characters. Do not use the example values as real credentials. Keep this file private; it is excluded from Git.
5. Create the local SQLite database file for the Docker bind mount:

   ```powershell
   New-Item -ItemType File -Path backend\artem_clava.db -Force
   ```

6. Build and start the containers:

   ```powershell
   docker compose up --build -d
   ```

7. Open the website and API documentation:

   - Website: http://localhost:8080
   - Backend API docs: http://localhost:8001/docs
   - Backend health: http://localhost:8001/health

The API creates missing SQLite tables automatically and adds the `user_id` column to older enquiry databases without deleting existing enquiry rows. `DATABASE_PATH` can override the database file location.

To stop the containers, run `docker compose down`. Your local database file remains in `backend/`.

## Test the API

After starting the backend with a disposable/test database, run:

```powershell
python backend\smoke_test.py http://localhost:8001
```

The smoke test creates a uniquely named test user and enquiry, verifies registration, duplicate-email handling, login, session cookies, enquiry retrieval, and logout. Run it against a test database, not a production database.

## Security notes

- Never commit `backend/.env`, database files, passwords, or API keys.
- The API does not create an admin account unless `ADMIN_PASSWORD` is explicitly configured. No default admin password is shipped.
- `COOKIE_SECURE=false` is intended only for local HTTP testing. Configure HTTPS and set `COOKIE_SECURE=true` before production deployment.
- Set `CORS_ORIGINS` to a comma-separated list only if a separate frontend origin needs cross-origin API access. The Nginx reverse-proxy setup uses same-origin `/api` requests.
- Replace all example environment values before running the application.

## Repository layout

- `frontend/` — website pages, styles, scripts, images, and Nginx configuration
- `backend/` — FastAPI application, requirements, Dockerfile, and API smoke test
- `docker-compose.yml` — local multi-container setup
- `.gitignore` — excludes secrets, databases, caches, and local dependencies
