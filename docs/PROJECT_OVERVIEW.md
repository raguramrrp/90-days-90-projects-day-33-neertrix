# NEERTRIX — Project Overview

## Problem Statement

Urban and semi-urban municipal water distribution networks often rely on manual valve rounds, unmonitored overhead tanks, reactive leak reporting, and ad-hoc scheduling. Operators lack real-time visibility into pressure drops, unaccounted-for water, pump dry-run risks, and zone-level supply equity.

## Objectives

NEERTRIX provides an end-to-end, safety-critical operational platform initially configured for **Shanthi Nagar, Palayamkottai, Tirunelveli, Tamil Nadu, India** (`Asia/Kolkata`) to:

1. Maintain a verified geospatial inventory of zones, streets, overhead tanks, pump stations, pipelines, junctions, valves, sensors, and household meters.
2. Monitor real-time telemetry and honestly surface disconnected/unavailable states without fabricating data.
3. Enforce multi-step hardware safety interlocks before operating motors or motorised valves, confirming state changes only after device feedback.
4. Automate odd/even/alternate-day distribution schedules with conflict detection and graph-based rerouting feasibility analysis.
5. Detect pressure/flow/consumption anomalies using statistical thresholds and multivariate outlier scoring, compute water balance accounting, and manage public complaints.

## Intended Users

- **System Administrators**: Platform governance, RBAC, device registry, and settings.
- **Water Operations Managers**: Network topology, tank automation rules, rerouting, and water-loss analysis.
- **Control Room Operators**: Live valve/pump control, scheduling overrides, and alert response.
- **Maintenance Technicians**: Field equipment diagnostics, maintenance lockouts, and fault resolution.
- **Complaint Officers**: Citizen complaint intake, operator assignment, and resolution tracking.
- **Read-Only Analysts**: Aggregated water accounting, analytics trends, and CSV/PDF reporting.

## Operational Boundaries

- Hardware communication adapters (`plc_gateway`, MQTT, & Modbus TCP/RTU) are modular; commands succeed only when an asset's assigned controller is `online`, and offline assets return explicit availability errors.
- Initial startup preloads the Shanthi Nagar, Palayamkottai distribution network (2 overhead tanks, 3 feeder pumps, 5 zones, 10 streets, 11 connected main-to-street pipelines, 6 valves, 10 online sensors, 10 household meters, schedules, and open operator complaints).
