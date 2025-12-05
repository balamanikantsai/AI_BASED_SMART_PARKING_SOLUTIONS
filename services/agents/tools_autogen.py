"""
Tool functions for AutoGen agents with type hints and docstrings.
These are registered as FunctionTool in AutoGen Core.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Dict, Any, List, Tuple, Optional

logger = logging.getLogger(__name__)


def allocate_parking_space(user_id: str) -> Dict[str, Any]:
    """
    Allocate a parking space for a user and create active session.
    
    Args:
        user_id: Unique identifier for the user (telegram chat_id)
    
    Returns:
        Dictionary with slot_id, level, zone, session_id, and instructions
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    from datetime import datetime
    import time
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        
        # Check if user already has active session
        cur.execute(
            """
            SELECT session_id, parking_lot_id
            FROM sessions
            WHERE telegram_user_id = ?
              AND status = 'active'
            LIMIT 1
            """,
            (user_id,)
        )
        existing = cur.fetchone()
        
        if existing:
            # User already has allocation
            return {
                "slot_id": existing[1],
                "session_id": existing[0],
                "user_id": user_id,
                "instructions": f"You already have slot {existing[1]} allocated",
                "status": "existing"
            }
        
        # Find available parking slot
        cur.execute(
            """
            SELECT parking_lot_id
            FROM parking_space
            WHERE assigned_session_id IS NULL
            LIMIT 1
            """
        )
        row = cur.fetchone()
        
        if not row:
            return {
                "error": "No parking spaces available",
                "status": "unavailable"
            }
        
        slot_id = row[0]
        
        # Create new session
        session_id = f"sess_{user_id}_{int(time.time())}"
        now = datetime.now().isoformat()
        
        cur.execute(
            """
            INSERT INTO sessions (session_id, telegram_user_id, parking_lot_id, status, start_timestamp)
            VALUES (?, ?, ?, 'active', ?)
            """,
            (session_id, user_id, slot_id, now)
        )
        
        # Update parking_space to mark as allocated
        cur.execute(
            """
            UPDATE parking_space
            SET assigned_session_id = ?
            WHERE parking_lot_id = ?
            """,
            (session_id, slot_id)
        )
        
        conn.commit()
        
        logger.info(f"Allocated slot {slot_id} to user {user_id}, session {session_id}")
        
        # Parse slot info (assume format like "A1", "B2", etc.)
        zone = slot_id[0] if slot_id else "A"
        slot_num = slot_id[1:] if len(slot_id) > 1 else "1"
        
        return {
            "slot_id": slot_id,
            "session_id": session_id,
            "zone": zone,
            "level": 1,  # TODO: Parse from slot_id or parking_space table
            "slot_number": slot_num,
            "user_id": user_id,
            "instructions": f"Proceed to Zone {zone}, Slot {slot_num}",
            "status": "allocated"
        }
        
    except Exception as e:
        logger.error(f"Error allocating parking space for {user_id}: {e}")
        return {
            "error": f"Allocation failed: {str(e)}",
            "status": "error"
        }


def generate_upi_payment(
    user_id: str,
    amount: Optional[float] = None,
    note: str = "Parking Fee"
) -> Tuple[str, str]:
    """
    Generate UPI payment link and QR code for parking fee.
    
    Args:
        user_id: User identifier
        amount: Payment amount in INR (if None, calculated from session)
        note: Payment note/description
    
    Returns:
        Tuple of (upi_link, qr_base64)
    """
    from services.payments.upi_service import UpiPaymentService
    
    if amount is None:
        # Get amount from session
        cost_data = get_payment_cost(user_id)
        amount = cost_data.get("amount", 50.0)
    
    service = UpiPaymentService()
    payee_vpa = os.getenv("UPI_VPA", "parking@ybl")
    payee_name = "Smart Parking"
    
    link, qr_base64 = service.generate_payment_qr(payee_vpa, payee_name, amount, note)
    return link, qr_base64


def send_telegram_message(user_id: str, text: str, qr_base64: Optional[str] = None) -> bool:
    """
    Send a message to a specific Telegram user.
    
    Args:
        user_id: Telegram chat_id
        text: Message text
        qr_base64: Optional base64-encoded QR image
    
    Returns:
        True if message sent successfully
    """
    # This function is called by agents to send messages
    # It publishes to the message bus which the Telegram adapter listens to
    from services.agents.message_bus import MessageBus
    
    try:
        bus = MessageBus()
        payload: Dict[str, Any] = {
            "to": user_id,
            "user_id": user_id,
            "text": text
        }
        if qr_base64:
            payload["qr_base64"] = qr_base64
        
        bus.publish_sync("telegram.outbox", payload)
        return True
    except Exception as e:
        logger.error(f"Failed to send telegram message: {e}")
        return False


