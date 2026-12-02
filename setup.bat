@echo off
setlocal enabledelayedexpansion
echo ============================================================
echo   NEERTRIX - Water Distribution Control Platform Setup
echo ============================================================

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not on PATH. Install Python 3.11+ and retry.
    exit /b 1
)

where node >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Node.js is not installed or not on PATH. Install Node.js 20+ and retry.
    exit /b 1
)

python --version
node --version

if not exist ".venv" (
    echo [1/5] Creating Python virtual environment .venv...
    python -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create .venv.
        exit /b 1
    )
) else (
    echo [1/5] Reusing existing .venv.
)

echo [2/5] Installing backend Python dependencies...
.\.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Backend dependency installation failed.
    exit /b 1
)

echo [3/5] Installing frontend Node dependencies...
pushd frontend
call npm install
if %errorlevel% neq 0 (
    popd
    echo [ERROR] Frontend npm install failed.
    exit /b 1
)
popd

if not exist ".env" (
    if exist ".env.example" (
        echo [4/5] Creating .env from .env.example...
        copy .env.example .env >nul
    )
) else (
    echo [4/5] Existing .env preserved.
)

if not exist "data\uploads" mkdir data\uploads
if not exist "data\exports" mkdir data\exports

echo [5/5] Applying Alembic database migrations and seeding foundational metadata...
pushd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
if %errorlevel% neq 0 (
    popd
    echo [ERROR] Database migration failed. Check DATABASE_URL in .env.
    exit /b 1
)
..\.venv\Scripts\python.exe -c "from app.database.session import SessionLocal; from app.database.seed import seed_initial_metadata; db = SessionLocal(); seed_initial_metadata(db); db.close(); print('Database ready (Shanthi Nagar, Palayamkottai initialized cleanly).')"
if %errorlevel% neq 0 (
    popd
    echo [ERROR] Initial seed failed.
    exit /b 1
)
popd

echo.
echo [SUCCESS] NEERTRIX setup complete! Run run.bat to start backend and frontend.
endlocal
