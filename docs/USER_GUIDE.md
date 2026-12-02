# NEERTRIX — User Guide

## 1. Signing In

Open `http://localhost:5173` and sign in with your operator credentials (bootstrap admin credentials are configured in `.env`).

## 2. Configuring Shanthi Nagar Infrastructure

1. Navigate to **Administration -> Network & Geo Setup**.
2. Create Service Zones (e.g. Shanthi Nagar North, South, Extension), Overhead Tanks, and Valves — or import surveyed municipal GeoJSON / CSV files using the templates in `data/templates/`.
3. Register field controllers and sensors under **Administration -> Device & IoT Registry**.

## 3. Operating Tanks, Pumps, Valves & Rerouting

- **Overview / Network Map**: Click any registered asset on the Leaflet map (switch between `Network View` and `Satellite View`) to inspect live readings, pipeline connections from overhead tanks to street branches, safety interlock checks, and command previews in the right-hand panel.
- **Tank & Motor Automation**: Configure `Auto Start %` and `Auto Stop %` thresholds per tank. Manual Start/Stop/E-Stop requires passing dry-run, overflow, and restart-delay checks plus confirmation.
- **Motorised Valve Control**: Click Open, Close, or Set Opening % (for position-capable actuators). NEERTRIX runs a 15-step safety check and waits for controller acknowledgement before updating confirmed valve state.
- **Water Rerouting**: Select a Source Tank and Destination Zone to run graph feasibility analysis, preview the gradual valve sequence, and execute safely.

## 4. Schedules, Household Usage, Analytics & Complaints

- **Distribution Schedule**: Create odd-date, even-date, alternate-day, daily, or weekday supply schedules in `Asia/Kolkata` with automatic conflict prevention.
- **Household Usage & Water Loss**: View zone-aggregated usage by default; individual household meter details are restricted to authorised roles.
- **Analytics & Reports**: Switch between `7 Days`, `14 Days`, and `30 Days` windows to inspect total water consumption, average street consumption, pipeline water speed (`m/s`), pressure trends, anomaly scans, and CSV/PDF exports.
- **Complaints, Anomalies & Alerts**: Review incoming water complaints assigned to streets and zones, run statistical + outlier anomaly scans, and acknowledge/resolve alerts.
