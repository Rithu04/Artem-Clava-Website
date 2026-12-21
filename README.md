# Artem Clava — Art Meets Architecture

A responsive website for **Artem Clava**, a creative studio bringing art into architecture through bespoke wall murals, original paintings, sculptural installations and art-infused interiors.

This repository contains the website frontend, FastAPI backend, SQLite persistence, customer account flows, enquiry management, and Docker Compose configuration for local development.

<p align="center">
  <strong>Art Meets Architecture · Chennai & Projects Across India</strong>
</p>

## Project at a glance

| Area | Implementation |
|---|---|
| Frontend | HTML5, CSS3, vanilla JavaScript |
| Web server | Nginx |
| Backend API | Python 3.12, FastAPI, Uvicorn |
| Data storage | SQLite |
| Validation | Pydantic, EmailStr |
| Authentication | Cookie-based sessions and PBKDF2-HMAC-SHA256 password hashing |
| Containers | Docker and Docker Compose |

## Website features

### Public website
- Responsive studio homepage with featured services, selected projects and creative process.
- About, services, projects, wall murals, custom paintings and interior design pages.
- Project portfolio with category filters.
- Interactive wall-colour preview with selectable sample colours. This is an illustrative room preview, not an AI-based wall detection or photorealistic rendering feature.
- Contact form that submits project enquiries to the backend.
- Navigation designed for desktop and mobile screens.

### Customer accounts
- Customer registration and login.
- Passwords stored as salted PBKDF2-HMAC-SHA256 hashes.
- HTTP-only session cookie with a seven-day session lifetime.
- Customer dashboard showing account details and enquiries associated with the signed-in account.
- Logout and session invalidation.

### Admin dashboard
- Admin-only enquiry dashboard.
- View submitted enquiries and basic enquiry totals.
- Update an enquiry's service category.
- Delete an enquiry.
- Admin account creation is opt-in through environment configuration; the application does not ship with a default admin password.

### Backend capabilities
- FastAPI REST endpoints with request validation.
- SQLite tables for users, sessions and enquiries.
- Automatic database initialization on application startup.
- Adds the `user_id` column to older enquiry databases when needed, preserving existing enquiry rows.
- Health endpoint checks database connectivity.
- Optional API-key-protected legacy enquiry endpoints for the existing integration/demo workflow.

## Creative service categories

1. **Wall Murals** — bespoke interior and exterior wall artwork.
2. **Custom Paintings** — original paintings, canvas commissions and mixed-media artwork.
3. **Sculptures & 3D Relief** — dimensional wall art and sculptural finishes.
4. **Art-Infused Interiors** — interiors that combine artwork, furnishings, materials and lighting.
5. **Commercial & Experiential Art** — hospitality murals, brand-led installations and architectural facade work.

## Technology and architecture

The application is split into two Docker services:

- **Frontend container:** Nginx serves the static website files from `frontend/`.
- **Backend container:** Uvicorn runs the FastAPI application from `backend/main.py`.
- **Reverse proxy:** Nginx forwards browser requests under `/api/` to the Compose backend service.
- **Database:** SQLite is stored in a host-mounted file at `backend/artem_clava.db`, so the local database can persist when containers are recreated.

## Repository structure

```text
Artem-Clava-Website/
├── frontend/
│   ├── images/                 # Website and portfolio image assets
│   ├── index.html              # Homepage
│   ├── about.html              # About the studio
│   ├── services.html           # Creative services
│   ├── projects.html           # Project portfolio
│   ├── wall-murals.html        # Wall mural services
│   ├── wall-paintings.html     # Custom paintings
│   ├── interior-design.html    # Interior design
│   ├── virtual-studio.html     # Sample wall-colour preview
│   ├── contact.html            # Project enquiry form
│   ├── account.html             # Login and registration
│   ├── dashboard.html          # Customer dashboard
│   ├── admin.html              # Admin enquiry dashboard
│   ├── script.js               # Navigation, portfolio, preview and enquiry logic
│   ├── auth.js                 # Login, registration and dashboard logic
│   ├── styles.css
│   ├── account-styles.css
│   ├── nginx.conf              # Static hosting and API reverse proxy
│   └── Dockerfile
├── backend/
│   ├── main.py                 # FastAPI application and API routes
│   ├── requirements.txt        # Python dependencies
│   ├── smoke_test.py           # API smoke test
│   ├── add_sample_data.py      # Optional sample enquiry data helper
│   ├── .env.example            # Environment-variable template
│   └── Dockerfile
├── docker-compose.yml
├── .gitignore
└── README.md
```

## Run locally with Docker

### Prerequisites
- Git
- Docker Desktop (or Docker Engine with Docker Compose)
- PowerShell on Windows, or a terminal on macOS/Linux

### 1. Clone the repository

```powershell
git clone https://github.com/Rithu04/Artem-Clava-Website.git
cd Artem-Clava-Website
```

### 2. Create the backend environment file

On Windows PowerShell:

```powershell
Copy-Item backend\.env.example backend\.env
```

On macOS/Linux:

```bash
cp backend/.env.example backend/.env
```

Edit `backend/.env` and configure your own values:

