"""Import a bounded sample of the official UCI CSV ZIP into Cassandra."""
import argparse
import csv
import json
import os
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cassandra.concurrent import execute_concurrent_with_args
from .db import db


def open_csv(path: Path):
    if zipfile.is_zipfile(path):
        archive = zipfile.ZipFile(path)
        member = next((name for name in archive.namelist() if name.lower().endswith(".csv")), None)
        if not member:
            raise ValueError("The ZIP archive does not contain a CSV file.")
        print(f"Opening CSV: {member}")
        if "test" in member.lower() or "solution" in member.lower():
            raise ValueError(f"Wrong file: {member}. Use train.csv.zip.")
        return archive, archive.open(member, "r")
    return None, path.open("rb")


def main():
    parser = argparse.ArgumentParser(description="Load real Porto taxi GPS trajectories into Cassandra")
    parser.add_argument("data_file", type=Path, help="UCI train.csv.zip or extracted train.csv")
    parser.add_argument("--max-trips", type=int, default=2000, help="Maximum complete trips to import (default: 2000)")
    args = parser.parse_args()
    if args.max_trips < 1:
        parser.error("--max-trips must be positive")
    if not args.data_file.exists():
        parser.error(f"File not found: {args.data_file}")

    session = db.session()
    insert_trip = session.prepare(
        "INSERT INTO trips_by_driver_month "
        "(driver_id, month_bucket, started_at, trip_id, point_count, missing_data, call_type) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)"
    )
    insert_point = session.prepare(
        "INSERT INTO locations_by_trip (trip_id, point_time, point_index, longitude, latitude) "
        "VALUES (?, ?, ?, ?, ?)"
    )
    insert_driver = session.prepare("INSERT INTO driver_catalog (bucket, driver_id) VALUES (?, ?)")
    insert_meta = session.prepare("INSERT INTO project_metadata (metadata_key, metadata_value) VALUES (?, ?)")

    archive, raw = open_csv(args.data_file)
    text_stream = __import__("io").TextIOWrapper(raw, encoding="utf-8", newline="")
    reader = csv.DictReader(text_stream)
    trip_args, point_args, driver_args = [], [], set()
    loaded_trips = loaded_points = 0
    try:
        for row in reader:
            try:
                trip_id = str(row["TRIP_ID"])
                driver_id = str(row["TAXI_ID"])
                started = datetime.fromtimestamp(int(row["TIMESTAMP"]), tz=timezone.utc).replace(tzinfo=None)
                polyline = json.loads(row["POLYLINE"])
                if not polyline:
                    continue
                month_bucket = started.strftime("%Y-%m")
                trip_args.append((driver_id, month_bucket, started, trip_id, len(polyline), row.get("MISSING_DATA", "False").lower() == "true", row.get("CALL_TYPE", "")))
                for index, pair in enumerate(polyline):
                    if len(pair) != 2:
                        continue
                    longitude, latitude = float(pair[0]), float(pair[1])
                    # UCI documents one location every 15 seconds; create timestamps from that cadence.
                    point_args.append((trip_id, started + timedelta(seconds=15 * index), index, longitude, latitude))
                driver_args.add((abs(hash(driver_id)) % 16, driver_id))
                loaded_trips += 1
                loaded_points += len(polyline)
                if loaded_trips >= args.max_trips:
                    break
            except (KeyError, TypeError, ValueError, json.JSONDecodeError, OverflowError):
                continue
    finally:
        text_stream.close()
        if archive:
            archive.close()

    if not trip_args:
        raise SystemExit("No valid trip rows found. Check that this is the UCI train.csv file.")
    # Keep each concurrency group small to stay within free database limits.
    print(f"Writing {loaded_trips:,} trips and {loaded_points:,} GPS points...")
    execute_concurrent_with_args(session, insert_trip, trip_args, concurrency=16, raise_on_first_error=True)
    execute_concurrent_with_args(session, insert_point, point_args, concurrency=16, raise_on_first_error=True)
    execute_concurrent_with_args(session, insert_driver, sorted(driver_args), concurrency=8, raise_on_first_error=True)
    execute_concurrent_with_args(session, insert_meta, [
        ("dataset", "UCI Taxi Service Trajectory - Prediction Challenge, ECML PKDD 2015 (Porto, 2013-2014)"),
        ("loaded_trips", str(loaded_trips)),
        ("loaded_points", str(loaded_points)),
        ("location_interval_seconds", "15"),
        ("source", "https://archive.ics.uci.edu/dataset/339/taxi%2B"),
    ], concurrency=4, raise_on_first_error=True)
    print("Import complete.")
    print(f"Drivers indexed: {len(driver_args)} | Trips: {loaded_trips:,} | GPS points: {loaded_points:,}")


if __name__ == "__main__":
    main()
