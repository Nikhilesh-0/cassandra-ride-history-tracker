# Cassandra-Powered Ride Sharing Trip and Location History Tracker

A small web application for exploring taxi trips and their recorded GPS histories. The app stores trips and timestamped location points in Apache Cassandra and exposes query-driven API endpoints for driver history and per-trip traces.

The app uses **real GPS trajectories** from the [UCI Taxi Service Trajectory dataset](https://archive.ics.uci.edu/dataset/339/taxi%2B), collected in Porto, Portugal. Dataset rows represent completed taxi trips; the `POLYLINE` field contains longitude/latitude pairs at 15-second intervals. Taxi IDs are anonymized dataset identifiers. UCI lists the dataset under **CC BY 4.0**; cite the dataset and its creators in reports and presentations.

## Features

- Browse taxi IDs and a selected taxi's trip history.
- View the recorded GPS path for a trip on an interactive map.
- Store trips by taxi and month, and GPS points by trip, using Cassandra partition keys designed for those queries.
- Load a bounded part of the original UCI dataset to fit a free database tier.
- Run locally with Docker Compose, or deploy the combined web app and API as one small service.

## Quick start: local Cassandra

Requirements: Docker Desktop (or Docker Engine with Compose) and Python 3.12+.

1. Start Cassandra and the web app:

   ```sh
   docker compose up --build -d
   ```

2. Download `train.csv.zip` from the UCI dataset page and place it in `data/train.csv.zip`. Do not commit the source file to GitHub.

3. Install the Python dependencies in a local virtual environment, then import a small sample:

   ```sh
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   python -m app.load_data data/train.csv.zip --max-trips 2000
   ```

   The loader reads the CSV sequentially and stops after the chosen number of valid trips. `--max-trips` can be lowered to reduce the amount stored. It does not modify coordinates; point timestamps are assigned at 15-second intervals as specified by UCI.

4. Open `http://localhost:8000`.

The first Cassandra startup can take a few minutes. If the app starts before Cassandra is ready, refresh after the database health check passes. Local Cassandra data persists in the `cassandra_data` Docker volume.

## Free-tier cloud setup

The simplest no-cost public demo is one small API service (it serves the frontend too) plus a free Cassandra-compatible Astra DB database. Astra credentials and its secure-connect bundle are secrets: keep them in the host's secret settings and out of GitHub.

1. Create an Astra DB Serverless database and keyspace. Download its secure-connect bundle and create an application token.
2. Set these API environment variables:
   - `CASSANDRA_BUNDLE`: path to the secure-connect bundle available to the API service (for Render secret files, use `/etc/secrets/secure-connect.zip`).
   - `ASTRA_DB_TOKEN`: an Astra application token.
   - `CASSANDRA_KEYSPACE`: the keyspace created in Astra.
3. Deploy this repository as a Docker web service. The Dockerfile listens on the host-provided `PORT` value.
4. The API or importer creates the tables on first connection. Run the importer locally with the same Astra environment variables and your downloaded UCI file.
5. A free web service may sleep when idle; the first request after inactivity can take around a minute. Its local filesystem is temporary, so upload the bundle through the host's secret-file facility. Astra free databases can hibernate after 48 hours of inactivity and are scheduled for deletion after 30 days unless resumed; keep an exported copy of the source data so it can be reloaded.

Cloud provider free tiers and Astra limits can change. Confirm the current quotas before loading data. The importer defaults to 2,000 trips; for a new hosted database, start with `--max-trips 500`, check stored size and request usage, then load more if there is room. The importer can be rerun with a larger cap; Cassandra upserts rows by primary key.

## Data model

| Table | Partition key | Supports |
| --- | --- | --- |
| `trips_by_driver_month` | `(driver_id, month_bucket)` | A taxi's trip history within a month |
| `locations_by_trip` | `trip_id` | Ordered GPS points for one trip |
| `driver_catalog` | `bucket` | A bounded list of available taxi IDs without a Cassandra table scan |
| `project_metadata` | `metadata_key` | Loaded trip/point counts and data provenance |

Each location record contains the original longitude and latitude from UCI, the trip ID, point index, and a timestamp derived from the documented 15-second interval. Some source trips are flagged as having missing GPS data; the interface surfaces that flag.

## API

- `GET /api/health`
- `GET /api/metadata`
- `GET /api/drivers`
- `GET /api/drivers/{driver_id}/trips`
- `GET /api/trips/{trip_id}/locations`
- `GET /docs` for interactive API documentation

## Attribution

Moreira-Matias, L., Ferreira, M., Mendes-Moreira, J., et al. *Taxi Service Trajectory - Prediction Challenge, ECML PKDD 2015*. UCI Machine Learning Repository. [https://doi.org/10.24432/C55W25](https://doi.org/10.24432/C55W25). Licensed under CC BY 4.0.
