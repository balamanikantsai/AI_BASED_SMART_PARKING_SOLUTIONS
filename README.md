# 🅿️ Multi-Agent Smart Parking Framework v2.0

A **professional-grade** Smart Parking system built with **SOLID principles**, **design patterns**, and **clean architecture**. This system automates parking lot management including entry/exit control, slot allocation, IoT integration, security monitoring, and automated payments.

## 🏗️ Architecture Overview

### Core Principles Applied
- **Single Responsibility Principle**: Each class has one reason to change
- **Open/Closed Principle**: Extensible without modifying existing code
- **Liskov Substitution Principle**: Proper inheritance hierarchies
- **Interface Segregation Principle**: Small, focused interfaces
- **Dependency Inversion Principle**: Depend on abstractions, not concretions

### Design Patterns Used
- **Repository Pattern**: Data access abstraction
- **Strategy Pattern**: Pluggable slot allocation algorithms
- **Observer Pattern**: Event-driven sensor processing
- **Command Pattern**: IoT operations with undo capability
- **Factory Pattern**: Service and gateway creation
- **Dependency Injection**: Loose coupling between components

## 📁 Project Structure

```
services/
├── backend_api/           # FastAPI backend with clean architecture
│   ├── app/
│   │   ├── domain/        # Domain entities, value objects, events
│   │   │   ├── models.py      # Session, ParkingSlot, Value Objects
│   │   │   └── events.py      # Domain events
│   │   ├── repositories/  # Data access layer
│   │   │   ├── interfaces.py    # Repository contracts
│   │   │   └── memory_repository.py  # In-memory implementation
│   │   ├── services/      # Business logic layer
│   │   │   ├── interfaces.py      # Service contracts
│   │   │   ├── implementations.py # Service implementations
│   │   │   ├── strategies.py      # Allocation strategies
│   │   │   └── events.py          # Event handlers
│   │   ├── middleware/    # Cross-cutting concerns
│   │   │   └── error_handling.py # Centralized error handling
│   │   ├── container.py   # Dependency injection container
│   │   ├── config.py      # Configuration management
│   │   ├── exceptions.py  # Custom exceptions
│   │   ├── main.py        # FastAPI application
│   │   └── schemas.py     # Pydantic models
├── iot_gateway/          # IoT integration with patterns
│   ├── gateway.py        # Full-featured IoT gateway
│   └── gateway_stub.py   # Original stub
├── [other services...]   # Other microservices (stubs)
scripts/
├── dev_simulation.py     # Comprehensive end-to-end testing
infra/
├── .env.example          # Environment configuration
docs/
├── API.md               # API documentation
```

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- PowerShell (Windows)

### Setup and Run

```powershell
# 1. Create virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r .\services\backend_api\requirements.txt

# 3. Start the backend (Terminal 1)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir .\services\backend_api

# 4. Run comprehensive simulation (Terminal 2)
.\.venv\Scripts\Activate.ps1
python .\scripts\dev_simulation.py
```

## 🔧 Key Features

### 🎯 Domain-Driven Design
- **Value Objects**: `PlateNumber`, `FaceId`, `Money` with validation
- **Entities**: `Session`, `ParkingSlot` with business rules
- **Aggregates**: Session as aggregate root
- **Domain Events**: Event-driven architecture

### 🔄 Flexible Slot Allocation
Multiple strategies available via Strategy pattern:
- `FirstAvailableStrategy`: Simple first-come allocation
- `ClosestToEntranceStrategy`: Distance-based allocation
- `AccessibilityPriorityStrategy`: Accessibility-first allocation
- `EVChargingPriorityStrategy`: EV charging station priority
- `OptimalAllocationStrategy`: Multi-factor optimization

### 🛡️ Comprehensive Security
- Face recognition with authorized user lists
- Security violation detection and alerts
- Audit logging for all operations
- Custom exception handling with error codes

### 🔌 IoT Integration
Advanced IoT gateway with:
- **Command Pattern**: Reversible operations
- **Observer Pattern**: Event-driven sensor processing
- **Strategy Pattern**: Pluggable sensor processors
- Support for ultrasonic, camera, motion sensors

### 💳 Payment Integration
- UPI payment link generation
- Configurable billing strategies
- Payment confirmation and slot release
- Refund processing capabilities

## 📡 API Endpoints

### Core Operations
- `POST /api/v1/entry` - Vehicle entry with ANPR
- `POST /api/v1/telegram/connect` - Link Telegram bot
- `POST /api/v1/allocate` - Smart slot allocation
- `POST /api/v1/iot/occupancy` - IoT sensor updates
- `POST /api/v1/validate/slot` - Slot occupancy validation
- `POST /api/v1/security/faces` - Register authorized faces
- `POST /api/v1/exit/start` - Exit billing calculation
- `POST /api/v1/exit/verify` - Face verification for exit
- `POST /api/v1/payment/confirm` - Payment confirmation

### Error Handling
- Standardized error responses with error codes
- Request/response logging
- Comprehensive exception hierarchy

## 🔧 Configuration

Environment variables in `.env`:

```bash
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=parking_system
DB_USER=postgres
DB_PASSWORD=password

# API
API_HOST=0.0.0.0
API_PORT=8000
DEBUG=false

# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token

# Payment
PAYEE_UPI_VPA=parking@yourupi
HOURLY_RATE_CENTS=5000

# Security
FACE_THRESHOLD=0.8
MAX_UNAUTHORIZED_ATTEMPTS=3

# IoT
MQTT_BROKER=localhost
MQTT_PORT=1883
```

## 🧪 Testing

The simulation script tests:
- ✅ Normal parking flow
- ✅ Security scenarios (unauthorized access)
- ✅ Error conditions and validation
- ✅ Payment processing
- ✅ Face recognition workflows

```powershell
python .\scripts\dev_simulation.py
```

## 🔄 Extending the System

### Adding New Allocation Strategy
```python
class CustomAllocationStrategy(ISlotAllocationStrategy):
    def choose_slot(self, available_slots: List[ParkingSlot], session: Session) -> ParkingSlot:
        # Your custom logic here
        return best_slot
```

### Adding New Event Handler
```python
class CustomEventHandler(IEventObserver):
    async def handle(self, event: DomainEvent) -> None:
        # Handle specific events
        pass
```

### Adding New Repository
```python
class PostgreSQLSessionRepository(ISessionRepository):
    # Implement PostgreSQL persistence
    pass
```

## 🚀 Production Deployment

### Database Migration
Replace in-memory repositories with:
- PostgreSQL for primary data
- Redis for caching and sessions
- InfluxDB for IoT sensor data

### Service Scaling
- Deploy backend as containerized microservice
- Add API Gateway (Traefik/Kong)
- Implement message queues (RabbitMQ/Apache Kafka)
- Add service discovery (Consul/etcd)

### Monitoring
- Application metrics (Prometheus)
- Distributed tracing (Jaeger)
- Centralized logging (ELK Stack)
- Health checks and alerting

## 🔒 Security Considerations

- Input validation on all endpoints
- Rate limiting and DDoS protection
- Secure face embedding storage (no raw images)
- Audit trails for all operations
- GDPR compliance for personal data

## 🤝 Contributing

This architecture supports easy extension:
1. Implement new interfaces
2. Register in dependency container
3. Add tests in simulation script
4. Update documentation

## 📝 License

MIT License - See LICENSE file for details

---

Built with ❤️ using **SOLID principles** and **clean architecture**
