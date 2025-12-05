"""Implementation of the Allocation Service."""

from __future__ import annotations
import logging
from typing import Optional

import psycopg2
from psycopg2.extras import DictCursor

from .interfaces import IAllocationService


class PostgresAllocationService(IAllocationService):
    """PostgreSQL-based implementation of the Allocation Service."""
    
    def __init__(self):
        """Initialize the allocation service with default database connection."""
        self.connection_params = {
            'dbname': 'parking_db',
            'user': "parking_manager",
            'password': "Parking@7812",
            'host': "127.0.0.1",
            'port': '5432'
        }
        self.logger = logging.getLogger(__name__)

    def _get_connection(self):
        """Get a connection to the PostgreSQL database."""
        return psycopg2.connect(**self.connection_params)

    def allocate_lot(self, session_id: str) -> Optional[str]:
        """Find first empty parking lot and assign it to the session."""
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=DictCursor) as cur:
                    # First, check if this session already has an allocation
                    cur.execute(
                        "SELECT slot_id FROM parking_slot WHERE assigned_session_id = %s",
                        (session_id,)
                    )
                    if cur.fetchone():
                        self.logger.warning(f"Session {session_id} already has an allocated slot")
                        return None

                    # Find the first available slot and assign it
                    cur.execute("""
                        UPDATE parking_slot 
                        SET status = 'assigned', assigned_session_id = %s
                        WHERE slot_id = (
                            SELECT slot_id 
                            FROM parking_slot 
                            WHERE status = 'available' 
                            ORDER BY slot_id 
                            LIMIT 1
                            FOR UPDATE SKIP LOCKED
                        )
                        RETURNING slot_id
                    """, (session_id,))
                    
                    result = cur.fetchone()
                    if result:
                        lot_id = result['lot_id']
                        self.logger.info(f"Allocated lot {lot_id} to session {session_id}")
                        return lot_id
                    else:
                        self.logger.warning("No available parking lots found")
                        return None

        except Exception as e:
            self.logger.error(f"Error allocating parking lot: {str(e)}")
            raise

    def parked(self, session_id: str) -> None:
        """Mark the lot associated with session as occupied."""
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=DictCursor) as cur:
                    cur.execute("""
                        UPDATE parking_slot 
                        SET status = 'occupied'
                        WHERE assigned_session_id = %s AND status = 'assigned'
                        RETURNING slot_id
                    """, (session_id,))
                    
                    if cur.fetchone():
                        self.logger.info(f"Marked lot for session {session_id} as occupied")
                    else:
                        self.logger.warning(f"No assigned lot found for session {session_id}")
                        raise ValueError(f"No assigned lot found for session {session_id}")

        except Exception as e:
            self.logger.error(f"Error marking lot as occupied: {str(e)}")
            raise

    def left(self, session_id: str) -> None:
        """Mark the lot associated with session as available."""
        try:
            with self._get_connection() as conn:
                with conn.cursor(cursor_factory=DictCursor) as cur:
                    cur.execute("""
                        UPDATE parking_slot 
                        SET status = 'available', assigned_session_id = NULL
                        WHERE assigned_session_id = %s AND status = 'occupied'
                        RETURNING slot_id
                    """, (session_id,))
                    
                    if cur.fetchone():
                        self.logger.info(f"Marked lot for session {session_id} as available")
                    else:
                        self.logger.warning(f"No occupied lot found for session {session_id}")
                        raise ValueError(f"No occupied lot found for session {session_id}")

        except Exception as e:
            self.logger.error(f"Error marking lot as available: {str(e)}")
            raise