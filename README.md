# NEERTRIX — Intelligent Water Distribution, Automation & Network Control Platform

> **90 Days – 90 Projects Challenge (Day 33)** · Initial Operational Deployment: **Shanthi Nagar, Palayamkottai, Tirunelveli, Tamil Nadu, India** (`Asia/Kolkata`)

NEERTRIX is a full-stack, safety-critical municipal water distribution monitoring, automation, and network control platform built with **React, TypeScript, Tailwind CSS, Leaflet, Plotly, FastAPI, SQLAlchemy, Alembic, PostgreSQL/PostGIS, Scikit-learn, MQTT, and Modbus TCP/RTU**.

---

## 1. Problem Statement & Motivation

Municipal water distribution networks often suffer from unmonitored overhead tanks, manual valve operation delays, undetected pipeline pressure drops, inequitable zone schedules, and unaccounted-for water losses. NEERTRIX unifies geospatial network topology, hardware-confirmed valve and pump automation, graph-based water rerouting, odd/even `Asia/Kolkata` scheduling, data-driven anomaly detection, and citizen complaint workflows into one auditable control platform.

## 2. Objectives & Intended Users

- **System Administrators**: RBAC governance, network GIS setup, device registry, and system policy control.
- **Water Operations Managers**: Tank fill automation rules, water rerouting plans, water balance accounting, and anomaly review.
- **Control Room Operators**: Safe remote valve/pump execution with mandatory safety interlocks and command confirmation.
- **Maintenance Technicians**: Equipment health monitoring, maintenance safety lockouts, and fault diagnostics.
- **Complaint Officers**: Public water complaint review, asset linking, operator assignment, and resolution tracking.
- **Read-Only Analysts**: Aggregated zone usage, water loss metrics, trends, and CSV/PDF reporting (with household PII protected).

## 3. Key Features

- **Connected Municipal Network & Telemetry Integrity**: Preloaded Shanthi Nagar, Palayamkottai distribution network (2 overhead tanks, 3 feeder pumps, 5 zones, 10 streets, 11 connected main-to-street pipelines, 6 valves, 10 online sensors, 10 household meters with 30-day history); offline controllers honestly show `DISCONNECTED` and reject physical commands.
- **Map-Centred Horizontal Operational UI**: Clean 7-item top horizontal navigation bar (`Overview`, `Network Map`, `Distribution Schedule`, `Household Usage`, `Complaints`, `Analytics`, `Administration`) with contextual horizontal sub-tabs across operational routes (zero left sidebars).
- **Interactive Leaflet Network Map**: Network (OpenStreetMap) and Satellite (Esri World Imagery) views centered on **Shanthi Nagar, Palayamkottai**, showing connected main trunks and street branches, layer toggles, search, status filters, and click-to-inspect asset controls.
- **Tank & Motor Safety Automation**: Configurable per-tank auto-fill thresholds, capacity/volume tracking, overflow guard, dry-run protection, restart delay, minimum/maximum runtime limits, and emergency stop.
- **Motorised Valve Control (15-Step Safety Interlocks)**: Connectivity checks, position-control capability checks, downstream pressure limit verification, active-zone isolation warnings, command preview, operator confirmation modal, and feedback-only state updates.
- **Graph-Based Water Rerouting**: BFS network topology analysis, bottleneck capacity checks, gradual valve staging (`50% -> 100%`), and safe route restoration.
- **Automatic Distribution Scheduling (`Asia/Kolkata`)**: Daily, alternate-day, odd-date, even-date, weekday, and custom-range schedules with overlap/route conflict prevention and festival/maintenance exceptions.
- **Water Balance & Anomaly Intelligence**: Consistent Liters/Kiloliters accounting with missing-sensor uncertainty tracking; statistical Z-score + Scikit-learn `IsolationForest` outlier detection with explainable evidence; ReportLab PDF & CSV exports.
- **Modular IoT & Industrial Gateways**: Configurable `paho-mqtt` telemetry/command channels and `pymodbus` TCP/RTU register adapters with environment-based credentials and immutable `audit_logs`.

## 4. Screenshots

| Overview Dashboard | Network Map & Pipeline Connections |
|---|---|
| ![NEERTRIX Overview](docs/screenshots/01_overview.png) | ![NEERTRIX Network Map](docs/screenshots/02_network_map.png) |

| Valve Control & Command Console | Water Analytics & Reports |
|---|---|
| ![NEERTRIX Valve Control](docs/screenshots/03_valve_control.png) | ![NEERTRIX Analytics](docs/screenshots/04_analytics.png) |

