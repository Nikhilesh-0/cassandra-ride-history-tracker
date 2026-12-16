import os
import threading
from cassandra.cluster import Cluster
from cassandra.auth import PlainTextAuthProvider


class Database:
    def __init__(self):
        self._cluster = None
        self._session = None
        self._lock = threading.Lock()

    def session(self):
        if self._session is not None:
            return self._session
        with self._lock:
            if self._session is not None:
                return self._session
            bundle = os.getenv("CASSANDRA_BUNDLE")
            token = os.getenv("ASTRA_DB_TOKEN")
            keyspace = os.getenv("CASSANDRA_KEYSPACE", "ride_history")
            if bundle:
                if not token:
                    raise RuntimeError("Set ASTRA_DB_TOKEN when using an Astra secure-connect bundle.")
                auth = PlainTextAuthProvider(username="token", password=token)
                self._cluster = Cluster(cloud={"secure_connect_bundle": bundle}, auth_provider=auth)
            else:
                hosts = [host.strip() for host in os.getenv("CASSANDRA_HOSTS", "127.0.0.1").split(",")]
                port = int(os.getenv("CASSANDRA_PORT", "9042"))
                self._cluster = Cluster(hosts, port=port)
            self._session = self._cluster.connect()
            if not bundle:
                self._session.execute(
                    "CREATE KEYSPACE IF NOT EXISTS ride_history "
                    "WITH replication = {'class':'SimpleStrategy','replication_factor':1}"
                )
                keyspace = "ride_history"
            self._session.set_keyspace(keyspace)
            self._create_schema()
            return self._session

    def _create_schema(self):
        statements = [
            """CREATE TABLE IF NOT EXISTS trips_by_driver_month (
                driver_id text, month_bucket text, started_at timestamp, trip_id text,
                point_count int, missing_data boolean, call_type text,
                PRIMARY KEY ((driver_id, month_bucket), started_at, trip_id)
            ) WITH CLUSTERING ORDER BY (started_at DESC, trip_id ASC)""",
            """CREATE TABLE IF NOT EXISTS locations_by_trip (
                trip_id text, point_time timestamp, point_index int, longitude double, latitude double,
                PRIMARY KEY (trip_id, point_time, point_index)
            ) WITH CLUSTERING ORDER BY (point_time ASC, point_index ASC)""",
            """CREATE TABLE IF NOT EXISTS driver_catalog (
                bucket int, driver_id text, PRIMARY KEY (bucket, driver_id)
            )""",
            """CREATE TABLE IF NOT EXISTS project_metadata (
                metadata_key text PRIMARY KEY, metadata_value text
            )""",
        ]
        for statement in statements:
            self._session.execute(statement)

    def close(self):
        if self._cluster:
            self._cluster.shutdown()


db = Database()
