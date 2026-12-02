# NEERTRIX — Quickstart Guide (Windows)

## Option A: One-Click Windows Setup & Run

1. Open Command Prompt or PowerShell in `90-days-90-projects-day-33-neertrix\`.
2. Run setup (creates `.venv`, installs Python + Node dependencies, initializes `.env`, applies Alembic migrations, seeds RBAC & Shanthi Nagar geography anchor):
   ```cmd
   setup.bat
   ```
3. Launch both backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`):
   ```cmd
   run.bat
   ```
4. Open `http://localhost:5173` and sign in using the bootstrap credentials defined in `.env` (default from `.env.example`: `admin` / `Neertrix@Admin2026`).

## Option B: Manual Windows Setup

1. Copy `.env.example` to `.env`.
2. Backend:
   ```cmd
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   cd backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
3. Frontend (in a second terminal):
   ```cmd
   cd frontend
   npm install
   npm run dev
   ```

## Option C: Docker Compose (PostgreSQL + PostGIS + Mosquitto MQTT + Backend + Frontend)

```cmd
copy .env.example .env
docker compose up --build
```
