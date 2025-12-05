"""
PostgreSQL + MongoDB connection manager and schema bootstrapper.

This module now centralizes cross-database configuration for the backend API:
- PostgreSQL: primary OLTP store for all entities except chat.
- MongoDB: document store for chat conversations keyed by telegram_user_id.

Exports a class named `SQLiteDB` for backward-compatibility with existing imports.
The class provides:
- connection(): returns a PostgreSQL connection (psycopg) for repositories.
- initialize(): creates PostgreSQL schema and ensures Mongo collections exist.

Environment/config:
- Uses AppConfig.database.connection_string for PostgreSQL (postgresql://...)
- Uses AppConfig.mongo (uri, db_name, chat_collection) for MongoDB
"""

from typing import Optional, Any
import os
import logging

try:
    import psycopg
except Exception:  # pragma: no cover - handled at runtime if missing
    psycopg = None

try:
    from pymongo import MongoClient
except Exception:  # pragma: no cover
    MongoClient = None

from ..config import get_config

logger = logging.getLogger(__name__)


class SQLiteDB:
    _pg_conn: Optional[Any] = None
    _mongo_client: Optional[Any] = None

    @classmethod
    def connection(cls):
        """Return a singleton PostgreSQL connection. Safe to use after initialize()."""
        if cls._pg_conn is None:
            cls._pg_conn = cls._connect_postgres()
        return cls._pg_conn

    @classmethod
    def mongo_client(cls) -> Optional[Any]:
        if cls._mongo_client is None:
            cls._mongo_client = cls._connect_mongo()
        return cls._mongo_client

    @classmethod
    def initialize(cls) -> None:
        """Initialize PostgreSQL schema and MongoDB collections idempotently.

        If either backend is unavailable, log a warning and continue. Repositories
        should handle absence until migration completes.
        """
        # Postgres schema
        try:
            conn = cls._connect_postgres()
            if conn is not None:
                cls._create_postgres_schema(conn)
                cls._pg_conn = conn
                logger.info("PostgreSQL schema ensured")
            else:
                logger.warning("PostgreSQL not available: psycopg not installed or connection failed")
        except Exception as e:
            logger.warning(f"PostgreSQL initialization skipped: {e}")

        # MongoDB collections
        try:
            mcli = cls._connect_mongo()
            if mcli is not None:
                cls._ensure_mongo_collections(mcli)
                cls._mongo_client = mcli
                logger.info("MongoDB collections ensured")
            else:
                logger.warning("MongoDB not available: pymongo not installed or connection failed")
        except Exception as e:
            logger.warning(f"MongoDB initialization skipped: {e}")

    @staticmethod
    def _connect_postgres():
        if psycopg is None:
            return None
        cfg = get_config().database
        dsn = cfg.connection_string  # e.g., postgresql://user:pass@host:5432/db
        # Set connect timeout short to avoid blocking startup if DB unreachable
        conn = psycopg.connect(dsn, autocommit=True, connect_timeout=3)
        return conn

    @staticmethod
    def _connect_mongo():
        if MongoClient is None:
            return None
        cfg = get_config().mongo
        client = MongoClient(cfg.uri, serverSelectionTimeoutMS=2000)
        # Trigger server selection quickly
        try:
            client.admin.command("ping")
        except Exception:
            # Could not connect; return None so callers can handle gracefully
            return None
        return client

    @staticmethod
    def _create_postgres_schema(conn):
        with conn.cursor() as cur:
            # Enable required extensions if available (optional)
            try:
                cur.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
            except Exception:
                pass

            # payments
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS payments (
                    payment_id TEXT PRIMARY KEY,
                    transaction_id TEXT,
                    billing_amount_cents INTEGER NOT NULL,
                    billing_currency TEXT NOT NULL DEFAULT 'INR',
                    payment_timestamp TIMESTAMPTZ NOT NULL,
                    CONSTRAINT chk_payments_currency 
                        CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
                );
                """
            )

            # Create index on payment timestamp
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_payments_timestamp 
                ON payments(payment_timestamp);
                """
            )

            # parking_slot (renamed from parking_space for consistency)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS parking_slot (
                    slot_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    assigned_session_id TEXT,
                    location TEXT,
                    is_accessible BOOLEAN DEFAULT FALSE,
                    has_ev_charging BOOLEAN DEFAULT FALSE,
                    floor TEXT,
                    CONSTRAINT chk_parking_slot_status 
                        CHECK (status IN ('available', 'assigned', 'occupied', 'maintenance'))
                );
                """
            )

            # Create index on parking slot status for faster queries
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_parking_slot_status 
                ON parking_slot(status);
                """
            )

            # sessions
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    driver_face_id TEXT,
                    plate_number TEXT,
                    start_timestamp TIMESTAMPTZ NOT NULL,
                    end_timestamp TIMESTAMPTZ,
                    status TEXT NOT NULL,
                    telegram_user_id TEXT,
                    slot_id TEXT,
                    is_paid BOOLEAN DEFAULT FALSE,
                    payment_id TEXT,
                    billing_amount_cents INTEGER,
                    billing_currency TEXT DEFAULT 'INR',
                    CONSTRAINT fk_sessions_parking
                        FOREIGN KEY (slot_id) REFERENCES parking_slot(slot_id)
                        ON DELETE SET NULL,
                    CONSTRAINT fk_sessions_payment
                        FOREIGN KEY (payment_id) REFERENCES payments(payment_id)
                        ON DELETE SET NULL,
                    CONSTRAINT chk_sessions_status 
                        CHECK (status IN ('created', 'telegram_linked', 'allocated', 'parked', 'exiting', 'completed')),
                    CONSTRAINT chk_sessions_currency 
                        CHECK (billing_currency IN ('INR', 'USD', 'EUR', 'GBP', 'JPY', 'AUD', 'CAD', 'AED'))
                );
                """
            )

            # Create indexes on frequently queried columns
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_sessions_plate_number 
                ON sessions(plate_number);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_sessions_telegram_user 
                ON sessions(telegram_user_id);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_sessions_status 
                ON sessions(status);
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_sessions_start_timestamp 
                ON sessions(start_timestamp);
                """
            )

            # people_info (session_allowed_faces replacement)
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS people_info (
                    session_id TEXT NOT NULL,
                    face_id TEXT NOT NULL,
                    PRIMARY KEY (session_id, face_id),
                    CONSTRAINT fk_people_session FOREIGN KEY (session_id)
                        REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                """
            )

            # vehicle_info
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS vehicle_info (
                    vehicle_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    vehicle_plate_number TEXT NOT NULL,
                    vehicle_description TEXT,
                    CONSTRAINT fk_vehicle_session FOREIGN KEY (session_id)
                        REFERENCES sessions(session_id) ON DELETE CASCADE
                );
                """
            )

            # Create index on plate number for faster lookups
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_vehicle_plate_number 
                ON vehicle_info(vehicle_plate_number);
                """
            )

            # cameras
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS cameras (
                    camera_id TEXT PRIMARY KEY,
                    location TEXT NOT NULL,
                    access_url TEXT,
                    camera_type TEXT NOT NULL
                );
                """
            )

            # anomaly_alert
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS anomaly_alert (
                    anomaly_id TEXT PRIMARY KEY,
                    anomaly_name TEXT NOT NULL,
                    timestamp TIMESTAMPTZ NOT NULL,
                    anomaly_details TEXT
                );
                """
            )

            # Create index on timestamp for faster queries
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_anomaly_timestamp 
                ON anomaly_alert(timestamp);
                """
            )

            # theft_alert
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS theft_alert (
                    theft_id TEXT PRIMARY KEY,
                    face_ids TEXT[] NOT NULL,
                    camera_id TEXT NOT NULL,
                    timestamp TIMESTAMPTZ NOT NULL,
                    vehicle_id TEXT,
                    CONSTRAINT fk_theft_camera FOREIGN KEY (camera_id)
                        REFERENCES cameras(camera_id) ON DELETE CASCADE,
                    CONSTRAINT fk_theft_vehicle FOREIGN KEY (vehicle_id)
                        REFERENCES vehicle_info(vehicle_id) ON DELETE SET NULL
                );
                """
            )

            # Ensure theft_id is also an anomaly_id by FK to anomaly_alert(anomaly_id)
            try:
                cur.execute(
                    """
                    ALTER TABLE theft_alert
                    ADD CONSTRAINT fk_theft_anomaly
                    FOREIGN KEY (theft_id)
                    REFERENCES anomaly_alert(anomaly_id)
                    ON DELETE CASCADE
                    """
                )
            except Exception:
                # Constraint likely already exists; ignore
                pass

            # security_info
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS security_info (
                    security_email TEXT PRIMARY KEY,
                    security_name TEXT
                );
                """
            )

    @staticmethod
    def _ensure_mongo_collections(client: Any) -> None:
        cfg = get_config().mongo
        db = client[cfg.db_name]
        # Chat collection structure:
        # {
        #   _id: ObjectId,
        #   telegram_user_id: string,
        #   sessions: [ { session_id: string, messages: [ { role: 'user'|'bot', message: string, timestamp: ISODate } ] } ]
        # }
        chat = db.get_collection(cfg.chat_collection)
        # Useful indexes
        try:
            chat.create_index("telegram_user_id")
            chat.create_index("sessions.session_id")
        except Exception:
            # Index creation is idempotent; ignore if fails due to permissions or existing state
            pass