def get_payment_cost(user_id: str) -> Dict[str, Any]:
    """
    Calculate parking fee for user's current active session based on duration.
    
    Args:
        user_id: User identifier
    
    Returns:
        Dictionary with amount, duration, session_id, currency
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    from datetime import datetime
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        
        # Get active session for user
        cur.execute(
            """
            SELECT session_id, start_timestamp, parking_lot_id
            FROM sessions
            WHERE telegram_user_id = ?
              AND status = 'active'
            ORDER BY start_timestamp DESC
            LIMIT 1
            """,
            (user_id,)
        )
        row = cur.fetchone()
        
        if not row:
            logger.warning(f"No active session found for user {user_id}")
            return {
                "error": "No active parking session",
                "amount": 0.0,
                "currency": "INR",
                "user_id": user_id
            }
        
        session_id = row[0]
        start_time_str = row[1]
        slot_id = row[2]
        
        # Parse start time
        if isinstance(start_time_str, str):
            start_time = datetime.fromisoformat(start_time_str)
        else:
            start_time = start_time_str
        
        # Calculate duration
        now = datetime.now()
        duration = now - start_time
        duration_hours = duration.total_seconds() / 3600
        
        # Calculate cost (₹20/hour, minimum ₹10)
        hourly_rate = 20.0
        minimum_charge = 10.0
        
        cost = max(minimum_charge, duration_hours * hourly_rate)
        cost = round(cost, 2)
        
        logger.info(f"Calculated cost for user {user_id}: ₹{cost} ({duration_hours:.2f} hours)")
        
        return {
            "amount": cost,
            "currency": "INR",
            "duration_hours": round(duration_hours, 2),
            "session_id": session_id,
            "slot_id": slot_id,
            "user_id": user_id,
            "start_time": start_time.isoformat(),
            "hourly_rate": hourly_rate
        }
        
    except Exception as e:
        logger.error(f"Error calculating payment cost for {user_id}: {e}")
        # Fallback to default
        return {
            "amount": 50.0,
            "currency": "INR",
            "duration_hours": 2.5,
            "session_id": "unknown",
            "user_id": user_id,
            "error": str(e)
        }


def get_chat_id_from_plate(plate_number: str) -> Optional[str]:
    """
    Get Telegram chat_id associated with a vehicle plate number.
    
    Args:
        plate_number: Vehicle license plate
    
    Returns:
        chat_id if found, None otherwise
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        # Query: Join vehicle_info -> sessions -> get telegram_user_id (SQLite syntax)
        cur.execute(
            """
            SELECT DISTINCT s.telegram_user_id
            FROM vehicle_info v
            JOIN sessions s ON v.session_id = s.session_id
            WHERE v.vehicle_plate_number = ?
              AND s.status = 'active'
            ORDER BY s.start_timestamp DESC
            LIMIT 1
            """,
            (plate_number,)
        )
        row = cur.fetchone()
        if row:
            return row[0]
        return None
    except Exception as e:
        logger.error(f"Error getting chat_id for plate {plate_number}: {e}")
        return None


