# NEERTRIX — Safety Rules & Operational Limitations

## Safety Architecture

1. **No False Confirmations**: Issuing an API request never marks a pump or valve as confirmed. State updates occur only after receiving explicit controller feedback (`confirmed_feedback`).
2. **Pre-Operation Interlocks**:
   - **Pumps**: Connectivity verified, maintenance lockout clear, no motor fault, tank level sensor online, overflow protection (`level < max_safe_pct`), dry-run protection, restart delay elapsed, and minimum runtime guard (bypassed only by explicit Emergency Stop).
   - **Motorised Valves**: Manual valves rejected, lockout checked, position percentage blocked unless `supports_position_control=true`, downstream pipeline max pressure checked, active zone isolation risk flagged, and operator confirmation required.
3. **Controlled Rerouting**: Graph traversal checks source capacity, segment max flow/pressure, valve connectivity, and stages gradual valve transitions (`50% -> 100%`) where supported to minimize water hammer.
4. **Immutable Audit Trail**: All commands, rejections, timeouts, schedule edits, and setting changes append immutable `audit_logs` rows.

## Known Limitations

- **Physical Interlocks Required**: Software dry-run, overflow, and pressure guards do not substitute for hardware float switches, pressure relief valves, or electrical motor starters.
- **Incomplete Telemetry**: Water balance and anomaly scans depend on calibrated, online sensors. Missing meters or offline sensors are explicitly reported as incomplete data rather than confirmed physical leaks.
- **No Fabricated Accuracy Claims**: Unsupervised anomaly scoring provides statistical and multivariate outlier evidence; no labelled accuracy percentage is claimed without a verified field-labelled ground-truth dataset.
- **Local Single-Node Scheduler**: `APScheduler` runs inside the backend process; multi-worker production deployments should isolate the scheduler into a dedicated worker process.
