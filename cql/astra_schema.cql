CREATE TABLE IF NOT EXISTS trips_by_driver_month (
  driver_id text, month_bucket text, started_at timestamp, trip_id text,
  point_count int, missing_data boolean, call_type text,
  PRIMARY KEY ((driver_id, month_bucket), started_at, trip_id)
) WITH CLUSTERING ORDER BY (started_at DESC, trip_id ASC);

CREATE TABLE IF NOT EXISTS locations_by_trip (
  trip_id text, point_time timestamp, point_index int, longitude double, latitude double,
  PRIMARY KEY (trip_id, point_time, point_index)
) WITH CLUSTERING ORDER BY (point_time ASC, point_index ASC);

CREATE TABLE IF NOT EXISTS driver_catalog (
  bucket int, driver_id text, PRIMARY KEY (bucket, driver_id)
);

CREATE TABLE IF NOT EXISTS project_metadata (
  metadata_key text PRIMARY KEY, metadata_value text
);
