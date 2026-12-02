# Data Templates & Storage Directory

NEERTRIX does **not** prepopulate the production database with fabricated municipal pipelines, tank readings, households, or complaints.

## Directory Contents

- `templates/` — Empty / schema-reference templates for importing verified municipal infrastructure data via **Administration -> Network & Geo Setup** (`POST /api/v1/geography/import/geojson` and `POST /api/v1/geography/import/csv`).
- `uploads/` — Runtime folder for complaint photo attachments (gitignored).
- `exports/` — Runtime folder for generated CSV/PDF reports (gitignored).
- `neertrix.db` — Local SQLite database created during Windows setup (gitignored).

## Template Formats

1. `infrastructure_assets_template.csv`:
   Columns: `asset_type,code,name,latitude,longitude,capacity_liters,valve_type`
   Supported `asset_type` values: `tank`, `valve`, `junction`.
2. `shanthi_nagar_zones_template.geojson`:
   Standard GeoJSON `FeatureCollection` using `properties.asset_type` (`zone`, `tank`, `valve`, `junction`, `pipeline`) and WGS84 `[longitude, latitude]` coordinates.
3. `household_meters_template.csv`:
   Reference schema for bulk onboarding verified household meter records.

## Data Integrity Policy

Only verified municipal survey data or authorized operator entries should be imported into production. Local deployments ship with the Shanthi Nagar, Palayamkottai topology and 30-day operational dataset initialized automatically via Alembic and the database seed module.
