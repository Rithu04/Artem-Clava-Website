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

   git clone https://github.com/Rithu04/Artem-Clava-Website.git
   cd Artem-Clava-Website

3. Create your own backend environment file:

   Copy-Item backend\.env.example backend\.env

4. Open backend/.env and replace the example values. Use a long random ARTEM_API_KEY and a unique ADMIN_PASSWORD with at least 12 characters. Keep this file private; it is excluded from Git.
5. Create the local SQLite database file:

   New-Item -ItemType File -Path backend\artem_clava.db -Force

6. Build and start the containers:

   docker compose up --build -d

7. Open the website and API documentation:

   - Website: http://localhost:8080
   - Backend API docs: http://localhost:8001/docs

To stop the containers, run docker compose down. Your local database file remains in backend/.

## Security notes

- Never commit backend/.env, database files, passwords, or API keys.
- COOKIE_SECURE=false is intended only for local HTTP testing. Configure HTTPS and secure cookies before production deployment.
- Replace all example environment values before running the application.

## Repository layout

- frontend/ — website pages, styles, scripts, images, and Nginx configuration
- backend/ — FastAPI application, requirements, and Dockerfile
- docker-compose.yml — local multi-container setup
- .gitignore — excludes secrets, databases, caches, and local dependencies
