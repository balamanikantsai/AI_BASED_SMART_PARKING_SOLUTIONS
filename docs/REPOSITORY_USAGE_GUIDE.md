# Repository Pattern - Developer Guide

## Quick Reference

This guide shows how to use repository classes in your service implementations.

---

## 📚 Available Repositories

### 1. SessionRepository
**Purpose:** Manages parking sessions (lifecycle from entry to exit)

**Methods:**
```python
# Create new session
session = await session_repo.create(Session(
    plate_number=PlateNumber("KA01AB1234"),
    driver_face_id=FaceId("face_001")
))

# Get session by ID
session = await session_repo.get_by_id("SESSION-123")

# Update session (after any changes)
session.link_telegram("telegram_user_456")
updated = await session_repo.update(session)

# Delete session
deleted = await session_repo.delete("SESSION-123")

# Get all active sessions (not completed)
active = await session_repo.get_active_sessions()

# Find today's session by plate number
session = await session_repo.get_today_session_by_plate("KA01AB1234")
```

---

### 2. ParkingSlotRepository
**Purpose:** Manages parking slot availability and assignments

**Methods:**
```python
# Get slot by ID
slot = await slot_repo.get_by_id("SLOT-A1")

# Get all slots
all_slots = await slot_repo.get_all_slots()

# Get available slots (with filters)
available = await slot_repo.get_available_slots(
    requires_accessibility=True,  # Optional: filter for accessible slots
    requires_ev_charging=True     # Optional: filter for EV charging
)

# Update slot (status, assignment, etc.)
slot.assign("SESSION-123")
updated = await slot_repo.update(slot)

# Create multiple slots at once
slots = [
    ParkingSlot(slot_id="A1", status=SlotStatus.AVAILABLE, floor="Ground"),
    ParkingSlot(slot_id="A2", status=SlotStatus.AVAILABLE, floor="Ground"),
]
created = await slot_repo.create_slots(slots)
```

---

### 3. ChatManager
**Purpose:** Stores telegram chat messages (MongoDB)

**Methods:**
```python
# Add message to chat
await chat_manager.add_message(
    telegram_user_id="telegram_123",
    session_id="SESSION-456",
    role="user",  # or "assistant"
    message="I need parking slot"
)

# Get all messages for a session
messages = await chat_manager.get_session_messages(
    telegram_user_id="telegram_123",
    session_id="SESSION-456"
)

# Get all chats for a user
chats = await chat_manager.get_chats(telegram_user_id="telegram_123")
```

---

### 4. AnomalyManager
**Purpose:** Records security anomalies and theft alerts

**Methods:**
```python
# Create generic anomaly
await anomaly_manager.create_anomaly(
    anomaly_id="ANOMALY-001",
    anomaly_name="suspicious_behavior",
    details="Person loitering near slot A1"
)

# Create theft alert (creates anomaly automatically)
await anomaly_manager.create_theft(
    theft_id="THEFT-001",
    face_ids=["FACE-123", "FACE-456"],
    camera_id="CAM-ENTRY",
    vehicle_id="KA01AB1234",
    details="Unauthorized access to vehicle"
)

# Get anomaly by ID
anomaly = await anomaly_manager.get_anomaly("ANOMALY-001")

# Get theft alert by ID
theft = await anomaly_manager.get_theft("THEFT-001")

# List recent anomalies
anomalies = await anomaly_manager.list_anomalies(limit=50)
```

---

### 5. CameraManager
**Purpose:** Manages camera registration and metadata

**Methods:**
```python
# Register or update camera
await camera_manager.upsert_camera(
    camera_id="CAM-ENTRY",
    location="Main Entry Gate",
    access_url="rtsp://192.168.1.100/stream1",
    camera_type="entry"
)

# Get camera by ID
camera = await camera_manager.get_camera("CAM-ENTRY")

# List all cameras
cameras = await camera_manager.list_cameras()
```

---

## 🎯 Common Patterns

### Pattern 1: Complete Session Workflow