| Variable | Purpose |
|---|---|
| `ARTEM_API_KEY` | Secret for API-key-protected legacy enquiry endpoints |
| `ADMIN_EMAIL` | Email address for the optional admin account |
| `ADMIN_PASSWORD` | Optional admin password; if set, must be at least 12 characters |
| `ADMIN_NAME` | Display name for the admin account |
| `COOKIE_SECURE` | Set to `true` when serving over HTTPS; keep `false` only for local HTTP testing |
| `CORS_ORIGINS` | Optional comma-separated list of allowed frontend origins |
| `DATABASE_PATH` | Optional override for the SQLite database path |

The example file does not contain a real API key or admin password. Generate unique secrets for your own environment. Never commit `backend/.env`.

### 3. Create the local SQLite file

The Compose configuration mounts this file into the backend container:

```powershell
New-Item -ItemType File -Path backend\artem_clava.db -Force
```

For macOS/Linux:

```bash
touch backend/artem_clava.db
```

### 4. Build and start the application

```powershell
docker compose up --build -d
```

### 5. Open the application

| Service | Local URL |
|---|---|
| Website | http://localhost:8080 |
| Backend health | http://localhost:8001/health |
| Backend root | http://localhost:8001/ |
| Swagger API documentation | http://localhost:8001/docs |
| ReDoc API documentation | http://localhost:8001/redoc |

The frontend calls the API through the same-origin `/api/` path. Nginx forwards those requests to the backend container on port `8000`.

## Useful Docker commands

```powershell
# Show service/container status
docker compose ps

# Follow logs from both services
docker compose logs -f

# Follow one service
docker compose logs -f frontend
docker compose logs -f backend

# Rebuild and restart after source changes
docker compose up --build -d

# Stop the Compose application
docker compose down
```

Stopping the containers does not delete the host-mounted SQLite database file. Back up the database before performing maintenance or replacing local data.

## API reference

The API is documented interactively at `http://localhost:8001/docs`.

### Health and information

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Backend welcome/status response |
| GET | `/health` | Checks API and SQLite connectivity |
| GET | `/about` | Basic project and technology information |

### Customer authentication and enquiries

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create a customer account |
| POST | `/auth/login` | Authenticate and issue a session cookie |
| GET | `/auth/me` | Return the current signed-in user |
| POST | `/auth/logout` | Invalidate the current session |
| GET | `/auth/my-enquiries` | List enquiries associated with the signed-in customer |
| POST | `/enquiries` | Submit a project enquiry |

### Admin enquiry management

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/enquiries` | List enquiries (admin only) |
| PUT | `/admin/enquiries/{enquiry_id}` | Update an enquiry's service category (admin only) |
| DELETE | `/admin/enquiries/{enquiry_id}` | Delete an enquiry (admin only) |

### API-key-protected legacy endpoints

The backend also retains these endpoints for the existing integration/demo workflow. They require the `X-API-Key` request header configured by `ARTEM_API_KEY`.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/enquiries` | List all enquiries |
| PUT | `/enquiries/{enquiry_id}` | Update an enquiry service |
| DELETE | `/enquiries/{enquiry_id}` | Delete an enquiry |

## Run the API smoke test

The smoke test checks health, registration, duplicate-email validation, login, session handling, enquiry submission/retrieval, authorization and logout.

Run it against a disposable test database, not a live or production database:

```powershell
python backend\smoke_test.py http://localhost:8001
```

The test creates a uniquely named test account and enquiry. It does not clean those records up automatically, so use a disposable database.

## Security and deployment notes

- Keep `backend/.env`, API keys, passwords and SQLite database files out of source control.
- No default admin password is shipped. Set `ADMIN_PASSWORD` explicitly to enable initial admin account creation; it must contain at least 12 characters.
- Use unique, strong secrets in every environment.
- `COOKIE_SECURE=false` is only for local HTTP development. Use HTTPS and set `COOKIE_SECURE=true` in a secure deployment.
- Restrict `CORS_ORIGINS` to trusted origins when a separate frontend origin is required. The included Nginx setup uses same-origin API requests.
- Back up the SQLite database and protect customer enquiry data.
- Review authentication, authorization, rate limiting, logging and deployment settings before exposing the application publicly.

## Project status

This repository contains the static Artem Clava website, FastAPI backend, Docker configuration and API smoke test. The wall-colour preview is a sample visualizer; it should not be described as AI wall detection or a precise real-world rendering system.

---

**Artem Clava — Art Meets Architecture**
*Creative spaces shaped by art, imagination and thoughtful design.*

## Optional Flask backend

An alternative Flask implementation is also included in `backend-flask/`. It is maintained separately from the primary FastAPI backend in `backend/`; the existing `docker-compose.yml` continues to run FastAPI by default.

The Flask implementation includes customer registration and login, cookie-based sessions, customer enquiry history, enquiry submission, admin enquiry management, API-key-protected legacy routes, SQLite storage, validation and rate limiting.

See [backend-flask/README.md](backend-flask/README.md) for local setup, test commands, Docker instructions and security configuration.

To run its test suite from the repository root on Windows:

```powershell
cd backend-flask
python -m unittest discover -s tests -v
```

Do not commit the Flask `.env`, SQLite database, virtual environment or Python cache files. The repository ignore rules exclude these local artifacts. The Flask API is not connected to the default frontend Compose configuration; test API URLs, CORS and session-cookie behavior before switching the frontend from FastAPI.
