"""
Database manager for PostgreSQL operations.
"""
import psycopg2
from psycopg2 import pool
import numpy as np
from typing import List, Dict, Optional
import logging
import os
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manager for PostgreSQL database operations."""
    
    def __init__(self, host: str = None, port: int = None, database: str = None,
                 user: str = None, password: str = None, pool_size: int = 5):
        """Initialize database connection pool."""
        self.host = host or os.getenv('DB_HOST', 'localhost')
        self.port = port or int(os.getenv('DB_PORT', 5432))
        self.database = database or os.getenv('DB_NAME', 'parking_db')
        self.user = user or os.getenv('DB_USER', 'postgres')
        self.password = password or os.getenv('DB_PASSWORD', '')
        
        try:
            self.connection_pool = psycopg2.pool.SimpleConnectionPool(
                1, pool_size,
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            logger.info(f"Database connection pool created (size={pool_size})")
        except Exception as e:
            logger.error(f"Failed to create database connection pool: {e}")
            raise
    
    def get_connection(self):
        """Get connection from pool."""
        return self.connection_pool.getconn()
    
    def return_connection(self, conn):
        """Return connection to pool."""
        self.connection_pool.putconn(conn)
    
    def get_slot_coordinates(self, camera_id: str) -> List[Dict[str, any]]:
        """Get all parking slot coordinates for a camera."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT slot_id, coordinate_x, coordinate_y
                FROM parking_lot_coordinates
                WHERE camera_id = %s
            """, (camera_id,))
            
            rows = cursor.fetchall()
            coordinates = [
                {'slot_id': row[0], 'coordinate_x': row[1], 'coordinate_y': row[2]}
                for row in rows
            ]
            cursor.close()
            return coordinates
        except Exception as e:
            logger.error(f"Failed to get slot coordinates: {e}")
            return []
        finally:
            self.return_connection(conn)
    
    def insert_slot_coordinate(self, camera_id: str, slot_id: str, 
                              coordinate_x: int, coordinate_y: int) -> bool:
        """Insert or update parking slot coordinate."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO parking_lot_coordinates (camera_id, slot_id, coordinate_x, coordinate_y)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (camera_id, slot_id) 
                DO UPDATE SET coordinate_x = EXCLUDED.coordinate_x, 
                             coordinate_y = EXCLUDED.coordinate_y
            """, (camera_id, slot_id, coordinate_x, coordinate_y))
            
            conn.commit()
            cursor.close()
            logger.info(f"Slot coordinate saved: {camera_id}/{slot_id} at ({coordinate_x}, {coordinate_y})")
            return True
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to insert slot coordinate: {e}")
            return False
        finally:
            self.return_connection(conn)
    
    def get_session_by_slot(self, slot_id: str) -> Optional[Dict[str, any]]:
        """Get active parking session for a slot."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT session_id, vehicle_number, entry_time, status
                FROM sessions
                WHERE slot_id = %s AND status = 'active'
                ORDER BY entry_time DESC
                LIMIT 1
            """, (slot_id,))
            
            row = cursor.fetchone()
            cursor.close()
            
            if row:
                return {
                    'session_id': row[0],
                    'vehicle_number': row[1],
                    'entry_time': row[2],
                    'status': row[3]
                }
            return None
        except Exception as e:
            logger.error(f"Failed to get session by slot: {e}")
            return None
        finally:
            self.return_connection(conn)
    
    def get_face_embeddings_by_session(self, session_id: str) -> List[np.ndarray]:
        """Get all face embeddings for a parking session (whitelist)."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT face_embedding
                FROM people_info
                WHERE session_id = %s AND face_embedding IS NOT NULL
            """, (session_id,))
            
            rows = cursor.fetchall()
            cursor.close()
            
            embeddings = []
            for row in rows:
                if row[0]:
                    embedding = np.frombuffer(row[0], dtype=np.float32)
                    embeddings.append(embedding)
            
            logger.debug(f"Retrieved {len(embeddings)} face embeddings for session {session_id}")
            return embeddings
        except Exception as e:
            logger.error(f"Failed to get face embeddings: {e}")
            return []
        finally:
            self.return_connection(conn)
    
    def insert_intrusion_alert(self, camera_id: str, slot_id: str, session_id: str,
                              person_id: str, alert_type: str, description: str,
                              distance_analysis: str, behavior_analysis: str,
                              risk_level: str) -> bool:
        """Insert intrusion alert into database."""
        conn = self.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO anomaly_alert 
                (camera_id, slot_id, session_id, person_id, alert_type, description,
                 distance_analysis, behavior_analysis, risk_level, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'active')
            """, (camera_id, slot_id, session_id, person_id, alert_type, description,
                  distance_analysis, behavior_analysis, risk_level))
            
            conn.commit()
            cursor.close()
            logger.info(f"Intrusion alert inserted for {camera_id}/{slot_id}")
            return True
        except Exception as e:
            conn.rollback()
            logger.error(f"Failed to insert intrusion alert: {e}")
            return False
        finally:
            self.return_connection(conn)
