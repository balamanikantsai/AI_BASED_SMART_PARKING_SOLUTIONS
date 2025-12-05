# Entrance Manager Service - Detailed Documentation

## Overview
The Entrance Manager Service is responsible for handling vehicle entries into the parking facility. It orchestrates multiple components to detect vehicles, recognize license plates, create parking sessions, and control access.

## Directory Structure
```
services/
└── entrance_manager/
    ├── __init__.py
    ├── config.py           # Configuration management
    ├── interfaces.py       # Abstract interfaces
    ├── manager_impl.py     # Main implementation
    ├── managers.py         # Component implementations
    ├── models.py          # Data models
    ├── run_entrance.py    # Entry point
    └── entrances.json     # Configuration file
```

## Components Detail

### 1. Configuration (`config.py`)
```python
@dataclass
class DatabaseConfig:
    host: str = "127.0.0.1"
    port: int = 5432
    database: str = "parking_db"
    username: str = "parking_manager"
    password: str = "Parking@7812"
    
    @property
    def connection_string(self) -> str:
        encoded_password = urllib.parse.quote(self.password, safe='')
        return f"postgresql://{self.username}:{encoded_password}@{self.host}:{self.port}/{self.database}"
```
- Manages database connection settings
- Environment variable support
- Connection string generation

### 2. Interfaces (`interfaces.py`)
```python
class ICameraManager(ABC):
    @abstractmethod
    def connect(self) -> None: ...
    
    @abstractmethod
    def get_current_frame(self): ...
    
    @abstractmethod
    def record_clip(self, duration_sec: int, output_path: Optional[str] = None) -> str: ...
    
    @abstractmethod
    def release(self) -> None: ...

class IDisplayManager(ABC):
    @abstractmethod
    def show_qr(self, url: str, session_id: int, slot_id: Optional[str]) -> None: ...

class IBoomGateManager(ABC):
    @abstractmethod
    def raise_barrier(self) -> None: ...
    
    @abstractmethod
    def lower_barrier(self) -> None: ...
    
    @abstractmethod
    def open_and_close_after_delay(self, delay_sec: int) -> None: ...
```
Defines core interfaces for:
- Camera operations
- Display management
- Boom gate control
- QR code generation

### 3. Manager Implementation (`manager_impl.py`)
```python
class EntranceManager:
    def __init__(self,
                 camera: ICameraManager,
                 display: IDisplayManager,
                 gate: IBoomGateManager,
                 qr: IQRGenerator,
                 *,
                 stop_timeout_sec: int = 30,
                 qr_display_duration_sec: int = 10):
        # Initialize components...

    def _wait_for_vehicle_stop(self, cam: ICameraManager, timeout_sec: int | None = None) -> bool:
        # Vehicle detection logic using YOLO or background subtraction
        # Returns True when vehicle is detected and stationary

    async def process_next_vehicle(self) -> Dict[str, Any]:
        # Main processing flow:
        # 1. Detect vehicle
        # 2. Read license plate
        # 3. Create session
        # 4. Allocate slot
        # 5. Show QR
        # 6. Control gate
```

#### Vehicle Detection Details
- Primary Method: YOLO model
  - Classes: [2, 3, 5, 7] (car, motorcycle, bus, truck)
  - Confidence threshold: 0.25
  - Input size: 640x640
- Fallback Method: Background Subtraction
  - Uses OpenCV's MOG2 background subtractor
  - ROI: Lower 60% of frame
  - Morphological operations for noise reduction

#### Stop Detection Algorithm
1. Sample frames at 4 FPS
2. Detect vehicle bounding box
3. Check conditions:
   - Box area ≥ 30% of frame
   - Centroid movement < 1% of frame size
   - 4 consecutive stationary frames

### 4. Component Managers (`managers.py`)

#### Camera Manager
```python
class CameraManager(ICameraManager):
    def __init__(self, url: str):
        self.url = url
        self.cap: Optional[cv2.VideoCapture] = None

    def connect(self) -> None:
        self.cap = cv2.VideoCapture(self.url)
        if not self.cap or not self.cap.isOpened():
            raise RuntimeError(f"Failed to open camera: {self.url}")
```

