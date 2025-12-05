"""
PostgreSQL-backed repository implementations for domain aggregates.

Includes:
- `SQLiteSessionRepository`: persists `Session` aggregates and their associated
    allowed face IDs via `people_info` and uses `payments` for billing details.
- `SQLiteParkingSlotRepository`: persists `ParkingSlot` entities in `parking_space`
    with upsert-based updates.

Notes:
- Uses the shared PostgreSQL connection from `SQLiteDB.connection()` (backward-compatible name).
- Async signatures are used to match repository interfaces; operations are synchronous underneath.
"""

from typing import List, Optional
from datetime import datetime, timezone

from .interfaces import (
    ISessionRepository, IParkingSlotRepository,
    IChatRepository, IAnomalyRepository, ITheftRepository, ICameraRepository, ISecurityRepository,
)
from ..domain.models import (
    Session, ParkingSlot, SlotStatus, SessionStatus,
    PlateNumber, FaceId, Money, Currency,
    ChatMessage, ChatRole, TelegramChat, SessionChat,
    AnomalyAlert, TheftAlert, Camera as CameraModel, SecurityInfo
)
from .sqlite_db import SQLiteDB
import uuid

try:
    import psycopg
    from psycopg.rows import dict_row
except Exception:  # pragma: no cover
    psycopg = None
    dict_row = None


def _row_to_session(conn, row) -> Session:
    """Hydrate a `Session` from a sessions row plus related tables (people, vehicle, payments)."""
    # Vehicle plate - prefer sessions.plate_number, fallback to vehicle_info
    plate: Optional[PlateNumber] = None
    if row.get("plate_number"):
        plate = PlateNumber(row["plate_number"])
    else:
        # Fallback to vehicle_info table
        with conn.cursor(row_factory=dict_row) as cur2:
            cur2.execute("SELECT vehicle_plate_number FROM vehicle_info WHERE session_id=%s LIMIT 1", (row["session_id"],))
            v = cur2.fetchone()
            if v and v.get("vehicle_plate_number"):
                plate = PlateNumber(v["vehicle_plate_number"])

    # Billing - prefer sessions.billing_amount_cents, fallback to payments table
    billing: Optional[Money] = None
    if row.get("billing_amount_cents") is not None:
        billing = Money(
            row["billing_amount_cents"], 
            row.get("billing_currency") or Currency.INR.value
        )
    elif row.get("payment_id"):
        # Fallback to payments table
        with conn.cursor(row_factory=dict_row) as cur3:
            cur3.execute(
                "SELECT billing_amount_cents, billing_currency FROM payments WHERE payment_id=%s",
                (row["payment_id"],),
            )
            p = cur3.fetchone()
            if p and p.get("billing_amount_cents") is not None:
                billing = Money(p["billing_amount_cents"], p.get("billing_currency") or Currency.INR.value)

    s = Session(
        session_id=row["session_id"],
        plate_number=plate,
        driver_face_id=FaceId(row["driver_face_id"]) if row.get("driver_face_id") else None,
        start_timestamp=row["start_timestamp"],
        end_timestamp=row.get("end_timestamp"),  # Added end_timestamp
        status=SessionStatus(row["status"]),
        telegram_user_id=row.get("telegram_user_id"),
        slot_id=row.get("slot_id"),  # Changed from parking_lot_id
        billing_amount=billing,
        is_paid=bool(row.get("is_paid", False)),
    )
    # allowed faces
    with conn.cursor(row_factory=dict_row) as cur4:
        cur4.execute("SELECT face_id FROM people_info WHERE session_id=%s", (s.session_id,))
        s.allowed_faces = [FaceId(r["face_id"]) for r in cur4.fetchall()]
    return s


