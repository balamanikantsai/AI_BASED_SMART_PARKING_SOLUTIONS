"""
Interfaces for Parking Manager Service
Monitors RabbitMQ events and verifies parking/exit using computer vision
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Tuple, Optional, Callable
import cv2


class IMessageConsumer(ABC):        
    """Interface for message queue consumption (RabbitMQ)"""
    
    @abstractmethod
    def connect(self) -> None:
        """Connect to RabbitMQ broker"""
        pass
    
    @abstractmethod
    def subscribe(self, queue_name: str, callback: Callable[[Dict[str, Any]], None]) -> None:
        """
        Subscribe to RabbitMQ queue with callback
        
        Args:
            queue_name: Name of the queue to consume from
            callback: Function to call when message received
        """
        pass
    
    @abstractmethod
    def start_consuming(self) -> None:
        """Start consuming messages (blocking call)"""
        pass
    
    @abstractmethod
    def stop_consuming(self) -> None:
        """Stop consuming messages"""
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """Disconnect from RabbitMQ broker"""
        pass


class ICameraMapper(ABC):
    """Interface for mapping parking lots to camera coordinates"""
    
    @abstractmethod
    def get_camera_id(self, lot_id: int) -> Optional[str]:
        """Get camera ID for a parking lot"""
        pass
    
    @abstractmethod
    def get_coordinates(self, lot_id: int) -> Optional[Tuple[int, int]]:
        """
        Get center coordinates for a parking lot
        
        Returns:
            Tuple of (x, y) coordinates in the camera frame
        """
        pass
    
    @abstractmethod
    def get_source_type(self, cam_id: str) -> Optional[str]:
        """
        Get source type for a camera
        
        Returns:
            'camera' for RTSP links, 'video' for file paths, None if not found
        """
        pass
    
    @abstractmethod
    def get_camera_link(self, cam_id: str) -> Optional[str]:
        """Get RTSP camera link for camera ID"""
        pass
    
    @abstractmethod
    def get_video_path(self, cam_id: str) -> Optional[str]:
        """Get video file path for camera ID"""
        pass


class ICameraManager(ABC):
    """Interface for managing RTSP camera streams"""
    
    @abstractmethod
    def open_stream(self, camera_link: str) -> Optional[cv2.VideoCapture]:
        """
        Open RTSP camera stream
        
        Args:
            camera_link: RTSP URL (e.g., rtsp://192.168.1.100/stream1)
            
        Returns:
            VideoCapture object if successful, None otherwise
        """
        pass
    
    @abstractmethod
    def close_stream(self, stream: cv2.VideoCapture) -> None:
        """Close camera stream"""
        pass


class IVideoManager(ABC):
    """Interface for managing video file playback"""
    
    @abstractmethod
    def open_video(self, video_path: str) -> Optional[cv2.VideoCapture]:
        """
        Open video file
        
        Args:
            video_path: Path to video file (e.g., C:/videos/parking.mp4)
            
        Returns:
            VideoCapture object if successful, None otherwise
        """
        pass
    
    @abstractmethod
    def close_video(self, video: cv2.VideoCapture) -> None:
        """Close video file"""
        pass


class IStreamProvider(ABC):
    """Interface for providing video streams (camera or video file)"""
    
    @abstractmethod
    def get_stream(self, cam_id: str) -> Optional[cv2.VideoCapture]:
        """
        Get video stream for camera ID (uses appropriate manager)
        
        Args:
            cam_id: Camera identifier
            
        Returns:
            VideoCapture object from CameraManager or VideoManager
        """
        pass


class ICarDetector(ABC):
    """Interface for car detection using YOLO"""
    
    @abstractmethod
    def detect_car_at_point(
        self, 
        frame: Any, 
        point: Tuple[int, int]
    ) -> Optional[Tuple[int, int, int, int]]:
        """
        Detect car bounding box that contains the given point
        
        Args:
            frame: Video frame
            point: (x, y) coordinates to check
            
        Returns:
            Bounding box (x1, y1, x2, y2) if car found, None otherwise
        """
        pass
    
    @abstractmethod
    def is_car_present(
        self, 
        frame: Any, 
        point: Tuple[int, int]
    ) -> bool:
        """
        Check if a car is present at the given point
        
        Args:
            frame: Video frame
            point: (x, y) coordinates to check
            
        Returns:
            True if car detected at point, False otherwise
        """
        pass


# Face detection and tracking interfaces are imported from cv_services.face
# No need to redefine them here - we'll use IFaceService and IFaceTracker directly


class IParkingDatabase(ABC):
    """Interface for parking lot database operations with V2 schema support"""
    
    @abstractmethod
    def update_status(self, slot_id: str, status: str) -> bool:
        """
        Update parking slot status (V2 schema: parking_slot table)
        
        Args:
            slot_id: Parking slot ID (e.g., "A1")
            status: New status (available, assigned, occupied, maintenance)
            
        Returns:
            True if update successful
        """
        pass
    
    @abstractmethod
    def get_status(self, slot_id: str) -> Optional[str]:
        """Get current status of parking slot"""
        pass
    
    @abstractmethod
    def get_session_id_for_slot(self, slot_id: str) -> Optional[int]:
        """Get the active session_id for a parking slot"""
        pass
    
    @abstractmethod
    def update_session_status(self, session_id: int, status: str) -> bool:
        """Update session status in sessions table"""
        pass
    
    @abstractmethod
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
        pass


class IParkingEventProcessor(ABC):
    """Interface for processing parking events"""
    
    @abstractmethod
    def process_car_parked(
        self, 
        lot_id: int, 
        slot_name: str, 
        distance_cm: float
    ) -> bool:
        """
        Process car_parked event
        
        Steps:
        1. Update DB status: assigned → parked
        2. Get camera and coordinates for lot_id
        3. Detect car bounding box at coordinates
        4. Enlarge bounding box for face detection region
        5. Wait for first face detection using YOLO
        6. Track faces for 15 seconds at 3 fps
        
        Args:
            lot_id: Database parking lot ID
            slot_name: Human-readable name (e.g., "A1")
            distance_cm: Distance measured by ultrasonic sensor
            
        Returns:
            True if processing successful
        """
        pass
    
    @abstractmethod
    def process_car_left(
        self, 
        lot_id: int, 
        slot_name: str, 
        distance_cm: float
    ) -> bool:
        """
        Process car_left event
        
        Steps:
        1. Get camera and coordinates for lot_id
        2. Verify car is NOT present at coordinates
        3. If confirmed, update DB status: parked → available
        
        Args:
            lot_id: Database parking lot ID
            slot_name: Human-readable name (e.g., "A1")
            distance_cm: Distance measured by ultrasonic sensor
            
        Returns:
            True if processing successful
        """
        pass


class IParkingManager(ABC):
    """Main interface for parking manager service"""
    
    @abstractmethod
    def start(self) -> None:
        """
        Start the parking manager service
        
        - Connect to RabbitMQ broker
        - Subscribe to parking events queue
        - Create thread pool (10 threads)
        - Start consuming messages
        """
        pass
    
    @abstractmethod
    def stop(self) -> None:
        """Stop the parking manager service and cleanup resources"""
        pass
    
    @abstractmethod
    def run(self) -> None:
        """
        Main event loop
        
        - Consume MQTT messages
        - For each message, spawn thread from pool
        - Thread processes event (car_parked or car_left)
        - Thread returns to pool after completion
        """
        pass
