# Cassandra-Powered Ride Sharing Trip and Location History Tracker

A query-driven trip-history application backed by Apache Cassandra. It lets a viewer choose a taxi, browse its trips, and inspect the recorded GPS points for a trip on a map.

## What the application demonstrates

- Ingesting trip rows and GPS trajectories from a public dataset.
- Modeling Cassandra tables around the reads the application needs.
- Retrieving one taxi's trips by taxi ID and month.
- Retrieving the ordered location history for one trip.
- Serving the API and web interface from one small FastAPI service.

The location points shown are the source dataset's recorded GPS coordinates. The application does not generate or interpolate route points.

## Dataset

The project uses the [UCI Taxi Service Trajectory dataset](https://archive.ics.uci.edu/dataset/339/taxi%2B), the ECML PKDD 2015 prediction challenge dataset. It describes taxi trips in Porto, Portugal. Each complete trip has a taxi identifier, trip start timestamp, trip ID, and a `POLYLINE` containing longitude/latitude pairs at 15-second intervals. Some rows are marked as having missing GPS data.

UCI lists the dataset under the [Creative Commons Attribution 4.0 International license](https://creativecommons.org/licenses/by/4.0/). Cite the dataset and its creators in course work:

> Moreira-Matias, L., Ferreira, M., Mendes-Moreira, J., et al. *Taxi Service Trajectory - Prediction Challenge, ECML PKDD 2015*. UCI Machine Learning Repository. [https://doi.org/10.24432/C55W25](https://doi.org/10.24432/C55W25).

This is historical Porto taxi data, not a live ride-sharing feed or data from an Indian ride-hailing service. Taxi IDs are dataset identifiers, not names of real drivers or passengers. The sample importer is bounded so the project can fit a small free database tier. The raw download is not included in this repository.

## Architecture

```mermaid
flowchart LR
  U[Browser] -->|HTML, CSS, JavaScript| A[FastAPI application]
  U -->|Trip-history API requests| A
  A -->|CQL reads and writes| C[(Apache Cassandra)]
  I[UCI CSV ZIP] -->|bounded import| L[Python data loader]
  L -->|CQL inserts| C
  U -->|map tiles| O[OpenStreetMap]
```

The frontend uses Leaflet for the map. FastAPI serves both the static interface and the API. Cassandra is the source of truth for trip history and GPS points.

## Cassandra query model

The schema is designed for the application's access patterns instead of ad hoc table scans:

| Table | Partition key | Read pattern |
| --- | --- | --- |
| `trips_by_driver_month` | `(driver_id, month_bucket)` | List a taxi's trips for a month, newest first |
| `locations_by_trip` | `trip_id` | Read one trip's ordered GPS points |
| `driver_catalog` | `bucket` | Populate the taxi selector using a fixed set of catalog partitions |
| `project_metadata` | `metadata_key` | Read dataset provenance and loaded record counts |

A location row stores the trip ID, timestamp, point index, longitude, and latitude. Point timestamps are derived from the UCI trip start time and the documented 15-second sample interval. The original coordinates are preserved.

## Run locally

Requirements: Docker Desktop (or Docker Engine with Compose), Python 3.12+, and enough free disk space for the UCI archive.

1. Start the web application and a local, single-node Cassandra database:

   ```sh
   docker compose up --build -d
   ```

   The first Cassandra startup can take a few minutes.

2. Download `train.csv.zip` from the [UCI dataset page](https://archive.ics.uci.edu/dataset/339/taxi%2B). Create a `data` folder in the project if it does not exist, and place the file at `data/train.csv.zip`. The archive is large (about 509 MB). Do not commit it to GitHub.

3. In a second terminal, create a Python environment and import a small sample:

   ```sh
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   python -m app.load_data data/train.csv.zip --max-trips 500
   ```

   The loader streams the CSV and stops after the requested number of complete trips. The default is 2,000; start with 500 when using a free hosted database. Re-running the loader is safe for existing primary keys because Cassandra writes are upserts.

4. Open [http://localhost:8000](http://localhost:8000). Check [the health endpoint](http://localhost:8000/api/health), [dataset counts](http://localhost:8000/api/metadata), and [interactive API documentation](http://localhost:8000/docs).

5. Choose a taxi, then a trip. The trip list shows its start time, GPS point count, source missing-data flag when present, and call type. The map shows the recorded route, a marker for every GPS sample, and start and destination markers. Click a GPS sample to inspect its sequence number, timestamp, latitude, and longitude.

Stop the services with `docker compose down`. The Cassandra volume persists between starts. Use `docker compose down -v` only if you intentionally want to delete the local database volume.

## API

- `GET /api/health` — database connectivity.
- `GET /api/metadata` — dataset name and loaded trip/location counts.
- `GET /api/drivers` — taxi IDs available in the imported sample.
- `GET /api/drivers/{driver_id}/trips` — trips for one taxi.
- `GET /api/trips/{trip_id}/locations` — ordered GPS history for one trip.
- `GET /docs` — interactive API documentation.

## Free-tier deployment

The deployed stack uses a Render Docker web service for the app and Astra DB Serverless for Cassandra-compatible storage. Free tiers can sleep, hibernate, change quotas, or remove inactive resources; this is suitable for a course demo, not production availability.

1. Create an Astra DB Serverless database and a keyspace. Create an application token and download the secure-connect bundle.
2. In Render, connect this GitHub repository as a Docker web service. Render uses the repository's `Dockerfile` and provides the `PORT` environment variable.
3. Add these Render environment variables:
   - `ASTRA_DB_TOKEN`: the Astra application token.
   - `CASSANDRA_KEYSPACE`: the Astra keyspace name.
   - `ASTRA_BUNDLE_B64`: the base64-encoded contents of the Astra secure-connect bundle. Keep this and the token in Render's secret environment settings, never in source control.
4. The container decodes the bundle at startup. The application creates the required tables when it connects to Cassandra.
5. Import the data from your own computer, using the same Astra database settings and the downloaded UCI archive. For the local importer, set `CASSANDRA_BUNDLE` to the path of the bundle ZIP, set `ASTRA_DB_TOKEN`, and set `CASSANDRA_KEYSPACE`, then run the loader command above.
6. Open the public Render URL. The first visit after an idle period may take longer while the free web service wakes up.

Do not paste credentials into the README, commit the bundle, or put the original dataset archive in GitHub. Confirm current free-tier limits in the provider dashboards before loading data.

## Limitations and scope

- The demo shows historical trips from one city and one public taxi dataset.
- It is a history viewer, not a dispatch, booking, payment, authentication, or real-time tracking system.
- The importer loads only a bounded sample by default; dashboard totals describe the loaded sample, not the full UCI dataset.
- Routes with missing source points can have gaps. The app indicates when UCI flags a trip as incomplete.
- Map tiles and frontend libraries are loaded from their public services, so an internet connection is needed to render the map.

## Repository contents

- `app/main.py` — FastAPI routes and static application serving.
- `app/db.py` — Cassandra connection and table definitions.
- `app/load_data.py` — bounded, streaming UCI CSV importer.
- `web/` — frontend, map, and styles.
- `docker-compose.yml` and `Dockerfile` — local and hosted containers.
- `cql/astra_schema.cql` — equivalent table definitions for Astra's CQL console.