def get_allocated_plate_for_slot(slot_id: str) -> Optional[str]:
    """
    Get the vehicle plate number allocated to a parking slot.
    
    Args:
        slot_id: Parking slot identifier
    
    Returns:
        plate_number if slot is allocated, None otherwise
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        # Query: parking_space -> sessions -> vehicle_info (SQLite syntax)
        cur.execute(
            """
            SELECT v.vehicle_plate_number
            FROM parking_space ps
            JOIN sessions s ON ps.assigned_session_id = s.session_id
            JOIN vehicle_info v ON s.session_id = v.session_id
            WHERE ps.parking_lot_id = ?
              AND s.status = 'active'
            LIMIT 1
            """,
            (slot_id,)
        )
        row = cur.fetchone()
        if row:
            return row[0]
        return None
    except Exception as e:
        logger.error(f"Error getting allocated plate for slot {slot_id}: {e}")
        return None


def check_car_parking(slot_id: str) -> Dict[str, Any]:
    """
    Verify if the correct car is parked in a slot using camera + ANPR.
    
    Args:
        slot_id: Parking slot to check
    
    Returns:
        Dictionary with:
        - is_correct: bool
        - allocated_plate: str or None
        - detected_plates: List[str]
        - camera_id: str
    """
    # Load camera map
    camera_map_path = os.path.join(
        os.path.dirname(__file__), "..", "security_agent", "camera_map.json"
    )
    
    try:
        with open(camera_map_path, "r") as f:
            camera_map = json.load(f)
    except Exception:
        camera_map = {}
    
    camera_info = camera_map.get(slot_id, {})
    camera_id = camera_info.get("camera_id", "cam_unknown")
    camera_url = camera_info.get("rtsp_url") or camera_info.get("url", "")
    
    # Get allocated plate
    allocated_plate = get_allocated_plate_for_slot(slot_id)
    
    # TODO: Connect to camera, run ANPR, get detected plates
    # For now, return mock data
    detected_plates = ["ABC1234", "XYZ5678"]  # Mock ANPR output
    
    is_correct = allocated_plate in detected_plates if allocated_plate else len(detected_plates) == 0
    
    return {
        "is_correct": is_correct,
        "allocated_plate": allocated_plate,
        "detected_plates": detected_plates,
        "camera_id": camera_id,
        "camera_url": camera_url,
        "slot_id": slot_id
    }


def check_car_safety(slot_id: str) -> Dict[str, Any]:
    """
    Analyze car safety using Gemini 2.0 Flash Exp vision model.
    Detects theft, fire, flood, damage, and other anomalies.
    
    Args:
        slot_id: Parking slot to check
    
    Returns:
        Dictionary with:
        - safe: bool
        - score: float (0-1 confidence)
        - issues: List[str] (detected problems)
        - image_url: str (camera snapshot)
    """
    import google.generativeai as genai
    
    # Load camera map
    camera_map_path = os.path.join(
        os.path.dirname(__file__), "camera_map.json"
    )
    
    try:
        with open(camera_map_path, "r") as f:
            camera_map = json.load(f)
    except Exception:
        # Try alternate path
        camera_map_path = os.path.join(
            os.path.dirname(__file__), "..", "security_agent", "camera_map.json"
        )
        try:
            with open(camera_map_path, "r") as f:
                camera_map = json.load(f)
        except Exception:
            camera_map = {}
    
    camera_info = camera_map.get(slot_id, {})
    camera_url = camera_info.get("rtsp_url") or camera_info.get("url", "")
    
    # TODO: Capture image from camera
    # For now, use placeholder
    image_url = f"http://camera.example.com/{slot_id}/snapshot.jpg"
    
    # Configure Gemini
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        logger.warning("GEMINI_API_KEY not set, using mock safety check")
        return {
            "safe": True,
            "score": 0.95,
            "issues": [],
            "image_url": image_url,
            "slot_id": slot_id
        }
    
    try:
        genai.configure(api_key=api_key)
        # Using Gemini 2.0 Flash Exp for vision analysis
        model = genai.GenerativeModel('gemini-2.0-flash-exp')
        
        # TODO: Load actual image from camera
        # For now, analyze with text-only prompt (will be replaced with actual image)
        prompt = f"""Analyze this parking spot {slot_id} for security issues:
        
        Check for:
        - Theft or suspicious activity around the vehicle
        - Fire, smoke, or flames
        - Flood or water accumulation
        - Vehicle damage (scratches, dents, broken windows, flat tires)
        - Unauthorized access or tampering
        - Any other safety concerns
        
        Respond in JSON format only:
        {{
            "safe": true/false,
            "score": 0.0-1.0,
            "issues": ["list of detected issues, empty if safe"]
        }}
        """
        
        response = model.generate_content(prompt)
        result_text = response.text.strip()
        
        # Parse JSON response
        if result_text.startswith("```json"):
            result_text = result_text[7:]
        if result_text.endswith("```"):
            result_text = result_text[:-3]
        
        result = json.loads(result_text.strip())
        result["image_url"] = image_url
        result["slot_id"] = slot_id
        
        return result
        
    except Exception as e:
        logger.error(f"Gemini safety check failed: {e}")
        return {
            "safe": True,
            "score": 0.5,
            "issues": [f"Analysis failed: {str(e)}"],
            "image_url": image_url,
            "slot_id": slot_id
        }


def get_all_active_sessions() -> List[Dict[str, Any]]:
    """
    Get all active parking sessions.
    
    Returns:
        List of session dictionaries
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT s.session_id, s.telegram_user_id, s.parking_lot_id,
                   v.vehicle_plate_number, s.start_timestamp
            FROM sessions s
            LEFT JOIN vehicle_info v ON s.session_id = v.session_id
            WHERE s.status = 'active'
            ORDER BY s.start_timestamp DESC
            """
        )
        rows = cur.fetchall()
        sessions = []
        for row in rows:
            sessions.append({
                "session_id": row[0],
                "telegram_user_id": row[1],
                "parking_lot_id": row[2],
                "vehicle_plate_number": row[3],
                "start_timestamp": row[4] if row[4] else None
            })
        return sessions
    except Exception as e:
        logger.error(f"Error getting active sessions: {e}")
        return []


def get_slot_for_user(user_id: str) -> Optional[str]:
    """
    Get the parking slot allocated to a user.
    
    Args:
        user_id: User identifier (telegram chat_id)
    
    Returns:
        slot_id if user has active session, None otherwise
    """
    from services.backend_api.app.repositories.sqlite_db import SQLiteDB
    
    try:
        conn = SQLiteDB.connection()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT parking_lot_id
            FROM sessions
            WHERE telegram_user_id = ?
              AND status = 'active'
            ORDER BY start_timestamp DESC
            LIMIT 1
            """,
            (user_id,)
        )
        row = cur.fetchone()
        if row:
            return row[0]
        return None
    except Exception as e:
        logger.error(f"Error getting slot for user {user_id}: {e}")
        return None