```python
from backend_api.app.repositories.sqlite_repository import (
    SQLiteSessionRepository,
    SQLiteParkingSlotRepository
)

async def handle_entry_to_exit(plate_number: str):
    """Complete parking session from entry to exit"""
    session_repo = SQLiteSessionRepository()
    slot_repo = SQLiteParkingSlotRepository()
    
    # 1. CREATE: Vehicle enters
    session = Session(
        plate_number=PlateNumber(plate_number),
        driver_face_id=FaceId("face_from_camera")
    )
    session = await session_repo.create(session)
    
    # 2. LINK: User links telegram
    session.link_telegram("telegram_user_123")
    session = await session_repo.update(session)
    
    # 3. ALLOCATE: Assign parking slot
    available_slots = await slot_repo.get_available_slots()
    if available_slots:
        slot = available_slots[0]
        slot.assign(session.session_id)
        await slot_repo.update(slot)
        
        session.assign_slot(slot.slot_id)
        session = await session_repo.update(session)
    
    # 4. PARK: Vehicle parked
    session.mark_parked()
    session = await session_repo.update(session)
    
    slot.mark_occupied()
    await slot_repo.update(slot)
    
    # 5. EXIT: Vehicle exits
    session.start_exit(Money(5000, "INR"))  # ₹50.00 billing
    session = await session_repo.update(session)
    
    # 6. COMPLETE: Payment done
    session.complete_payment()
    session = await session_repo.update(session)
    
    # 7. RELEASE: Free up slot
    slot.release()
    await slot_repo.update(slot)
    
    return session
```

---

### Pattern 2: Find Available Slot with Requirements

```python
async def find_best_slot(accessible: bool, ev_charging: bool) -> Optional[ParkingSlot]:
    """Find best available slot matching requirements"""
    slot_repo = SQLiteParkingSlotRepository()
    
    # Get filtered slots
    slots = await slot_repo.get_available_slots(
        requires_accessibility=accessible,
        requires_ev_charging=ev_charging
    )
    
    if not slots:
        return None
    
    # Prefer ground floor
    ground_slots = [s for s in slots if s.floor == "Ground"]
    if ground_slots:
        return ground_slots[0]
    
    return slots[0]  # Return any available
```

---

### Pattern 3: Check Today's Session

```python
async def is_already_parked(plate_number: str) -> bool:
    """Check if vehicle already has active session today"""
    session_repo = SQLiteSessionRepository()
    
    # Check if session exists today
    session = await session_repo.get_today_session_by_plate(plate_number)
    
    if session is None:
        return False
    
    # Check if session is still active
    return session.status in [
        SessionStatus.CREATED,
        SessionStatus.TELEGRAM_LINKED,
        SessionStatus.ALLOCATED,
        SessionStatus.PARKED,
        SessionStatus.EXITING
    ]
```

---

### Pattern 4: Record Security Event

```python
async def handle_suspicious_activity(
    camera_id: str,
    face_ids: List[str],
    vehicle_plate: Optional[str] = None
):
    """Record suspicious activity detected by security system"""
    anomaly_manager = AnomalyManager()
    
    # Create theft alert
    theft_id = f"THEFT-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    await anomaly_manager.create_theft(
        theft_id=theft_id,
        face_ids=face_ids,
        camera_id=camera_id,
        vehicle_id=vehicle_plate,
        details=f"Suspicious activity at {camera_id}"
    )
    
    # Retrieve and return for notification
    theft = await anomaly_manager.get_theft(theft_id)
    return theft
```

---

### Pattern 5: Bulk Slot Creation

```python
async def initialize_parking_lot():
    """Create all parking slots for a new lot"""
    slot_repo = SQLiteParkingSlotRepository()
    
    slots = []
    
    # Ground floor - accessible
    for i in range(1, 11):  # A1-A10
        slots.append(ParkingSlot(
            slot_id=f"A{i}",
            status=SlotStatus.AVAILABLE,
            is_accessible=True,
            has_ev_charging=(i % 2 == 0),  # Even slots have EV
            floor="Ground"
        ))
    
    # First floor - regular
    for i in range(1, 21):  # B1-B20
        slots.append(ParkingSlot(
            slot_id=f"B{i}",
            status=SlotStatus.AVAILABLE,
            is_accessible=False,
            has_ev_charging=(i <= 5),  # First 5 have EV
            floor="First"
        ))
    
    # Bulk create
    created_slots = await slot_repo.create_slots(slots)
    return len(created_slots)
```

