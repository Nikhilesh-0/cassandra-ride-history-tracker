from datetime import datetime
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .db import db

BASE_DIR = Path(__file__).resolve().parent.parent
MONTHS = [(year, month) for year in (2013, 2014) for month in range(1, 13)
          if (year, month) >= (2013, 7) and (year, month) <= (2014, 6)]

app = FastAPI(title="Ride History Tracker", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "web"), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(BASE_DIR / "web" / "index.html")


@app.get("/api/health")
def health():
    try:
        session = db.session()
        session.execute("SELECT release_version FROM system.local").one()
        return {"status": "ok", "database": "connected"}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}")


@app.get("/api/metadata")
def metadata():
    try:
        session = db.session()
        values = {}
        for key in ("dataset", "loaded_trips", "loaded_points"):
            row = session.execute(
                "SELECT metadata_value FROM project_metadata WHERE metadata_key = %s", (key,)
            ).one()
            if row:
                values[key] = row.metadata_value
        return {
            "dataset": values.get("dataset", "UCI Taxi Service Trajectory (Porto, 2013–2014)"),
            "loaded_trips": int(values.get("loaded_trips", "0")),
            "loaded_points": int(values.get("loaded_points", "0")),
        }
    except Exception:
        return {"dataset": "UCI Taxi Service Trajectory (Porto, 2013–2014)", "loaded_trips": 0, "loaded_points": 0}


@app.get("/api/drivers")
def drivers(limit: int = Query(100, ge=1, le=300)):
    try:
        session = db.session()
        found = set()
        # A small, fixed number of catalog partitions; no table scan or secondary index.
        for bucket in range(16):
            rows = session.execute("SELECT driver_id FROM driver_catalog WHERE bucket = %s LIMIT %s", (bucket, limit))
            found.update(row.driver_id for row in rows)
        return {"drivers": sorted(found)[:limit]}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load drivers: {exc}")


@app.get("/api/drivers/{driver_id}/trips")
def trips(driver_id: str):
    try:
        session = db.session()
        result = []
        for year, month in MONTHS:
            bucket = f"{year:04d}-{month:02d}"
            rows = session.execute(
                "SELECT trip_id, started_at, point_count, missing_data, call_type "
                "FROM trips_by_driver_month WHERE driver_id = %s AND month_bucket = %s",
                (driver_id, bucket),
            )
            for row in rows:
                result.append({
                    "trip_id": row.trip_id,
                    "started_at": row.started_at.isoformat() if row.started_at else None,
                    "point_count": row.point_count,
                    "missing_data": row.missing_data,
                    "call_type": row.call_type,
                })
        result.sort(key=lambda item: item["started_at"] or "", reverse=True)
        return {"driver_id": driver_id, "trips": result[:100]}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load trips: {exc}")


@app.get("/api/trips/{trip_id}/locations")
def locations(trip_id: str):
    try:
        rows = db.session().execute(
            "SELECT point_time, point_index, longitude, latitude FROM locations_by_trip "
            "WHERE trip_id = %s", (trip_id,),
        )
        points = [{
            "time": row.point_time.isoformat() if row.point_time else None,
            "index": row.point_index,
            "longitude": row.longitude,
            "latitude": row.latitude,
        } for row in rows]
        if not points:
            raise HTTPException(status_code=404, detail="No GPS points found for this trip.")
        return {"trip_id": trip_id, "points": points}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not load GPS history: {exc}")
