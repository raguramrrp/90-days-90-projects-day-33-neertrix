@echo off
setlocal
echo ============================================================
echo   NEERTRIX - Automated Test and Quality Suite
echo ============================================================

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run setup.bat first.
    exit /b 1
)

echo [1/4] Running Ruff lint checks...
pushd backend
..\.venv\Scripts\python.exe -m ruff check app
if %errorlevel% neq 0 (
    popd
    echo [FAIL] Ruff lint failed.
    exit /b 1
)

echo [2/4] Running Pytest backend and integration suite...
..\.venv\Scripts\python.exe -m pytest -v
if %errorlevel% neq 0 (
    popd
    echo [FAIL] Backend pytest suite failed.
    exit /b 1
)
popd

echo [3/4] Running TypeScript type check and production Vite build check...
pushd frontend
call npm run lint
if %errorlevel% neq 0 (
    popd
    echo [FAIL] Frontend TypeScript check failed.
    exit /b 1
)

echo [4/4] Running Frontend Vitest suite...
call npm test
if %errorlevel% neq 0 (
    popd
    echo [FAIL] Frontend tests failed.
    exit /b 1
)
popd

echo.
echo [PASS] All NEERTRIX backend, integration, lint, and frontend checks passed!
endlocal
