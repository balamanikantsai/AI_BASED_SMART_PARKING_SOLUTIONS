# Smart Parking System - Services Documentation

## Table of Contents
1. [Entrance Manager Service](#entrance-manager-service)
2. [Exit Manager Service](#exit-manager-service)
3. [Allocation Service](#allocation-service)
4. [CV Services](#cv-services)
5. [IoT Gateway](#iot-gateway)
6. [Payment Service](#payment-service)
7. [Security Agent](#security-agent)
8. [Message Bus & Adapters](#message-bus-and-adapters)

## Entrance Manager Service

### Purpose
Manages vehicle entry points to the parking facility, handling vehicle detection, license plate recognition, parking slot allocation, and boom gate control.

### Key Components

#### 1. Manager Implementation (`manager_impl.py`)
- Main class: `EntranceManager`
- Responsibilities:
  - Vehicle detection using YOLO or background subtraction
  - License plate recognition via ANPR service
  - Session creation in database
  - Parking slot allocation
  - QR code generation and display
  - Boom gate control

#### 2. Interface Definitions (`interfaces.py`)
- `ICameraManager`: Camera operations interface
- `IDisplayManager`: Display interface for QR codes
- `IBoomGateManager`: Boom gate control interface
- `IQRGenerator`: QR code generation interface
- `IEntranceManager`: Main entrance management interface

#### 3. Component Managers (`managers.py`)
- `CameraManager`: Handles live camera feeds
- `VideoCameraManager`: Test version using video files
- `DisplayManager`: Displays QR codes and information
- `BoomGateManager`: Controls entrance barriers
- `QRGenerator`: Generates Telegram bot deep links

#### 4. Runner (`run_entrance.py`)
- Entry point for running entrance operations
- Supports multiple entrances concurrently using asyncio
- Configurable via command-line arguments
- Handles errors and graceful shutdown

### Flow
1. Detect vehicle arrival
2. Capture license plate
3. Create parking session
4. Allocate parking slot
5. Generate and display QR code
6. Control boom gate

## Exit Manager Service

### Purpose
Manages vehicle exits from the parking facility, handling payment verification, vehicle recognition, and exit control.

### Components

#### 1. Manager Implementation
- Handles exit flow
- Verifies payment status
- Controls exit boom gate
- Updates session status

#### 2. Exit Flow
1. Detect vehicle at exit
2. Read license plate
3. Check payment status
4. Allow/deny exit based on payment
5. Update session on exit

## Allocation Service

### Purpose
Manages parking slot allocation and tracking.

### Components

#### 1. Interfaces (`interfaces.py`)
- `IAllocationService`
  - `allocate_lot`: Finds and assigns empty slots
  - `parked`: Marks slots as occupied
  - `left`: Releases slots when vehicles leave

#### 2. Implementation
- Maintains slot status (available, assigned, occupied)
- Handles allocation strategies
- Updates slot assignments

## CV Services

### Purpose
Provides computer vision capabilities including ANPR and face recognition.

### Components

#### 1. ANPR Service
- License plate detection
- OCR for plate number extraction
- Confidence scoring

#### 2. Face Recognition
- Face detection
- Feature extraction
- Face matching

## IoT Gateway

### Purpose
Manages communication with IoT devices in the parking system.

### Components

#### 1. Gateway Implementation
- MQTT communication
- Device status monitoring
- Command routing

#### 2. Ultrasonic Manager
- Manages ultrasonic sensors
- Tracks parking space occupancy

## Payment Service

### Purpose
Handles payment processing and verification.

### Components

#### 1. UPI Service
- Payment initiation
- Status tracking
- Payment verification

#### 2. Interfaces
- Payment processing interface
- Payment status checking
- Receipt generation

## Security Agent

### Purpose
Manages security-related features and monitoring.

### Components

#### 1. Camera Management
- Security camera feeds
- Motion detection
- Incident recording

## Message Bus and Adapters

### Purpose
Facilitates communication between different services and external systems.

### Components

#### 1. Message Bus
- Event routing
- Service communication
- Message queuing

#### 2. Adapters
- MQTT Bridge: IoT device communication
- Telegram Adapter: User communication
- External system integration

### Technology Stack
- Python 3.9+
- OpenCV for computer vision
- YOLO for object detection
- PostgreSQL for data storage
- MQTT for IoT communication
- Asyncio for concurrent operations

### Common Design Patterns
1. Factory Pattern (Manager creation)
2. Interface-based design
3. Dependency Injection
4. Event-driven architecture
5. Asynchronous operations

### Testing Strategy
1. Unit tests for individual components
2. Integration tests for service interactions
3. Mock objects for external dependencies
4. Video files for camera testing
5. Stub implementations for development

### Configuration
- JSON-based configuration
- Environment variable support
- Runtime configuration options
- Service-specific settings

### Error Handling
- Graceful degradation
- Automatic retry mechanisms
- Comprehensive logging
- Status monitoring