class SQLiteSessionRepository(ISessionRepository):
    """SQLite implementation of `ISessionRepository`.

    Persists sessions in `sessions` and their many-to-one allowed faces in
    `session_allowed_faces`. Commits at the end of each mutation.
    """
    async def create(self, session: Session) -> Session:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            # Insert session with updated column names
            cur.execute(
                """
                INSERT INTO sessions (
                    session_id, driver_face_id, plate_number, start_timestamp, end_timestamp,
                    status, telegram_user_id, slot_id, is_paid, payment_id,
                    billing_amount_cents, billing_currency
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (session_id) DO NOTHING
                """,
                (
                    session.session_id,
                    session.driver_face_id.identifier if session.driver_face_id else None,
                    session.plate_number.text if session.plate_number else None,
                    session.start_timestamp,
                    session.end_timestamp,
                    session.status.value,
                    session.telegram_user_id,
                    session.slot_id,
                    bool(session.is_paid),
                    None,  # payment_id will be set on update if needed
                    session.billing_amount.amount_cents if session.billing_amount else None,
                    session.billing_amount.currency.value if session.billing_amount else 'INR',
                ),
            )
            # Also store in vehicle_info for backward compatibility
            if session.plate_number:
                vehicle_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO vehicle_info(vehicle_id, session_id, vehicle_plate_number, vehicle_description)
                    VALUES(%s, %s, %s, %s)
                    ON CONFLICT (vehicle_id) DO NOTHING
                    """,
                    (vehicle_id, session.session_id, session.plate_number.text, None),
                )
            # allowed faces
            if session.allowed_faces:
                cur.executemany(
                    """
                    INSERT INTO people_info(session_id, face_id) VALUES(%s, %s)
                    ON CONFLICT(session_id, face_id) DO NOTHING
                    """,
                    [(session.session_id, f.identifier) for f in session.allowed_faces],
                )
        return session

    async def get_by_id(self, session_id: str) -> Optional[Session]:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM sessions WHERE session_id=%s", (session_id,))
            row = cur.fetchone()
            return _row_to_session(conn, row) if row else None

    async def update(self, session: Session) -> Session:
        conn = SQLiteDB.connection()
        # upsert payment if billing amount present
        payment_id: Optional[str] = None
        with conn.cursor(row_factory=dict_row) as cur:
            # find existing payment_id
            cur.execute("SELECT payment_id FROM sessions WHERE session_id=%s", (session.session_id,))
            r = cur.fetchone()
            if session.billing_amount is not None:
                payment_id = (r and r.get("payment_id")) or str(uuid.uuid4())
                # upsert payment
                cur.execute(
                    """
                    INSERT INTO payments(payment_id, transaction_id, billing_amount_cents, billing_currency, payment_timestamp)
                    VALUES(%s, %s, %s, %s, %s)
                    ON CONFLICT(payment_id) DO UPDATE SET
                        billing_amount_cents = EXCLUDED.billing_amount_cents,
                        billing_currency = EXCLUDED.billing_currency,
                        payment_timestamp = EXCLUDED.payment_timestamp
                    """,
                    (
                        payment_id,
                        None,
                        session.billing_amount.amount_cents,
                        session.billing_amount.currency.value,
                        datetime.now(timezone.utc),
                    ),
                )
            # update sessions with all new columns
            cur.execute(
                """
                UPDATE sessions SET
                    driver_face_id=%s, plate_number=%s, start_timestamp=%s, end_timestamp=%s,
                    status=%s, telegram_user_id=%s, slot_id=%s, is_paid=%s, payment_id=%s,
                    billing_amount_cents=%s, billing_currency=%s
                WHERE session_id=%s
                """,
                (
                    session.driver_face_id.identifier if session.driver_face_id else None,
                    session.plate_number.text if session.plate_number else None,
                    session.start_timestamp,
                    session.end_timestamp,
                    session.status.value,
                    session.telegram_user_id,
                    session.slot_id,
                    bool(session.is_paid),
                    payment_id if session.billing_amount is not None else (r and r.get("payment_id")),
                    session.billing_amount.amount_cents if session.billing_amount else None,
                    session.billing_amount.currency.value if session.billing_amount else 'INR',
                    session.session_id,
                ),
            )
            # reset faces and insert again to keep in sync
            cur.execute("DELETE FROM people_info WHERE session_id=%s", (session.session_id,))
            if session.allowed_faces:
                cur.executemany(
                    "INSERT INTO people_info(session_id, face_id) VALUES(%s, %s)",
                    [(session.session_id, f.identifier) for f in session.allowed_faces],
                )
            # upsert vehicle plate if provided
            if session.plate_number:
                # Check existing vehicle row for session
                cur.execute("SELECT vehicle_id FROM vehicle_info WHERE session_id=%s", (session.session_id,))
                vr = cur.fetchone()
                vehicle_id = vr and vr.get("vehicle_id") or str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO vehicle_info(vehicle_id, session_id, vehicle_plate_number, vehicle_description)
                    VALUES(%s, %s, %s, %s)
                    ON CONFLICT(vehicle_id) DO UPDATE SET vehicle_plate_number=EXCLUDED.vehicle_plate_number
                    """,
                    (vehicle_id, session.session_id, session.plate_number.text, None),
                )
        return session

    async def delete(self, session_id: str) -> bool:
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM sessions WHERE session_id=%s", (session_id,))
            return cur.rowcount > 0

    async def get_active_sessions(self) -> List[Session]:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM sessions WHERE is_paid=false")
            rows = cur.fetchall()
            return [_row_to_session(conn, r) for r in rows]

    async def get_today_session_by_plate(self, plate_text: str) -> Optional[Session]:
        """Return the most recent session for this plate that started today (UTC)."""
        conn = SQLiteDB.connection()
        today = datetime.now(timezone.utc).date()
        start_of_day = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc)
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT s.* FROM sessions s
                JOIN vehicle_info v ON v.session_id = s.session_id
                WHERE v.vehicle_plate_number=%s AND s.start_timestamp >= %s
                ORDER BY s.start_timestamp DESC
                LIMIT 1
                """,
                (plate_text.upper(), start_of_day),
            )
            row = cur.fetchone()
            return _row_to_session(conn, row) if row else None


def _row_to_slot(row) -> ParkingSlot:
    """Hydrate a `ParkingSlot` from a DB row."""
    return ParkingSlot(
        slot_id=row["slot_id"],  # Changed from parking_lot_id
        status=SlotStatus(row["status"]),
        assigned_session_id=row.get("assigned_session_id"),
        location=row.get("location"),
        floor=row.get("floor"),  # Added floor field
        is_accessible=bool(row.get("is_accessible", False)),
        has_ev_charging=bool(row.get("has_ev_charging", False)),
    )


class SQLiteParkingSlotRepository(IParkingSlotRepository):
    """SQLite implementation of `IParkingSlotRepository` using upsert updates."""
    async def get_by_id(self, slot_id: str) -> Optional[ParkingSlot]:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM parking_slot WHERE slot_id=%s", (slot_id,))
            row = cur.fetchone()
            return _row_to_slot(row) if row else None

    async def get_all_slots(self) -> List[ParkingSlot]:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM parking_slot ORDER BY slot_id")
            return [_row_to_slot(r) for r in cur.fetchall()]

    async def get_available_slots(self, requires_accessibility: bool = False,
                                  requires_ev_charging: bool = False) -> List[ParkingSlot]:
        conn = SQLiteDB.connection()
        with conn.cursor(row_factory=dict_row) as cur:
            query = "SELECT * FROM parking_slot WHERE status=%s"
            params = [SlotStatus.AVAILABLE.value]
            if requires_accessibility:
                query += " AND is_accessible=true"
            if requires_ev_charging:
                query += " AND has_ev_charging=true"
            cur.execute(query, params)
            return [_row_to_slot(r) for r in cur.fetchall()]

    async def update(self, slot: ParkingSlot) -> ParkingSlot:
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO parking_slot(slot_id, status, assigned_session_id, location, floor, is_accessible, has_ev_charging)
                VALUES(%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT(slot_id) DO UPDATE SET
                    status=EXCLUDED.status,
                    assigned_session_id=EXCLUDED.assigned_session_id,
                    location=EXCLUDED.location,
                    floor=EXCLUDED.floor,
                    is_accessible=EXCLUDED.is_accessible,
                    has_ev_charging=EXCLUDED.has_ev_charging
                """,
                (
                    slot.slot_id,
                    slot.status.value,
                    slot.assigned_session_id,
                    slot.location,
                    slot.floor,
                    bool(slot.is_accessible),
                    bool(slot.has_ev_charging),
                ),
            )
        return slot

    async def create_slots(self, slots: List[ParkingSlot]) -> List[ParkingSlot]:
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO parking_slot(slot_id, status, assigned_session_id, location, floor, is_accessible, has_ev_charging)
                VALUES(%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT(slot_id) DO NOTHING
                """,
                [
                    (
                        s.slot_id, s.status.value, s.assigned_session_id, s.location, s.floor,
                        bool(s.is_accessible), bool(s.has_ev_charging)
                    ) for s in slots
                ],
            )
        return slots


# -----------------------------
# Additional managers (no interfaces yet)
# -----------------------------

class ChatManager(IChatRepository):
    """Manages chat conversations in MongoDB.

    Document shape in collection `chat`:
    {
      telegram_user_id: str,
      sessions: [
        { session_id: str, messages: [ { role: 'user'|'bot', message: str, timestamp: ISODate } ] }
      ]
    }
    """

    def __init__(self, mongo_client=None, db_name: Optional[str] = None):
        from .sqlite_db import SQLiteDB
        self._client = mongo_client or SQLiteDB.mongo_client()
        if not self._client:
            raise RuntimeError("MongoDB client is not available. Configure MONGO_URI and ensure server is reachable.")
        import os
        self._db = self._client[db_name or os.getenv("MONGO_DB", "smart_parking")]
        self._col = self._db["chat"]

    async def add_message(self, telegram_user_id: str, session_id: str, role: str, message: str, ts: Optional[datetime] = None) -> None:
        ts = ts or datetime.now(timezone.utc)
        # Ensure document exists
        self._col.update_one(
            {"telegram_user_id": telegram_user_id},
            {"$setOnInsert": {"telegram_user_id": telegram_user_id, "sessions": []}},
            upsert=True,
        )
        # Ensure session array element exists
        self._col.update_one(
            {"telegram_user_id": telegram_user_id, "sessions.session_id": {"$ne": session_id}},
            {"$push": {"sessions": {"session_id": session_id, "messages": []}}},
        )
        # Push the message into the specific session's messages
        res = self._col.update_one(
            {"telegram_user_id": telegram_user_id, "sessions.session_id": session_id},
            {"$push": {"sessions.$.messages": {"role": role, "message": message, "timestamp": ts}}},
        )
        # If no session matched (e.g. sessions array was empty), create and push again
        if res.matched_count == 0:
            self._col.update_one(
                {"telegram_user_id": telegram_user_id},
                {"$push": {"sessions": {"session_id": session_id, "messages": [{"role": role, "message": message, "timestamp": ts}]}}},
                upsert=True,
            )

    async def get_session_messages(self, telegram_user_id: str, session_id: str) -> List[ChatMessage]:
        doc = self._col.find_one({"telegram_user_id": telegram_user_id, "sessions.session_id": session_id}, {"sessions.$": 1})
        if not doc or "sessions" not in doc or not doc["sessions"]:
            return []
        messages = doc["sessions"][0].get("messages", [])
        # Sort by timestamp; handle missing/naive datetimes gracefully
        def _key(m):
            ts = m.get("timestamp")
            if isinstance(ts, datetime):
                return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
            return datetime.min.replace(tzinfo=timezone.utc)
        sorted_msgs = sorted(messages, key=_key)
        return [ChatMessage(role=ChatRole(m.get("role", "user")), message=m.get("message", ""), timestamp=m.get("timestamp", datetime.now(timezone.utc))) for m in sorted_msgs]

    async def get_chats(self, telegram_user_id: str) -> TelegramChat:
        doc = self._col.find_one({"telegram_user_id": telegram_user_id})
        sessions: List[SessionChat] = []
        if doc and doc.get("sessions"):
            for s in doc["sessions"]:
                msgs = s.get("messages", [])
                sessions.append(SessionChat(
                    session_id=s.get("session_id", ""),
                    messages=[ChatMessage(role=ChatRole(m.get("role", "user")), message=m.get("message", ""), timestamp=m.get("timestamp", datetime.now(timezone.utc))) for m in msgs]
                ))
        return TelegramChat(telegram_user_id=telegram_user_id, sessions=sessions)


class AnomalyManager(IAnomalyRepository):
    """CRUD around anomaly_alert table."""

    async def create_anomaly(self, anomaly_id: str, anomaly_name: str, ts: Optional[datetime] = None, details: Optional[str] = None) -> None:
        ts = ts or datetime.now(timezone.utc)
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO anomaly_alert(anomaly_id, anomaly_name, timestamp, anomaly_details)
                VALUES(%s, %s, %s, %s)
                ON CONFLICT(anomaly_id) DO UPDATE SET
                    anomaly_name=EXCLUDED.anomaly_name,
                    timestamp=EXCLUDED.timestamp,
                    anomaly_details=EXCLUDED.anomaly_details
                """,
                (anomaly_id, anomaly_name, ts, details),
            )

    async def get_anomaly(self, anomaly_id: str) -> Optional[AnomalyAlert]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM anomaly_alert WHERE anomaly_id=%s", (anomaly_id,))
            r = cur.fetchone()
            if not r:
                return None
            return AnomalyAlert(
                anomaly_id=r["anomaly_id"],
                anomaly_name=r.get("anomaly_name", ""),
                timestamp=r.get("timestamp") or datetime.now(timezone.utc),
                anomaly_details=r.get("anomaly_details"),
            )

    async def list_anomalies(self, limit: int = 100) -> List[AnomalyAlert]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM anomaly_alert ORDER BY timestamp DESC LIMIT %s", (limit,))
            rows = cur.fetchall()
            return [AnomalyAlert(
                anomaly_id=r["anomaly_id"],
                anomaly_name=r.get("anomaly_name", ""),
                timestamp=r.get("timestamp") or datetime.now(timezone.utc),
                anomaly_details=r.get("anomaly_details"),
            ) for r in rows]


