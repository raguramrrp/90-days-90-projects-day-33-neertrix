# NEERTRIX — Testing Documentation

## Automated Test Suites

Run everything at once on Windows with `test.bat`, or run individual suites manually:

### 1. Backend Linting (`ruff`)
```cmd
cd backend
..\.venv\Scripts\python.exe -m ruff check app
```

### 2. Backend & End-to-End Integration Tests (`pytest`)
```cmd
cd backend
..\.venv\Scripts\python.exe -m pytest -v
```
Covers:
- Preloaded Shanthi Nagar operational overview and multi-window analytics verification (`7/14/30` days, `Asia/Kolkata`)
- RBAC enforcement and household PII privacy masking
- Tank capacity calculations, automatic fill rules, overflow protection, and disconnected pump blocking
- Valve 15-step safety checks, manual valve rejection, idempotency duplicate command rejection, command timeout sweeps, and graph-based rerouting execution
- Odd/even date scheduling (`Asia/Kolkata`) and overlapping schedule conflict detection
- Household reading ingestion, zone aggregation, water balance uncertainty tracking, anomaly detection scan, complaint review workflow, and CSV/PDF export generation

### 3. Frontend Type Check, Build & Unit/Workflow Tests
```cmd
cd frontend
npm run lint
npm run build
npm test
```
Covers:
- Unauthenticated redirect to Login
- Honest `DISCONNECTED` / `Unavailable` empty Overview rendering
- Valve operation confirmation modal workflow
- Role restriction enforcement on User Administration
