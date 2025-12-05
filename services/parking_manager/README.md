# Parking Manager Service

## Overview
The Parking Manager Service monitors MQTT events from IoT ultrasonic sensors and verifies parking/exit events using computer vision (YOLO object detection).

## Architecture

### Components
1. **MQTT Consumer** - Listens to `parking/status` topic for IoT sensor events
2. **Camera Mapper** - Maps parking lot IDs to camera feeds and coordinates
3. **Camera Manager** - Manages RTSP camera streams
4. **Video Manager** - Manages video file playback
5. **Stream Provider** - Provides streams using appropriate manager (camera/video)
6. **Car Detector** - Detects cars using YOLO at specific coordinates
7. **Face Tracker** - Tracks faces using DeepFace (RetinaFace + Facenet embeddings)
8. **Event Processor** - Orchestrates car_parked and car_left workflows
9. **Thread Pool** - Handles 10 parallel parking events concurrently
10. **Database** - Stores face embeddings in PostgreSQL (V2 schema)

## Event Flow

### Car Parked Event
```
IoT Sensor → MQTT → Parking Manager
                         ↓
              1. Get session_id for slot
                         ↓
              2. Update parking_slot: assigned → occupied
                         ↓
              3. Update sessions: telegram_linked → parked
                         ↓
              4. Get camera ID + coordinates from mapping
                         ↓
              5. Detect car at coordinates using YOLO
                         ↓
              6. Enlarge car bbox by 50% for face region
                         ↓
              7. Track faces using DeepFace for 15s at 3 fps
                         ↓
              8. Save face embeddings to people_info table
                         ↓
                    Complete
```

### Car Left Event
```
IoT Sensor → MQTT → Parking Manager
                         ↓
              1. Get camera ID + coordinates from mapping
                         ↓
              2. Verify car is NOT present at coordinates
                         ↓
              3. If absent, update parking_slot: occupied → available
                         ↓
                    Complete
```

**Note**: Session status update (parked → exiting → completed) is handled by exit_manager service.

## MQTT Message Format

### Car Parked
```json
{
  "event": "car_parked",
  "lot_id": 1,
  "slot_name": "A1",
  "distance_cm": 12.5
}
```

### Car Left
```json
{
  "event": "car_left",
  "lot_id": 1,
  "slot_name": "A1",
  "distance_cm": 25.3
}
```

## Camera Mapping Configuration

File: `camera_map.json`

Each camera must have **either** `camera_link` (RTSP) **OR** `video_path` (file). Set the unused field to `null`.

### RTSP Camera Example
```json
{
  "cam_id": "CAM_001",
  "camera_link": "rtsp://192.168.1.100/stream1",
  "video_path": null,
  "parking_lots": [...]
}
```

### Video File Example
```json
{
  "cam_id": "CAM_002",
  "camera_link": null,
  "video_path": "C:/videos/parking_area.mp4",
  "parking_lots": [...]
}
```

### Complete Configuration
```json
{
  "_comment": "Each camera has either camera_link (RTSP) OR video_path (file), not both. Set unused field to null.",
  "cameras": [
    {
      "cam_id": "CAM_001",
      "camera_link": "rtsp://192.168.1.100/stream1",
      "video_path": null,
      "parking_lots": [
        {
          "lot_id": 1,
          "slot_name": "A1",
          "center_x": 320,
          "center_y": 240
        }
      ]
    },
    {
      "cam_id": "CAM_002",
      "camera_link": null,
      "video_path": "C:/videos/parking_area_B.mp4",
      "parking_lots": [
        {
          "lot_id": 3,
          "slot_name": "B1",
          "center_x": 300,
          "center_y": 200
        }
      ]
    }
  ]
}
```

## Manager Selection Logic

The **StreamProvider** automatically selects the appropriate manager:

1. **Camera Mapper** reads JSON and determines source type
2. If `camera_link` is not null → Use **CameraManager** (RTSP streams)
3. If `video_path` is not null → Use **VideoManager** (video files)
4. **StreamProvider** caches streams for reuse

### Manager Responsibilities

**CameraManager**:
- Opens and manages RTSP camera streams
- Caches active camera connections
- Handles RTSP connection lifecycle

**VideoManager**:
- Opens and manages video file playback
- Caches active video file handles
- Handles video file lifecycle

## Configuration

File: `config.py`

### MQTT Settings
- Broker: `mqtt.eclipseprojects.io`
- Port: `1883`
- Topic: `parking/status`
- Client ID: `ParkingManager_Consumer`

### Face Tracking Settings
- Duration: 15 seconds
- FPS: 3 frames per second
- Region Enlargement: 1.5x (50% larger than car bbox)

### Thread Pool
- Max Workers: 10 (parallel parking events)

