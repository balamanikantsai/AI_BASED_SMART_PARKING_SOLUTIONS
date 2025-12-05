# Configuration management following best practices
import os
from typing import Optional
from dataclasses import dataclass
from functools import lru_cache
import urllib.parse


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
        # URL-encode the password to handle special characters like @ in Parking@7812
        encoded_password = urllib.parse.quote(self.password, safe='')
        return f"postgresql://{self.username}:{encoded_password}@{self.host}:{self.port}/{self.database}"


@dataclass
class APIConfig:
    """API configuration"""
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    cors_origins: list = None
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]


@dataclass
class TelegramConfig:
    """Telegram bot configuration"""
    bot_token: str = ""
    bot_username: str = ""
    webhook_url: Optional[str] = None


@dataclass
class PaymentConfig:
    """Payment system configuration"""
    upi_payee_vpa: str = "parking@exampleupi"
    hourly_rate_cents: int = 5000  # 50 INR per hour
    currency: str = "INR"


@dataclass
class GeminiConfig:
    """Google Gemini API configuration for AI agents"""
    api_key: str = ""
    model: str = "gemini-1.5-flash"  # Default model


@dataclass
class SecurityConfig:
    """Security configuration"""
    face_recognition_threshold: float = 0.8
    max_unauthorized_attempts: int = 3
    alert_timeout_minutes: int = 5


@dataclass
class IoTConfig:
    """IoT configuration"""
    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: Optional[str] = None
    mqtt_password: Optional[str] = None
    sensor_timeout_seconds: int = 60


@dataclass
class MongoConfig:
    """MongoDB configuration"""
    uri: str = "mongodb://localhost:27017"
    db_name: str = "smart_parking"
    chat_collection: str = "chat"


@dataclass
class FaceDBConfig:
    """Face database (folder-based) configuration"""
    # Default to backend_api/data/face_db relative to this file
    path: str = str(
        (os.path.join(os.path.dirname(__file__), "data", "face_db")).replace("\\", "/")
    )


@dataclass
class AppConfig:
    """Main application configuration"""
    database: DatabaseConfig
    api: APIConfig
    telegram: TelegramConfig
    payment: PaymentConfig
    security: SecurityConfig
    iot: IoTConfig
    mongo: MongoConfig
    face_db: FaceDBConfig
    gemini: GeminiConfig
    
    # Environment
    environment: str = "development"
    log_level: str = "INFO"


def load_config() -> AppConfig:
    """Load configuration from environment variables"""
    return AppConfig(
        database=DatabaseConfig(
            host=os.getenv("DB_HOST", "127.0.0.1"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.getenv("DB_NAME", "parking_db"),
            username=os.getenv("DB_USER", "parking_manager"),
            password=os.getenv("DB_PASSWORD", "Parking@7812")
        ),
        api=APIConfig(
            host=os.getenv("API_HOST", "0.0.0.0"),
            port=int(os.getenv("API_PORT", "8000")),
            debug=os.getenv("DEBUG", "false").lower() == "true",
            cors_origins=os.getenv("CORS_ORIGINS", "*").split(",")
        ),
        telegram=TelegramConfig(
            bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            bot_username=os.getenv("TELEGRAM_BOT_USERNAME", ""),
            webhook_url=os.getenv("TELEGRAM_WEBHOOK_URL")
        ),
        payment=PaymentConfig(
            upi_payee_vpa=os.getenv("PAYEE_UPI_VPA") or os.getenv("UPI_VPA", "parking@exampleupi"),
            hourly_rate_cents=int(os.getenv("HOURLY_RATE_CENTS", "5000")),
            currency=os.getenv("CURRENCY", "INR")
        ),
        security=SecurityConfig(
            face_recognition_threshold=float(os.getenv("FACE_THRESHOLD", "0.8")),
            max_unauthorized_attempts=int(os.getenv("MAX_UNAUTHORIZED_ATTEMPTS", "3")),
            alert_timeout_minutes=int(os.getenv("ALERT_TIMEOUT_MINUTES", "5"))
        ),
        iot=IoTConfig(
            mqtt_broker=os.getenv("MQTT_BROKER") or os.getenv("MQTT_HOST", "localhost"),
            mqtt_port=int(os.getenv("MQTT_PORT", "1883")),
            mqtt_username=os.getenv("MQTT_USERNAME"),
            mqtt_password=os.getenv("MQTT_PASSWORD"),
            sensor_timeout_seconds=int(os.getenv("SENSOR_TIMEOUT_SECONDS", "60"))
        ),
        mongo=MongoConfig(
            uri=os.getenv("MONGO_URI", "mongodb://localhost:27017"),
            db_name=os.getenv("MONGO_DB", "smart_parking"),
            chat_collection=os.getenv("MONGO_CHAT_COLLECTION", "chat"),
        ),
        face_db=FaceDBConfig(
            path=os.getenv("FACE_DB_DIR", (
                os.path.join(os.path.dirname(__file__), "data", "face_db")
            )),
        ),
        gemini=GeminiConfig(
            api_key=os.getenv("GEMINI_API_KEY", ""),
            model=os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        ),
        environment=os.getenv("ENVIRONMENT", "development"),
        log_level=os.getenv("LOG_LEVEL", "INFO")
    )


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """Get cached configuration instance"""
    return load_config()