#### Video Camera Manager (Testing)
```python
class VideoCameraManager(ICameraManager):
    def __init__(self, video_path: str):
        self.video_path = video_path
        self.cap: Optional[cv2.VideoCapture] = None

    def get_current_frame(self):
        # Loops video when it ends
```

#### Display Manager
```python
class DisplayManager(IDisplayManager):
    def show_qr(self, url: str, session_id: int, slot_id: Optional[str]) -> None:
        print("==== DISPLAY ====")
        print(f"Session: {session_id}")
        if slot_id:
            print(f"Allocated Slot: {slot_id}")
        print(f"QR URL: {url}")
```

#### Boom Gate Manager
```python
class BoomGateManager(IBoomGateManager):
    def open_and_close_after_delay(self, delay_sec: int) -> None:
        print(f"[BoomGate] Opening for {delay_sec} seconds...")
        self.raise_barrier()
        time.sleep(delay_sec)
        self.lower_barrier()
```

### 5. Runner Implementation (`run_entrance.py`)

#### Process Single Entrance
```python
async def process_entrance(mgr, entrance_id: str, interval: float):
    while True:
        try:
            result = await mgr.process_next_vehicle()
            if result.get("ok"):
                # Handle successful processing
            else:
                # Handle no vehicle case
                await asyncio.sleep(interval)
        except Exception as e:
            # Handle errors
            await asyncio.sleep(interval)
```

#### Multi-Entrance Management
```python
async def main():
    # Load configuration
    managers = create_managers_from_config(args.config)
    
    # Create tasks for all entrances
    tasks = []
    for entrance_id, mgr in managers.items():
        task = asyncio.create_task(
            process_entrance(mgr, entrance_id, args.interval)
        )
        tasks.append(task)
    
    # Run all entrances concurrently
    await asyncio.gather(*tasks)
```

## Database Interactions

### Session Creation
```sql
INSERT INTO sessions 
(start_timestamp, vehicle_plate_number, status) 
VALUES (CURRENT_TIMESTAMP, %s, 'created')
RETURNING session_id
```

### Slot Assignment
```sql
UPDATE sessions 
SET slot_id = %s 
WHERE session_id = %s
```

## Error Handling

1. Camera Errors
   - Connection failures
   - Frame capture issues
   - Automatic reconnection

2. ANPR Failures
   - No plate detected
   - Low confidence readings
   - OCR errors

3. Database Errors
   - Connection issues
   - Transaction failures
   - Retry mechanism

4. Hardware Errors
   - Display failures
   - Gate malfunctions
   - Graceful degradation

## Configuration (entrances.json)
```json
{
  "entrances": [
    {
      "id": "entrance-1",
      "camera_url": "rtsp://camera1.local/stream",
      "display_port": 1,
      "boom_gate_id": "gate-1"
    },
    {
      "id": "entrance-2",
      "video_path": "/path/to/test/video.mp4",
      "display_port": 2,
      "boom_gate_id": "gate-2"
    }
  ]
}
```

## Testing

### Unit Tests
- Component isolation
- Mock interfaces
- Error scenarios
- Timeout handling

### Integration Tests
- Full flow testing
- Database interactions
- Hardware communication
- Error recovery

### Test Data
- Sample video files
- Mock camera feeds
- Test configurations

## Performance Considerations

1. Frame Processing
   - 4 FPS sampling
   - ROI processing
   - Efficient detection

2. Database Operations
   - Connection pooling
   - Prepared statements
   - Transaction management

3. Concurrent Operations
   - Asyncio for I/O
   - Thread safety
   - Resource management

## Monitoring and Logging

1. Status Updates
   - Vehicle detection
   - Session creation
   - Gate operations

2. Error Logging
   - Hardware failures
   - Software errors
   - System status

3. Performance Metrics
   - Processing times
   - Success rates
   - Error frequencies