## 5. Architecture Overview

```mermaid
flowchart LR
    FE["React + TypeScript + Vite<br/>(Leaflet, Plotly, Tailwind)"] -->|REST + JWT| BE["FastAPI Backend (/api/v1)"]
    BE --> RBAC["6-Role RBAC & Immutable Audit Log"]
    BE --> AUTO["Tank/Pump, Valve 15-Step, Rerouting, IST Scheduler"]
    BE --> AI["Pandas/NumPy Water Balance & Scikit-learn Anomaly Scan"]
    BE --> CMD["Stateful Command Service (Idempotent + Timeout Sweep)"]
    CMD --> MQTT["MQTT Gateway (paho-mqtt)"]
    CMD --> MODBUS["Modbus TCP/RTU Adapter (pymodbus)"]
    CMD --> PLC["Field PLC Gateway"]
    BE --> DB[("PostgreSQL + PostGIS / SQLite<br/>34 Tables via Alembic")]
```

Detailed documentation is available in:
- [docs/PROJECT_OVERVIEW.md](docs/PROJECT_OVERVIEW.md)
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
- [docs/DEVICE_INTEGRATION.md](docs/DEVICE_INTEGRATION.md)
- [docs/SAFETY_AND_LIMITATIONS.md](docs/SAFETY_AND_LIMITATIONS.md)
- [docs/DEVELOPMENT_NOTES.md](docs/DEVELOPMENT_NOTES.md)
- [docs/TESTING.md](docs/TESTING.md)
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## 6. Technology Stack

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Leaflet, Plotly (`plotly.js-dist-min`), Lucide Icons
- **Backend**: Python 3.14, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, APScheduler, ReportLab
- **Data & Anomaly Detection**: Pandas, NumPy, Scikit-learn (`IsolationForest`)
- **Database**: PostgreSQL + PostGIS (Docker Compose) / SQLite (zero-friction local Windows default)
- **IoT / Industrial**: `paho-mqtt`, `pymodbus` (TCP & RTU)
- **Testing & Linting**: Pytest, Ruff, Vitest, React Testing Library, TypeScript (`tsc`)

## 7. Project Directory Structure

```text
90-days-90-projects-day-33-neertrix/
├── backend/
│   ├── app/
│   │   ├── analytics/       # Anomaly detection, water balance, CSV/PDF reports
│   │   ├── api/             # Versioned /api/v1 endpoints
│   │   ├── automation/      # Tank/motor, valve safety, rerouting, IST scheduling, APScheduler
│   │   ├── core/            # Settings, Asia/Kolkata helpers, logging, exceptions
│   │   ├── database/        # Engine, session, clean seed
│   │   ├── devices/         # MQTT gateway, Modbus adapter, PLC adapter, command engine
│   │   ├── models/          # 34 SQLAlchemy tables
│   │   ├── schemas/         # Pydantic v2 request/response schemas
│   │   ├── security/        # PBKDF2-HMAC-SHA256 + JWT + RBAC
│   │   ├── services/        # Audit & notification services
│   │   └── tests/           # Pytest unit & E2E workflow suite
│   ├── migrations/          # Alembic configuration & initial schema migration
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # TopNavLayout, NeertrixLogo, NetworkMapCanvas, AssetControlPanel, modals
│   │   ├── hooks/           # Auth context & permissions
│   │   ├── pages/           # Operational & administration pages
│   │   ├── services/        # Typed API client
│   │   └── __tests__/       # Vitest + React Testing Library suite
│   └── package.json
├── data/
│   ├── README.md
│   └── templates/           # GeoJSON & CSV schemas for municipal imports
├── docs/                    # Architecture, Device Integration, Safety, User Guide, Testing, Screenshots
├── infrastructure/          # Dockerfiles, Mosquitto config, PostGIS init SQL
├── docker-compose.yml
├── .env.example
├── setup.bat
├── run.bat
├── test.bat
├── QUICKSTART.md
└── LICENSE
```

## 8. Prerequisites

- **Windows 10/11**
- **Python 3.11+** (verified on Python 3.14.7)
- **Node.js 20+** and **npm** (verified on Node v24.19.0 / npm 11.17.0)
- Optional: **Docker Desktop** (for PostgreSQL + PostGIS + Eclipse Mosquitto stack)

## 9. Step-by-Step Windows Installation & Quick Start

