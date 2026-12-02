# NEERTRIX — Troubleshooting Guide

## Common Issues & Fixes

1. **`setup.bat` fails with "Python is not installed"**
   - Install Python 3.11+ and check **"Add Python to PATH"** during installation.

2. **`alembic upgrade head` fails with database locked or path errors**
   - Ensure `backend/migrations/env.py` can access `data/` and no other `uvicorn` process is holding an exclusive lock on `data/neertrix.db`.

3. **Frontend shows API connection error (`500` or network error)**
   - Confirm the backend is running on `http://127.0.0.1:8000` (`/health` returns `{"status":"ok"}`) and `frontend/vite.config.ts` proxies `/api` to port `8000`.

4. **Command blocked with "Controller is offline" or "disconnected"**
   - By design, NEERTRIX refuses to pretend physical operations succeed without online controller connectivity. Verify the asset's assigned controller in **Administration -> Device & IoT Registry** (`online` status) or connect an external MQTT/Modbus broker.

5. **Map tiles do not load offline**
   - Leaflet requires internet access to fetch OpenStreetMap / Esri satellite tiles. All asset markers, polygons, controls, and telemetry still function without external map tiles.
