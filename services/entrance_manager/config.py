"""Configuration management for entrance manager."""
from __future__ import annotations

import os
import urllib.parse
from dataclasses import dataclass
from functools import lru_cache


@dataclass
class DatabaseConfig:
    """Database configuration"""
    host: str = "127.0.0.1"
    port: int = 5432
    database: str = "parking_db"
    username: str = "parking_manager"
    password: str = "Parking@7812"
    
    @property
    def connection_string(self) -> str:
        # URL-encode the password to handle special characters
        encoded_password = urllib.parse.quote(self.password, safe='')
        return f"postgresql://{self.username}:{encoded_password}@{self.host}:{self.port}/{self.database}"


@dataclass
class EntranceConfig:
    """Entrance manager configuration"""
    database: DatabaseConfig
    
    # Environment
    environment: str = "development"


def load_config() -> EntranceConfig:
    """Load configuration from environment variables"""
    return EntranceConfig(
        database=DatabaseConfig(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "parking_db"),
            username=os.getenv("DB_USER", "parking_manager"),
            password=os.getenv("DB_PASSWORD", "Parking@7812")
        ),
        environment=os.getenv("ENVIRONMENT", "development")
    )


@lru_cache(maxsize=1)
def get_config() -> EntranceConfig:
    """Get cached configuration instance"""
    return load_config()
