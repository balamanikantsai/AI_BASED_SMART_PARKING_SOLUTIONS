"""
Concrete implementations for Parking Manager Service
"""
import json
import time
import logging
import os
import tempfile
import uuid
import threading
from typing import Dict, Any, Tuple, Optional, List, Callable
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import pika
import psycopg2
from ultralytics import YOLO

from .interfaces import (
    IMessageConsumer,
    ICameraMapper,
    ICameraManager,
    IVideoManager,
    IStreamProvider,
    ICarDetector,
    IParkingDatabase,
    IParkingEventProcessor,
    IParkingManager
)
from .config import get_config

# Import face service interfaces and implementations from cv_services
import sys
from pathlib import Path
# Add cv_services to path
cv_services_path = Path(__file__).parent.parent / "cv_services"
if str(cv_services_path) not in sys.path:
    sys.path.insert(0, str(cv_services_path))

from face.interfaces import IFaceService, IFaceTracker
from face.implementation import DeepFaceService, FaceTracker

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RabbitMQConsumer(IMessageConsumer):
    """RabbitMQ consumer implementation using pika"""
    
    def __init__(self, host: str, port: int, username: str, password: str, queue_name: str):
        self.host = host
        self.port = port
        self.username = username
        self.password = password
        self.queue_name = queue_name
        self.connection = None
        self.channel = None
        self.callback_func = None
        self._consuming = False
        self._consumer_thread = None
    
    def connect(self) -> None:
        """Connect to RabbitMQ broker"""
        logger.info(f"Connecting to RabbitMQ broker {self.host}:{self.port}")
        
        credentials = pika.PlainCredentials(self.username, self.password)
        parameters = pika.ConnectionParameters(
            host=self.host,
            port=self.port,
            credentials=credentials,
            heartbeat=600,
            blocked_connection_timeout=300
        )
        
        self.connection = pika.BlockingConnection(parameters)
        self.channel = self.connection.channel()
        
        # Declare queue (idempotent - creates if doesn't exist)
        self.channel.queue_declare(queue=self.queue_name, durable=True)
        
        logger.info(f"Connected to RabbitMQ, queue: {self.queue_name}")
    
    def subscribe(self, queue_name: str, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Subscribe to RabbitMQ queue with callback"""
        logger.info(f"Subscribing to queue: {queue_name}")
        self.callback_func = callback
        
        def on_message(ch, method, properties, body):
            """Internal callback to process messages"""
            try:
                payload = json.loads(body.decode())
                logger.info(f"Received RabbitMQ message: {payload}")
                
                # Call the user's callback function
                if self.callback_func:
                    self.callback_func(payload)
                
                # Acknowledge the message
                ch.basic_ack(delivery_tag=method.delivery_tag)
                
            except json.JSONDecodeError:
                logger.error(f"Failed to decode message: {body}")
                # Reject and don't requeue malformed messages
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            except Exception as e:
                logger.error(f"Error processing message: {e}", exc_info=True)
                # Reject and requeue for retry
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        
        # Set QoS - process one message at a time
        self.channel.basic_qos(prefetch_count=1)
        
        # Start consuming
        self.channel.basic_consume(
            queue=queue_name,
            on_message_callback=on_message,
            auto_ack=False  # Manual acknowledgment
        )
    
    def start_consuming(self) -> None:
        """Start consuming messages in a separate thread"""
        if self._consuming:
            logger.warning("Already consuming messages")
            return
        
        self._consuming = True
        
        def consume_loop():
            """Run the consuming loop in thread"""
            try:
                logger.info("Starting RabbitMQ consumer loop")
                self.channel.start_consuming()
            except Exception as e:
                logger.error(f"Error in consumer loop: {e}", exc_info=True)
                self._consuming = False
        
        self._consumer_thread = threading.Thread(target=consume_loop, daemon=True)
        self._consumer_thread.start()
        logger.info("Consumer thread started")
    
    def stop_consuming(self) -> None:
        """Stop consuming messages"""
        if not self._consuming:
            return
        
        logger.info("Stopping RabbitMQ consumer")
        self._consuming = False
        
        if self.channel and self.channel.is_open:
            self.channel.stop_consuming()
        
        if self._consumer_thread:
            self._consumer_thread.join(timeout=5)
    
    def disconnect(self) -> None:
        """Disconnect from RabbitMQ broker"""
        logger.info("Disconnecting from RabbitMQ broker")
        
        self.stop_consuming()
        
        if self.channel and self.channel.is_open:
            self.channel.close()
        
        if self.connection and self.connection.is_open:
            self.connection.close()
        
        logger.info("Disconnected from RabbitMQ")


class CameraMapper(ICameraMapper):
    """Camera mapper using JSON configuration"""
    
    def __init__(self, config_file: str):
        self.config_file = config_file
        self.camera_data = self._load_config()
    
    def _load_config(self) -> Dict:
        """Load camera mapping configuration"""
        with open(self.config_file, 'r') as f:
            return json.load(f)
    
    def get_camera_id(self, lot_id: int) -> Optional[str]:
        """Get camera ID for a parking lot"""
        for camera in self.camera_data['cameras']:
            for lot in camera['parking_lots']:
                if lot['lot_id'] == lot_id:
                    return camera['cam_id']
        return None
    
    def get_coordinates(self, lot_id: int) -> Optional[Tuple[int, int]]:
        """Get center coordinates for a parking lot"""
        for camera in self.camera_data['cameras']:
            for lot in camera['parking_lots']:
                if lot['lot_id'] == lot_id:
                    return (lot['center_x'], lot['center_y'])
        return None
    
    def get_source_type(self, cam_id: str) -> Optional[str]:
        """Get source type for a camera"""
        for camera in self.camera_data['cameras']:
            if camera['cam_id'] == cam_id:
                if camera.get('camera_link') is not None:
                    return 'camera'
                elif camera.get('video_path') is not None:
                    return 'video'
        return None
    
    def get_camera_link(self, cam_id: str) -> Optional[str]:
        """Get RTSP camera link for camera ID"""
        for camera in self.camera_data['cameras']:
            if camera['cam_id'] == cam_id:
                return camera.get('camera_link')
        return None
    
    def get_video_path(self, cam_id: str) -> Optional[str]:
        """Get video file path for camera ID"""
        for camera in self.camera_data['cameras']:
            if camera['cam_id'] == cam_id:
                return camera.get('video_path')
        return None


class CameraManager(ICameraManager):
    """Manager for RTSP camera streams"""
    
    def __init__(self):
        self.active_streams = {}  # Cache active camera streams
    
    def open_stream(self, camera_link: str) -> Optional[cv2.VideoCapture]:
        """Open RTSP camera stream"""
        logger.info(f"Opening RTSP camera stream: {camera_link}")
        
        # Check if already opened
        if camera_link in self.active_streams:
            stream = self.active_streams[camera_link]
            if stream.isOpened():
                logger.info(f"Reusing existing camera stream: {camera_link}")
                return stream
        
        # Open new stream
        cap = cv2.VideoCapture(camera_link)
        
        if cap.isOpened():
            self.active_streams[camera_link] = cap
            logger.info(f"Successfully opened RTSP stream: {camera_link}")
            return cap
        else:
            logger.error(f"Failed to open RTSP stream: {camera_link}")
            return None
    
    def close_stream(self, stream: cv2.VideoCapture) -> None:
        """Close camera stream"""
        if stream:
            stream.release()
            logger.info("Camera stream closed")


class VideoManager(IVideoManager):
    """Manager for video file playback"""
    
    def __init__(self):
        self.active_videos = {}  # Cache active video files
    
    def open_video(self, video_path: str) -> Optional[cv2.VideoCapture]:
        """Open video file"""
        logger.info(f"Opening video file: {video_path}")
        
        # Check if already opened
        if video_path in self.active_videos:
            video = self.active_videos[video_path]
            if video.isOpened():
                logger.info(f"Reusing existing video: {video_path}")
                return video
        
        # Open new video file
        cap = cv2.VideoCapture(video_path)
        
        if cap.isOpened():
            self.active_videos[video_path] = cap
            logger.info(f"Successfully opened video file: {video_path}")
            return cap
        else:
            logger.error(f"Failed to open video file: {video_path}")
            return None
    
    def close_video(self, video: cv2.VideoCapture) -> None:
        """Close video file"""
        if video:
            video.release()
            logger.info("Video file closed")


class StreamProvider(IStreamProvider):
    """Provides video streams using appropriate manager (camera or video)"""
    
    def __init__(
        self, 
        camera_mapper: ICameraMapper,
        camera_manager: ICameraManager,
        video_manager: IVideoManager
    ):
        self.camera_mapper = camera_mapper
        self.camera_manager = camera_manager
        self.video_manager = video_manager
        self.stream_cache = {}  # Cache streams by cam_id
    
    def get_stream(self, cam_id: str) -> Optional[cv2.VideoCapture]:
        """Get video stream for camera ID using appropriate manager"""
        # Check cache first
        if cam_id in self.stream_cache:
            stream = self.stream_cache[cam_id]
            if stream.isOpened():
                return stream
        
        # Determine source type
        source_type = self.camera_mapper.get_source_type(cam_id)
        
        if source_type == 'camera':
            # Use CameraManager for RTSP streams
            camera_link = self.camera_mapper.get_camera_link(cam_id)
            if camera_link:
                stream = self.camera_manager.open_stream(camera_link)
                if stream:
                    self.stream_cache[cam_id] = stream
                    logger.info(f"Using CameraManager for {cam_id}: {camera_link}")
                    return stream
        
        elif source_type == 'video':
            # Use VideoManager for video files
            video_path = self.camera_mapper.get_video_path(cam_id)
            if video_path:
                stream = self.video_manager.open_video(video_path)
                if stream:
                    self.stream_cache[cam_id] = stream
                    logger.info(f"Using VideoManager for {cam_id}: {video_path}")
                    return stream
        
        else:
            logger.error(f"Unknown source type for {cam_id}")
        
        return None


class CarDetector(ICarDetector):
    """Car detection using YOLO"""
    
    def __init__(self, model_path: str = "yolov8n.pt"):
        logger.info(f"Loading YOLO model: {model_path}")
        self.model = YOLO(model_path)
        self.car_classes = [2, 5, 7]  # car, bus, truck in COCO dataset
    
    def detect_car_at_point(
        self, 
        frame: Any, 
        point: Tuple[int, int]
    ) -> Optional[Tuple[int, int, int, int]]:
        """Detect car bounding box that contains the given point"""
        results = self.model(frame, verbose=False)
        
        for result in results:
            boxes = result.boxes
            for box in boxes:
                cls = int(box.cls[0])
                if cls in self.car_classes:
                    # Get bounding box coordinates
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    
                    # Check if point is inside bounding box
                    px, py = point
                    if x1 <= px <= x2 and y1 <= py <= y2:
                        logger.info(f"Car detected at point {point}: bbox=({x1},{y1},{x2},{y2})")
                        return (x1, y1, x2, y2)
        
        return None
    
    def is_car_present(
        self, 
        frame: Any, 
        point: Tuple[int, int]
    ) -> bool:
        """Check if a car is present at the given point"""
        bbox = self.detect_car_at_point(frame, point)
        return bbox is not None


# FaceDetector and FaceTracker are now imported from cv_services.face
# using DeepFace for face detection and embedding extraction


class ParkingDatabase(IParkingDatabase):
    """PostgreSQL database implementation with face embeddings support"""
    
    def __init__(self, connection_string: str):
        self.connection_string = connection_string
    
    def _get_connection(self):
        """Get database connection"""
        return psycopg2.connect(self.connection_string)
    
    def update_status(self, slot_id: str, status: str) -> bool:
        """Update parking slot status (using V2 schema)"""
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE parking_slot 
                        SET status = %s 
                        WHERE slot_id = %s
                        """,
                        (status, slot_id)
                    )
                    conn.commit()
                    logger.info(f"Updated slot {slot_id} status to '{status}'")
                    return True
        except Exception as e:
            logger.error(f"Failed to update slot {slot_id} status: {e}")
            return False
    
    def get_status(self, slot_id: str) -> Optional[str]:
        """Get current status of parking slot"""
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT status FROM parking_slot WHERE slot_id = %s",
                        (slot_id,)
                    )
                    result = cur.fetchone()
                    return result[0] if result else None
        except Exception as e:
            logger.error(f"Failed to get slot {slot_id} status: {e}")
            return None
    
    def get_session_id_for_slot(self, slot_id: str) -> Optional[int]:
        """Get the active session_id for a parking slot"""
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT assigned_session_id FROM parking_slot WHERE slot_id = %s",
                        (slot_id,)
                    )
                    result = cur.fetchone()
                    return result[0] if result and result[0] else None
        except Exception as e:
            logger.error(f"Failed to get session for slot {slot_id}: {e}")
            return None
    
    def update_session_status(self, session_id: int, status: str) -> bool:
        """Update session status in sessions table"""
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        UPDATE sessions 
                        SET status = %s 
                        WHERE session_id = %s
                        """,
                        (status, session_id)
                    )
                    conn.commit()
                    logger.info(f"Updated session {session_id} status to '{status}'")
                    return True
        except Exception as e:
            logger.error(f"Failed to update session {session_id} status: {e}")
            return False
    
    def save_face_embeddings(
        self, 
        session_id: int, 
        tracked_faces: Dict[str, Dict[str, Any]]
    ) -> bool:
        """
        Save face embeddings to people_info table
        
        Args:
            session_id: Session ID from sessions table
            tracked_faces: Dict of {face_id: {embedding, confidence, bbox}}
            
        Returns:
            True if all faces saved successfully
        """
        try:
            with self._get_connection() as conn:
                with conn.cursor() as cur:
                    for face_id, face_data in tracked_faces.items():
                        embedding = face_data.get('embedding', [])
                        confidence = face_data.get('confidence', 0.0)
                        
                        # Insert face embedding into people_info table
                        cur.execute(
                            """
                            INSERT INTO people_info (session_id, face_id, confidence, embedding)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT (session_id, face_id) 
                            DO UPDATE SET 
                                confidence = EXCLUDED.confidence,
                                embedding = EXCLUDED.embedding
                            """,
                            (session_id, face_id, confidence, embedding)
                        )
                    
                    conn.commit()
                    logger.info(f"Saved {len(tracked_faces)} face embeddings for session {session_id}")
                    return True
                    
        except Exception as e:
            logger.error(f"Failed to save face embeddings for session {session_id}: {e}")
            return False


class ParkingEventProcessor(IParkingEventProcessor):
    """Process parking events using computer vision"""
    
    def __init__(
        self,
        camera_mapper: ICameraMapper,
        stream_provider: IStreamProvider,
        car_detector: ICarDetector,
        face_tracker: IFaceTracker,
        database: IParkingDatabase,
        face_tracking_config: Dict
    ):
        self.camera_mapper = camera_mapper
        self.stream_provider = stream_provider
        self.car_detector = car_detector
        self.face_tracker = face_tracker
        self.database = database
        self.tracking_duration = face_tracking_config['duration_seconds']
        self.tracking_fps = face_tracking_config['fps']
        self.region_enlargement = face_tracking_config['region_enlargement_factor']
    
    def _enlarge_bbox(
        self, 
        bbox: Tuple[int, int, int, int], 
        factor: float
    ) -> Tuple[int, int, int, int]:
        """Enlarge bounding box by factor"""
        x1, y1, x2, y2 = bbox
        width = x2 - x1
        height = y2 - y1
        
        # Calculate enlargement
        dx = int((width * factor - width) / 2)
        dy = int((height * factor - height) / 2)
        
        # Enlarge and ensure non-negative
        new_x1 = max(0, x1 - dx)
        new_y1 = max(0, y1 - dy)
        new_x2 = x2 + dx
        new_y2 = y2 + dy
        
        return (new_x1, new_y1, new_x2, new_y2)
    
    def process_car_parked(
        self, 
        lot_id: int, 
        slot_name: str, 
        distance_cm: float
    ) -> bool:
        """Process car_parked event with DeepFace tracking and embedding storage"""
        logger.info(f"Processing car_parked: lot={lot_id} ({slot_name}), distance={distance_cm}cm")
        
        # Step 1: Get session_id for this slot and update status
        session_id = self.database.get_session_id_for_slot(slot_name)
        if not session_id:
            logger.error(f"No active session found for slot {slot_name}")
            return False
        
        # Update parking slot status: assigned → occupied
        if not self.database.update_status(slot_name, 'occupied'):
            logger.error(f"Failed to update status for slot {slot_name}")
            return False
        
        # Update session status: telegram_linked → parked
        if not self.database.update_session_status(session_id, 'parked'):
            logger.error(f"Failed to update session {session_id} status")
            return False
        
        # Step 2: Get camera and coordinates
        cam_id = self.camera_mapper.get_camera_id(lot_id)
        coordinates = self.camera_mapper.get_coordinates(lot_id)
        
        if not cam_id or not coordinates:
            logger.error(f"No camera mapping found for lot {lot_id}")
            return False
        
        # Step 3: Get camera stream
        video_stream = self.stream_provider.get_stream(cam_id)
        if not video_stream:
            logger.error(f"Failed to get video stream for {cam_id}")
            return False
        
        # Step 4: Read frame and detect car
        ret, frame = video_stream.read()
        if not ret:
            logger.error(f"Failed to read frame from camera {cam_id}")
            return False
        
        # Step 5: Detect car bounding box at coordinates
        car_bbox = self.car_detector.detect_car_at_point(frame, coordinates)
        if not car_bbox:
            logger.warning(f"No car detected at coordinates {coordinates} for lot {lot_id}")
            return False
        
        # Step 6: Enlarge bounding box for face detection region
        face_region = self._enlarge_bbox(car_bbox, self.region_enlargement)
        logger.info(f"Face detection region: {face_region} (enlarged from car bbox: {car_bbox})")
        
        # Step 7: Wait for first face detection before starting tracking
        logger.info("Waiting for first face detection in enlarged region...")
        first_face_detected = False
        max_wait_frames = 100  # Don't wait forever (about 10 seconds at 10fps)
        temp_dir = tempfile.mkdtemp(prefix="parking_faces_")
        
        try:
            for attempt in range(max_wait_frames):
                ret, frame = video_stream.read()
                if not ret:
                    logger.warning("Failed to read frame while waiting for first face")
                    break
                
                # Save frame temporarily to check for faces
                temp_frame_path = os.path.join(temp_dir, f"check_frame_{attempt}.jpg")
                cv2.imwrite(temp_frame_path, frame)
                
                # Use lightweight face presence check (much faster than extracting embeddings)
                if self.face_tracker.deepface_service.is_face_in_region(temp_frame_path, face_region):
                    logger.info(f"First face detected on attempt {attempt + 1}")
                    first_face_detected = True
                    break
                
                time.sleep(0.1)  # Small delay between checks
            
            if not first_face_detected:
                logger.warning(f"No faces detected in {max_wait_frames} frames for slot {slot_name}")
                return False
            
            # Step 8: Now start 15-second face tracking at 3 fps
            logger.info(f"Starting DeepFace tracking for {self.tracking_duration}s at {self.tracking_fps} fps")
            
            frame_interval = 1.0 / self.tracking_fps  # 1/3 = 0.333 seconds between frames
            start_time = time.time()
            end_time = start_time + self.tracking_duration
            frame_count = 0
            
            # Track faces for 15 seconds at 3 fps (total 45 frames)
            while time.time() < end_time:
                ret, frame = video_stream.read()
                if not ret:
                    logger.warning("Failed to read frame from video stream")
                    break
                
                # Save frame to temp file for DeepFace processing
                frame_path = os.path.join(temp_dir, f"frame_{frame_count:04d}.jpg")
                cv2.imwrite(frame_path, frame)
                
                # Update face tracker with new frame
                self.face_tracker.update_faces(frame_path, face_region)
                
                frame_count += 1
                logger.info(f"Processed frame {frame_count} for face tracking")
                
                # Sleep to maintain target FPS (3 fps = process every ~333ms)
                time.sleep(frame_interval)
            
            logger.info(f"Face tracking completed: processed {frame_count} frames over {self.tracking_duration} seconds")
            
            # Step 9: Get tracked faces and save embeddings to database
            tracked_faces = self.face_tracker.get_tracked_faces()
            
            if tracked_faces:
                logger.info(f"Found {len(tracked_faces)} unique faces with embeddings")
                
                # Save face embeddings to people_info table
                if self.database.save_face_embeddings(session_id, tracked_faces):
                    logger.info(f"Successfully saved face embeddings for session {session_id}")
                    return True
                else:
                    logger.error(f"Failed to save face embeddings for session {session_id}")
                    return False
            else:
                logger.warning(f"No faces tracked for slot {slot_name}")
                return False
                
        finally:
            # Cleanup temp directory
            try:
                import shutil
                shutil.rmtree(temp_dir)
                logger.info(f"Cleaned up temp directory: {temp_dir}")
            except Exception as e:
                logger.warning(f"Failed to cleanup temp directory {temp_dir}: {e}")
        
        logger.info(f"Face tracking completed for lot {lot_id}: {len(tracked_faces)} detections")
        return True
    
    def process_car_left(
        self, 
        lot_id: int, 
        slot_name: str, 
        distance_cm: float
    ) -> bool:
        """Process car_left event by verifying car absence and notifying exit queue"""
        logger.info(f"Processing car_left: lot={lot_id} ({slot_name}), distance={distance_cm}cm")
        
        # Step 1: Get camera and coordinates
        cam_id = self.camera_mapper.get_camera_id(lot_id)
        coordinates = self.camera_mapper.get_coordinates(lot_id)
        
        if not cam_id or not coordinates:
            logger.error(f"No camera mapping found for lot {lot_id}")
            return False
        
        # Step 2: Get camera stream
        video_stream = self.stream_provider.get_stream(cam_id)
        if not video_stream:
            logger.error(f"Failed to get video stream for {cam_id}")
            return False
        
        # Step 3: Read frame and check if car is NOT present
        ret, frame = video_stream.read()
        if not ret:
            logger.error(f"Failed to read frame from camera {cam_id}")
            return False
        
        # Step 4: Verify car is absent
        car_present = self.car_detector.is_car_present(frame, coordinates)
        
        if car_present:
            logger.warning(f"Car still detected at lot {lot_id}, not updating status")
            return False
        
        logger.info(f"Car verified absent from slot {slot_name}")
        
        # Step 5: Get session_id for this slot
        session_id = self.database.get_session_id_for_slot(slot_name)
        if not session_id:
            logger.error(f"No active session found for slot {slot_name}")
            return False
        
        # Step 6: Publish to exit_queue for payment processing
        # Exit service will update slot status to 'available' after payment is completed
        try:
            exit_message = {
                "parking_lot_number": lot_id,
                "session_id": session_id,
                "slot_name": slot_name
            }
            
            # Create RabbitMQ connection for publishing
            credentials = pika.PlainCredentials('guest', 'guest')
            parameters = pika.ConnectionParameters(
                host='localhost',
                port=5672,
                credentials=credentials
            )
            
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            
            # Declare exit_queue (creates if doesn't exist)
            channel.queue_declare(queue='exit_queue', durable=True)
            
            # Publish message
            channel.basic_publish(
                exchange='',
                routing_key='exit_queue',
                body=json.dumps(exit_message),
                properties=pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent
                )
            )
            
            connection.close()
            logger.info(f"Published to exit_queue: {exit_message}")
            
        except Exception as e:
            logger.error(f"Failed to publish to exit_queue: {e}", exc_info=True)
            return False
        
        logger.info(f"Successfully processed car_left for slot {slot_name}, notified exit service")
        return True


class ParkingManager(IParkingManager):
    """Main parking manager service"""
    
    def __init__(self):
        config = get_config()
        
        # Initialize RabbitMQ consumer
        self.rabbitmq_consumer = RabbitMQConsumer(
            host=config.rabbitmq.host,
            port=config.rabbitmq.port,
            username=config.rabbitmq.username,
            password=config.rabbitmq.password,
            queue_name=config.rabbitmq.queue_name
        )
        
        # Initialize mapper and stream managers
        self.camera_mapper = CameraMapper(config.camera_map_file)
        self.camera_manager = CameraManager()
        self.video_manager = VideoManager()
        self.stream_provider = StreamProvider(
            camera_mapper=self.camera_mapper,
            camera_manager=self.camera_manager,
            video_manager=self.video_manager
        )
        
        # Initialize detection components
        self.car_detector = CarDetector()
        
        # Initialize DeepFace services from cv_services
        logger.info("Initializing DeepFace services for face detection and tracking")
        self.face_tracker = FaceTracker(model_name="Facenet", detector_backend="retinaface")
        
        self.database = ParkingDatabase(config.database.connection_string)
        
        # Initialize event processor
        self.event_processor = ParkingEventProcessor(
            camera_mapper=self.camera_mapper,
            stream_provider=self.stream_provider,
            car_detector=self.car_detector,
            face_tracker=self.face_tracker,
            database=self.database,
            face_tracking_config={
                'duration_seconds': config.face_tracking.duration_seconds,
                'fps': config.face_tracking.fps,
                'region_enlargement_factor': config.face_tracking.region_enlargement_factor
            }
        )
        
        # Thread pool for parallel processing
        self.thread_pool = ThreadPoolExecutor(max_workers=config.thread_pool.max_workers)
        self.running = False
        self.queue_name = config.rabbitmq.queue_name
    
    def _process_event(self, event_data: Dict[str, Any]) -> None:
        """Process a single parking event (runs in thread pool)"""
        try:
            event_type = event_data.get('event')
            lot_id = event_data.get('lot_id')
            slot_name = event_data.get('slot_name')
            distance_cm = event_data.get('distance_cm')
            
            logger.info(f"Processing event in thread: {event_data}")
            
            if event_type == 'car_parked':
                success = self.event_processor.process_car_parked(
                    lot_id, slot_name, distance_cm
                )
            elif event_type == 'car_left':
                success = self.event_processor.process_car_left(
                    lot_id, slot_name, distance_cm
                )
            else:
                logger.warning(f"Unknown event type: {event_type}")
                return
            
            if success:
                logger.info(f"Successfully processed {event_type} for lot {lot_id}")
            else:
                logger.error(f"Failed to process {event_type} for lot {lot_id}")
                
        except Exception as e:
            logger.error(f"Error processing event {event_data}: {e}", exc_info=True)
    
    def _on_message_callback(self, event_data: Dict[str, Any]) -> None:
        """Callback for RabbitMQ messages - submits to thread pool"""
        self.thread_pool.submit(self._process_event, event_data)
    
    def start(self) -> None:
        """Start the parking manager service"""
        logger.info("Starting Parking Manager Service")
        
        # Connect to RabbitMQ
        self.rabbitmq_consumer.connect()
        
        # Subscribe with callback
        self.rabbitmq_consumer.subscribe(self.queue_name, self._on_message_callback)
        
        # Start consuming in background thread
        self.rabbitmq_consumer.start_consuming()
        
        self.running = True
        logger.info("Parking Manager Service started successfully")
    
    def stop(self) -> None:
        """Stop the parking manager service"""
        logger.info("Stopping Parking Manager Service")
        
        self.running = False
        
        # Stop RabbitMQ consumer
        self.rabbitmq_consumer.disconnect()
        
        # Shutdown thread pool
        self.thread_pool.shutdown(wait=True)
        
        logger.info("Parking Manager Service stopped")
    
    def run(self) -> None:
        """Main event loop - just keeps service running"""
        logger.info("Service running. Press Ctrl+C to stop.")
        
        try:
            # RabbitMQ consumer runs in background thread
            # Main thread just waits
            while self.running:
                time.sleep(1)
                    
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received")
        finally:
            self.stop()
