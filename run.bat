@echo off
setlocal
echo ============================================================
echo   NEERTRIX - Starting Backend and Frontend Servers
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run setup.bat first.
    exit /b 1
)
if not exist "frontend\node_modules" (
    echo [ERROR] Frontend dependencies missing. Run setup.bat first.
    exit /b 1
)
if not exist ".env" (
    if exist ".env.example" copy .env.example .env >nul
)

echo [1/2] Starting FastAPI Backend on http://127.0.0.1:8000 (OpenAPI: /docs)...
start "NEERTRIX Backend" cmd /k "cd /d "%~dp0backend" && "%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Starting React Vite Frontend on http://localhost:5173 ...
start "NEERTRIX Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo NEERTRIX is launching in two terminal windows:
echo   Frontend UI : http://localhost:5173
echo   Backend API : http://127.0.0.1:8000/docs
echo.
echo Default bootstrap administrator username is configured in .env (ADMIN_USERNAME / ADMIN_PASSWORD).
endlocal
