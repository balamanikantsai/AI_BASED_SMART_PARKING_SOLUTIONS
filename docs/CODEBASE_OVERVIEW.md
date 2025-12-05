# Codebase Overview

A guided walkthrough of every file/folder in this repository and how it fits into the Multi‑Agent Smart Parking Framework. Use this as the map when navigating or extending the system.

---

## Root

- `README.md`: Project landing doc. Architecture overview, features, quick start, extension points.
- `demo_multi_part_system.py`: Narrative demo printing the multi‑part architecture (Entrance → Core → Exit) and integration points.
- `test_entrance_manager.py`: Standalone async test for the Entrance Manager service verifying camera detection, driver verification, QR generation, and Telegram link flow.

### `scripts/`
- `dev_simulation.py`: End‑to‑end simulation hitting the FastAPI backend. Exercises normal flow, security scenarios, and error cases.
- `entrance_simulation.py`: HTTP client simulation focused on the entrance workflow endpoints (health/process/connect) when exposed.

### `docs/`
- `API.md`: Short list of HTTP endpoints under `/api/v1` with request/response shapes.
- `CODEBASE_OVERVIEW.md` (this file): File‑by‑file documentation of the repository.

### `infra/`
- Placeholder for infrastructure/configuration artifacts (environment, deployment, IaC). Populated as you productionize the stack.

---

## Services Workspace (`services/`)
This monorepo style folder contains all service modules that cooperate to deliver the parking system.

### 1) Backend API (`services/backend_api/`)
FastAPI service implementing the core parking domain (sessions, slots, allocation, exit, payments).

- `requirements.txt`: Python dependencies for the backend (FastAPI, Uvicorn, Pydantic, etc.). Install these into the virtualenv.

#### `app/`
- `__init__.py`: Package marker.
- `main.py`: FastAPI app definition, CORS, exception mappers, and HTTP routes. Wires request models to service layer via DI container.
- `config.py`: Runtime configuration (env, constants). Expand for real env var parsing.
- `container.py`: Simple dependency injection provider. Resolves interfaces to concrete implementations.
- `exceptions.py`: Typed exception hierarchy used across services and HTTP handlers.
- `schemas.py`: Pydantic request/response DTOs exposed by HTTP API.

##### Domain (`app/domain/`)
- `models.py`: Domain objects.
  - Value objects: `PlateNumber`, `FaceId`, `Money` with validation.
  - Entities: `Session`, `ParkingSlot` with domain rules and state.
  - Enums: `SessionStatus`, `SlotStatus`.
- `events.py`: Domain event types (e.g., occupancy updates) supporting event‑driven flows.

##### Repositories (`app/repositories/`)
- `interfaces.py`: Abstractions for `ISessionRepository`, `IParkingSlotRepository`.
- `memory_repository.py`: In‑memory implementations for development/simulation.

##### Services (`app/services/`)
- `interfaces.py`: Contracts for application services: entry, allocation, security, exit, payments, telegram.
- `implementations.py`: Concrete service logic implementing business rules using repositories and strategies.
- `strategies.py`: Slot allocation strategies (first available, distance, accessibility, EV, optimal).(suvarcala changes here).
- `events.py`: Application‑level event observers and handlers (bridge to IoT and other subsystems).

##### Middleware (`app/middleware/`)
- `error_handling.py`: Cross‑cutting error mapping and logging utilities.

### 2) Entrance Manager (`services/entrance_manager/`)
Specialized service handling the physical entrance workflow (ANPR + face, driver validation, QR + Telegram linking, readiness for allocation). Designed to run independently or be embedded behind the backend API.

- `api.py`: FastAPI router exposing entrance‑specific endpoints when mounted (e.g., `/api/v1/entrance/*`).
- `entrance_service.py`: Core orchestration. Steps: camera capture → driver verification → QR link generation → Telegram connect → mark ready.
  - Types: `VehicleEntry` aggregate and `EntryStatus` state machine.
  - Interfaces: `IVehicleDriverRepository`, `IEntryRepository`, `ICameraService`, `IDriverVerificationService`, `IQRCodeService`, `ITelegramBotService`.
  - Orchestrator: `EntranceManagerService` with async methods `process_vehicle_at_entrance`, `handle_telegram_connection`, `get_entries_ready_for_allocation`.
- `implementations.py`: In‑memory/dev implementations.
  - `InMemoryVehicleDriverRepository`: Plate→authorized driver map.
  - `InMemoryEntryRepository`: Persistence for entrance entries with status filters.
  - `MockCameraService`: Deterministic queue of (plate, face) to simulate camera detections.
  - `DriverVerificationService`: Cross‑checks detected face vs. registered driver for the plate.
  - `QRCodeService`: Generates base64 PNG QR payloads to deliver Telegram deep links.
  - `MockTelegramBotService`: Simulates messages/notifications during linking and readiness.

### 3) Computer Vision Service Stubs (`services/cv_services/`)
Abstractions for future real models and integrations.
- `anpr/service_stub.py`: Plate recognition placeholder API.
- `face/service_stub.py`: Face recognition placeholder API.

### 4) IoT Gateway (`services/iot_gateway/`)
Gateway implementing IoT patterns for parking sensors and actuators.
- `gateway.py`: Full gateway with Observer/Command/Strategy patterns for sensor processing and gate/LED control.
- `gateway_stub.py`: Minimal stub version used earlier.

### 5) Payments (`services/payments/`)
- `upi_stub.py`: UPI payment link/QR generator mock for demo flows.

### 6) Telegram Bot (`services/telegram_bot/`)
- `bot_stub.py`: Simulated Telegram bot interactions; in a real deployment this is a standalone bot service.

### 7) Agents (`services/agents/`)
- `orchestrator.py`: Room for higher‑level orchestration across services/agents (e.g., coordinating traffic optimization across lots). Currently a placeholder to evolve.

---

## How Things Work Together

1. Camera detects vehicle and driver at entrance (Entrance Manager).
2. Entrance Manager verifies driver and generates QR to link Telegram.
3. Once linked, the core Backend API takes over for slot allocation and management.
4. IoT Gateway updates occupancy and actuates hardware events.
5. On exit, billing is calculated and payment confirmed; gate opens.

---

## Developer Tips

- Run backend API:
```powershell
C:/Users/perso/OneDrive/Documents/Capstone/.venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --app-dir .\services\backend_api
```
- Run full system simulation:
```powershell
C:/Users/perso/OneDrive/Documents/Capstone/.venv/Scripts/python.exe .\scripts\dev_simulation.py
```
- Run entrance manager standalone test:
```powershell
C:/Users/perso/OneDrive/Documents/Capstone/.venv/Scripts/python.exe .\test_entrance_manager.py
```

---

## Extending the Codebase

- Add real CV backends by replacing `cv_services/*/service_stub.py` and wiring into `entrance_manager`.
- Swap `memory_repository.py` with database implementations; register them in `container.py`.
- Add new allocation strategies in `app/services/strategies.py` and select via config.
- Promote the entrance `api.py` to its own microservice if desired; expose via gateway.

---

If something looks off or you want deeper docs on a module, tell me which area and I’ll expand it with sequence diagrams and example flows.