---

## ⚠️ Important Notes

### 1. Always Update After Modifications

```python
# ❌ WRONG - Changes not persisted
session = await session_repo.get_by_id(session_id)
session.link_telegram("user_123")
# Changes lost!

# ✅ CORRECT - Changes persisted
session = await session_repo.get_by_id(session_id)
session.link_telegram("user_123")
await session_repo.update(session)  # Save changes
```

---

### 2. Handle Optional Returns

```python
# ❌ WRONG - Could raise AttributeError
session = await session_repo.get_by_id(session_id)
print(session.plate_number)  # Crashes if session is None

# ✅ CORRECT - Check for None
session = await session_repo.get_by_id(session_id)
if session is None:
    raise ValueError(f"Session {session_id} not found")
print(session.plate_number)
```

---

### 3. Use Async/Await Properly

```python
# ❌ WRONG - Not awaiting async function
sessions = session_repo.get_active_sessions()  # Returns coroutine!

# ✅ CORRECT - Await the result
sessions = await session_repo.get_active_sessions()
```

---

### 4. Don't Use Raw SQL

```python
# ❌ WRONG - Bypasses repository pattern
conn = SQLiteDB.connection()
with conn.cursor() as cur:
    cur.execute("SELECT * FROM sessions WHERE status = 'created'")
    rows = cur.fetchall()

# ✅ CORRECT - Use repository
session_repo = SQLiteSessionRepository()
sessions = await session_repo.get_active_sessions()
active_created = [s for s in sessions if s.status == SessionStatus.CREATED]
```

---

### 5. Respect Foreign Key Constraints

```python
# ❌ WRONG - Will fail with FK violation
session = Session(...)
session.assign_slot("NONEXISTENT-SLOT")
await session_repo.update(session)  # Error!

# ✅ CORRECT - Verify slot exists first
slot = await slot_repo.get_by_id("SLOT-A1")
if slot is None:
    raise ValueError("Slot not found")

session.assign_slot(slot.slot_id)
await session_repo.update(session)
```

---

## 🧪 Testing Your Service

When writing tests, you can use the same repositories:

```python
import pytest
from backend_api.app.repositories.sqlite_repository import SQLiteSessionRepository
from backend_api.app.repositories.sqlite_db import SQLiteDB

@pytest.fixture
async def session_repo():
    """Fixture providing session repository"""
    SQLiteDB.initialize()
    return SQLiteSessionRepository()

@pytest.mark.asyncio
async def test_create_session(session_repo):
    """Test session creation"""
    session = Session(
        plate_number=PlateNumber("TEST-1234"),
        driver_face_id=FaceId("test_face")
    )
    
    created = await session_repo.create(session)
    
    assert created.session_id == session.session_id
    assert created.plate_number.text == "TEST-1234"
    
    # Cleanup
    await session_repo.delete(session.session_id)
```

---

## 📖 Further Reading

- **Architecture:** `docs/CODEBASE_OVERVIEW.md`
- **API Reference:** `docs/API.md`
- **Test Results:** `test/backend_api/app/repositories_test/TEST_RESULTS.md`
- **Bug Fixes:** `docs/REPOSITORY_FIXES.md`

---

## 🆘 Troubleshooting

### Issue: "column X does not exist"
**Solution:** Run database migration script to update schema

### Issue: "foreign key violation"
**Solution:** Ensure referenced entity (slot/payment) exists before assigning

### Issue: "AttributeError: 'NoneType' object has no attribute..."
**Solution:** Check for `None` before accessing properties of retrieved entities

### Issue: "coroutine was never awaited"
**Solution:** Add `await` before all repository method calls

---

**Happy Coding!** 🚀
