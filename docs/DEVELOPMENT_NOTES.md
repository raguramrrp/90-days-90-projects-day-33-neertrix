# NEERTRIX — Development Notes

## Key Design Decisions

1. **Truthful Hardware State & Preloaded Municipal Network**:
   - Databases seed RBAC roles/permissions, the initial geographic hierarchy (`India -> Tamil Nadu -> Tirunelveli -> Tirunelveli -> Palayamkottai -> Shanthi Nagar`), default operational policies, the bootstrap admin user, and the connected Shanthi Nagar topology with 30-day telemetry and household meter history.
   - Hardware commands execute only against online registered controllers (`plc_gateway`, `modbus_tcp`, `modbus_rtu`, `mqtt`) and reject commands when devices are disconnected.
2. **PostgreSQL + PostGIS and Zero-Friction Windows SQLite Support**:
   - Docker Compose provisions `postgis/postgis:16-3.4` and `eclipse-mosquitto:2`.
   - Local Windows setup defaults to SQLite (`data/neertrix.db`) with Alembic migrations (`render_as_batch=True`) and `PRAGMA foreign_keys=ON` so the full platform runs out of the box without requiring Docker or cloud services.
3. **Password Hashing**:
   - Uses standard-library `hashlib.pbkdf2_hmac("sha256", ..., 180_000)` with per-user salts and `hmac.compare_digest` for full Python 3.14 compatibility without C-extension passlib issues.
4. **Horizontal Navigation Without Sidebars**:
   - `TopNavLayout.tsx` implements the 7-item top bar matching the visual reference and uses a contextual horizontal sub-navigation strip to expose all 19 operational routes without any left sidebar.
