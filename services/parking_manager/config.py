"""
Configuration for Parking Manager Service
"""
import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass
class RabbitMQConfig:
    """RabbitMQ broker configuration"""
    host: str = "localhost"
    port: int = 5672
    username: str = "guest"
    password: str = "guest"
    queue_name: str = "parking_events"
    exchange: str = ""  # Use default exchange
    routing_key: str = "parking_events"
    

@dataclass
class DatabaseConfig:
    """PostgreSQL database configuration"""
    host: str = "localhost"
    port: int = 5432
    database: str = "parking_db"
    user: str = "postgres"
    password: str = "admin"
    
    @property
    def connection_string(self) -> str:
        """Get psycopg2 connection string with URL-encoded password"""
        from urllib.parse import quote_plus
        encoded_password = quote_plus(self.password)
        return (
            f"host={self.host} "
            f"port={self.port} "
            f"dbname={self.database} "
            f"user={self.user} "
            f"password={encoded_password}"
        )


@dataclass
class FaceTrackingConfig:
    """Face tracking parameters"""
    duration_seconds: int = 15  # Track faces for 15 seconds
    fps: int = 3  # Process 3 frames per second
    region_enlargement_factor: float = 1.5  # Enlarge car bbox by 50%
    

@dataclass
class ThreadPoolConfig:
    """Thread pool configuration"""
    max_workers: int = 10  # Handle 10 parallel parking events
    

@dataclass
class ParkingManagerConfig:
    """Complete parking manager configuration"""
    rabbitmq: RabbitMQConfig
    database: DatabaseConfig
    face_tracking: FaceTrackingConfig
    thread_pool: ThreadPoolConfig
    camera_map_file: str = "camera_map.json"
    

@lru_cache()
def get_config() -> ParkingManagerConfig:
    """Get parking manager configuration (cached)"""
    return ParkingManagerConfig(
        rabbitmq=RabbitMQConfig(),
        database=DatabaseConfig(),
        face_tracking=FaceTrackingConfig(),
        thread_pool=ThreadPoolConfig(),
        camera_map_file=os.path.join(
            os.path.dirname(__file__), 
            "camera_map.json"
        )
    )