1. Run setup (creates `.venv`, installs Python and Node packages, creates `.env`, runs `alembic upgrade head`, seeds RBAC roles and Shanthi Nagar geography):
   ```cmd
   setup.bat
   ```
2. Launch backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`):
   ```cmd
   run.bat
   ```
3. Or start the containerized PostGIS + Mosquitto + FastAPI + Vite stack:
   ```cmd
   copy .env.example .env
   docker compose up --build
   ```

See [QUICKSTART.md](QUICKSTART.md) for manual terminal startup commands.

## 10. Environment Variables (`.env.example`)

Copy `.env.example` to `.env` (handled automatically by `setup.bat` without overwriting existing `.env` files). Key variables:

- `DATABASE_URL` — Defaults to `sqlite:///./data/neertrix.db` locally; set `postgresql+psycopg://neertrix:neertrix_change_me@localhost:5432/neertrix` for PostgreSQL/PostGIS.
- `JWT_SECRET_KEY` — Signing key for operator sessions (replace with a strong secret in production).
- `ADMIN_USERNAME` / `ADMIN_PASSWORD` — Initial bootstrap administrator credentials (default `admin` / `Neertrix@Admin2026`).
- `MQTT_ENABLED`, `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD`, `MQTT_TLS_ENABLED` — Optional MQTT broker connection.
- `MODBUS_ENABLED`, `MODBUS_TIMEOUT_SECONDS` — Optional Modbus TCP/RTU industrial gateway.

## 11. Dataset & Verified Infrastructure Setup

Initial deployment seeds the Shanthi Nagar, Palayamkottai distribution network topology and 30-day operational telemetry locally via Alembic migrations and `backend/app/database/seed.py`. Operators can import additional municipal GIS survey records via **Administration -> Network & Geo Setup** using the templates in [data/templates/](data/templates/) (OpenStreetMap / Esri tiles are loaded client-side for basemap context only).

## 12. Example Usage

1. Register a zone, tank, pipeline, and valve via `POST /api/v1/geography/zones`, `POST /api/v1/tanks`, `POST /api/v1/pipelines`, `POST /api/v1/valves` (or GeoJSON/CSV upload).
2. Preview a valve command (`confirm=false`):
   `POST /api/v1/commands/valves/1/operate` -> returns safety interlock checklist & command preview.
3. Confirm execution (`confirm=true`):
   `POST /api/v1/commands/valves/1/operate` -> returns `{ "command_uid": "CMD-...", "state": "confirmed" | "sent" | "failed" }` (never falsely confirmed if controller is disconnected).

## 13. Testing Instructions & Automated Verification

Run the full automated suite via:
```cmd
test.bat
```

Suites executed:
- **Backend Ruff Lint (`ruff check app`)**
- **Backend & E2E Integration (`pytest -v`)**
- **Frontend TypeScript Check (`tsc --noEmit`) & Production Build (`vite build`)**
- **Frontend Tests (`vitest run`)**

## 14. Known Limitations

- Software interlocks supplement and do not replace physical electrical relays, float switches, or mechanical pressure relief valves.
- Unsupervised anomaly scores provide operator evidence only; no predictive accuracy metrics are claimed without field-labelled ground-truth data.
- Live external MQTT/Modbus broker hardware integration requires physical PLC endpoints; local control flows are verified via `plc_gateway` controllers and automated unit/integration tests.

## 15. Security & Privacy Considerations

- Individual household meter readings and protected identifiers are restricted via `household.detail.read` permission; unauthorized roles see zone-level aggregates only.
- Device credentials are loaded strictly from `.env` and sanitized before API serialization.
- `audit_logs` are append-only; no endpoint exposes edit or delete operations on audit history.

## 16. Future Enhancements

- Dedicated worker process for scheduled valve automation and MQTT subscription scaling across multi-ward tirunelveli zones.
- Citizen self-service complaint portal with OTP verification and live ward status feed.
- Labelled field-leak validation dataset to benchmark supervised anomaly models.

## 17. Learning Outcomes & Technical Skills

**Skills & Keywords**: FastAPI, React, TypeScript, Tailwind CSS, SQLAlchemy 2, Alembic, PostgreSQL/PostGIS, Leaflet GIS, Plotly, Scikit-learn, Pandas, NumPy, MQTT, Modbus TCP/RTU, RBAC, Safety-Critical State Machines, Pytest, Vitest, Docker Compose.

## 18. License

Licensed under the [MIT License](LICENSE).
