# NEERTRIX — System Architecture

## High-Level Architecture

```mermaid
flowchart LR
    UI["React + TypeScript + Vite UI<br/>(Leaflet Map, Plotly, Tailwind)"] -->|REST / JWT| API["FastAPI Backend<br/>(/api/v1)"]
    API --> AUTH["RBAC & Audit Engine"]
    API --> AUTO["Automation & Safety<br/>(Tank/Motor, Valve 15-step, Rerouting, IST Scheduler)"]
    API --> AI["Analytics & Anomaly Service<br/>(Pandas, NumPy, Scikit-learn, ReportLab)"]
    API --> CMD["Stateful Command Service<br/>(Pending -> Sent -> Ack -> Confirmed/Failed/Timeout)"]
    CMD --> MQTT["MQTT Gateway (paho-mqtt)"]
    CMD --> MODBUS["Modbus TCP/RTU Adapter (pymodbus)"]
    CMD --> PLC["Local Field PLC Gateway"]
    API --> DB[("PostgreSQL + PostGIS / SQLite<br/>34 Relational Tables + Alembic")]
    SCHED["APScheduler (Asia/Kolkata)"] --> CMD
```

## Core Subsystems

- **Frontend (`frontend/src/`)**: Single horizontal top-navigation layout across operational views, Leaflet Network/Satellite basemap centered on Shanthi Nagar (`8.7205° N, 77.7440° E`), Plotly analytical charts, and role-aware controls.
- **Backend API (`backend/app/api/`)**: Versioned `/api/v1` FastAPI routers with Pydantic v2 request validation, centralised structured error handling, and RBAC permission guards.
- **Database (`backend/app/models/`, `backend/migrations/`)**: 34 SQLAlchemy tables managed via Alembic migrations, supporting PostgreSQL+PostGIS via Docker Compose and SQLite for zero-friction local Windows development.
- **Command Lifecycle (`backend/app/devices/command_service.py`)**: Enforces idempotency keys, conflicting-command rejection, configurable timeouts, and feedback-only state confirmation.
- **Intelligence (`backend/app/analytics/`)**: Statistical Z-score/rate-of-change rules + Scikit-learn `IsolationForest`, consistent water balance accounting with missing-sensor uncertainty tracking, and CSV/PDF exports.