class TheftManager(ITheftRepository):
    """CRUD around theft_alert table; can ensure anomaly linkage (theft_id == anomaly_id)."""

    async def create_theft(self, theft_id: str, face_ids: List[str], camera_id: Optional[str], ts: Optional[datetime] = None, vehicle_id: Optional[str] = None, ensure_anomaly: bool = True, anomaly_name: str = "theft", details: Optional[str] = None) -> None:
        ts = ts or datetime.now(timezone.utc)
        if ensure_anomaly:
            await AnomalyManager().create_anomaly(theft_id, anomaly_name, ts, details)
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO theft_alert(theft_id, face_ids, camera_id, timestamp, vehicle_id)
                VALUES(%s, %s, %s, %s, %s)
                ON CONFLICT(theft_id) DO UPDATE SET
                    face_ids=EXCLUDED.face_ids,
                    camera_id=EXCLUDED.camera_id,
                    timestamp=EXCLUDED.timestamp,
                    vehicle_id=EXCLUDED.vehicle_id
                """,
                (theft_id, face_ids, camera_id, ts, vehicle_id),
            )

    async def get_theft(self, theft_id: str) -> Optional[TheftAlert]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM theft_alert WHERE theft_id=%s", (theft_id,))
            r = cur.fetchone()
            if not r:
                return None
            return TheftAlert(
                theft_id=r["theft_id"],
                face_ids=list(r.get("face_ids", []) or []),
                camera_id=r.get("camera_id"),
                timestamp=r.get("timestamp") or datetime.now(timezone.utc),
                vehicle_id=r.get("vehicle_id"),
            )


class CameraManager(ICameraRepository):
    """Manage cameras table."""

    async def upsert_camera(self, camera_id: str, location: Optional[str], access_url: Optional[str], camera_type: Optional[str]) -> None:
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO cameras(camera_id, location, access_url, camera_type)
                VALUES(%s, %s, %s, %s)
                ON CONFLICT(camera_id) DO UPDATE SET
                    location=EXCLUDED.location,
                    access_url=EXCLUDED.access_url,
                    camera_type=EXCLUDED.camera_type
                """,
                (camera_id, location, access_url, camera_type),
            )

    async def get_camera(self, camera_id: str) -> Optional[CameraModel]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM cameras WHERE camera_id=%s", (camera_id,))
            r = cur.fetchone()
            if not r:
                return None
            return CameraModel(
                camera_id=r["camera_id"],
                location=r.get("location"),
                access_url=r.get("access_url"),
                camera_type=r.get("camera_type"),
            )

    async def list_cameras(self) -> List[CameraModel]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM cameras ORDER BY camera_id")
            rows = cur.fetchall()
            return [CameraModel(
                camera_id=r["camera_id"],
                location=r.get("location"),
                access_url=r.get("access_url"),
                camera_type=r.get("camera_type"),
            ) for r in rows]


class SecurityManager(ISecurityRepository):
    """Manage security_info table."""

    async def upsert_security(self, security_email: str, security_name: Optional[str]) -> None:
        conn = SQLiteDB.connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO security_info(security_email, security_name)
                VALUES(%s, %s)
                ON CONFLICT(security_email) DO UPDATE SET
                    security_name=EXCLUDED.security_name
                """,
                (security_email, security_name),
            )

    async def get_security(self, security_email: str) -> Optional[SecurityInfo]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM security_info WHERE security_email=%s", (security_email,))
            r = cur.fetchone()
            if not r:
                return None
            return SecurityInfo(
                security_email=r["security_email"],
                security_name=r.get("security_name"),
            )

    async def list_security(self) -> List[SecurityInfo]:
        conn = SQLiteDB.connection()
        from psycopg.rows import dict_row
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM security_info ORDER BY security_email")
            rows = cur.fetchall()
            return [SecurityInfo(
                security_email=r["security_email"],
                security_name=r.get("security_name"),
            ) for r in rows]