### Database
- PostgreSQL connection to `parking_db`
- Updates `parking_lots` table status

## Installation

```bash
cd services/parking_manager
pip install -r requirements.txt
```

## Usage

### Run Service
```bash
python -m services.parking_manager.run_parking_manager
```

### As Module
```python
from services.parking_manager.implementation import ParkingManager

manager = ParkingManager()
manager.start()
manager.run()
```

## Database Schema

The service updates the `parking_lots` table:

```sql
UPDATE parking_lots 
SET status = 'parked', updated_at = CURRENT_TIMESTAMP 
WHERE id = 1;

UPDATE parking_lots 
SET status = 'available', updated_at = CURRENT_TIMESTAMP 
WHERE id = 1;
```

## Parallel Processing

- Uses `ThreadPoolExecutor` with 10 workers
- Main thread consumes MQTT messages
- Each message spawns a worker thread
- Multiple parking lots processed concurrently
- Thread returns to pool after completion

## Logging

Logs include:
- MQTT connection status
- Received messages
- Camera stream status
- Car detection results
- Face detection results
- Database updates
- Thread execution info

Example:
```
2025-11-08 10:30:45 - parking_manager - INFO - Received MQTT message: {'event': 'car_parked', 'lot_id': 1, ...}
2025-11-08 10:30:46 - parking_manager - INFO - Updated lot 1 status to 'parked'
2025-11-08 10:30:47 - parking_manager - INFO - Car detected at point (320, 240): bbox=(280,180,380,280)
2025-11-08 10:30:48 - parking_manager - INFO - First face detected! Found 1 face(s)
2025-11-08 10:31:03 - parking_manager - INFO - Face tracking completed for lot 1: 45 detections
```

## Dependencies

- **OpenCV**: Video frame processing
- **Ultralytics YOLO**: Car detection
- **DeepFace**: Face detection (RetinaFace) and embedding extraction (Facenet)
- **Paho-MQTT**: MQTT client library
- **psycopg2**: PostgreSQL database driver
- **ThreadPoolExecutor**: Concurrent event processing

## Database Schema (V2)

The service interacts with these PostgreSQL tables:

### parking_slot
```sql
slot_id TEXT PRIMARY KEY
status TEXT (available, assigned, occupied, maintenance)
assigned_session_id BIGINT
location TEXT
```

### sessions
```sql
session_id BIGSERIAL PRIMARY KEY
start_timestamp TIMESTAMPTZ
status TEXT (created, telegram_linked, parked, exiting, completed)
vehicle_plate_number TEXT
slot_id TEXT (FK → parking_slot)
```

### people_info
```sql
session_id BIGINT (FK → sessions)
face_id TEXT (UUID)
confidence REAL (face detection confidence)
embedding DOUBLE PRECISION[] (Facenet embedding vector)
PRIMARY KEY (session_id, face_id)
```

The parking_manager:
- Updates `parking_slot.status` when cars park/leave
- Updates `sessions.status` during parking event
- Inserts face embeddings into `people_info` for security tracking

## Architecture Diagram

```
MQTT Event → ParkingManager
                ↓
           CameraMapper (reads JSON)
                ↓
         ┌──────┴──────┐
         ↓             ↓
    CameraManager   VideoManager
    (RTSP streams)  (video files)
         ↓             ↓
         └──────┬──────┘
                ↓
         StreamProvider
                ↓
         EventProcessor
                ↓
    CarDetector (YOLO) + FaceTracker (DeepFace)
                ↓
         ┌──────┴──────┐
         ↓             ↓
    parking_slot   people_info
    (status)       (embeddings)
```

## Face Tracking with DeepFace

The service uses **DeepFace** library for robust face detection and tracking:

1. **RetinaFace Detector**: High-accuracy face detection in video frames
2. **Facenet Model**: Generates 128-dimensional face embeddings
3. **Frame Processing**: Saves frames to temp files for DeepFace processing
4. **Face Tracking**: Tracks faces across frames using IoU and embedding similarity
5. **Database Storage**: Stores embeddings as PostgreSQL DOUBLE PRECISION arrays

### Tracking Process:
- Extract frames at 3 fps for 15 seconds (45 frames total)
- Save each frame to temp directory
- DeepFace processes each frame to detect faces in enlarged car region
- FaceTracker matches faces across frames using bounding box overlap
- Unique faces stored with embeddings, confidence scores, and UUIDs
- All face data saved to `people_info` table linked to session

## Key Features

✅ Real-time MQTT event monitoring  
✅ YOLO-based car detection at specific coordinates  
✅ Face detection and tracking for security  
✅ Parallel processing of 10 parking events  
✅ Database status synchronization  
✅ Video verification of IoT sensor events  
✅ Configurable tracking duration and FPS  
✅ Region-based face detection (enlarged car bbox)
