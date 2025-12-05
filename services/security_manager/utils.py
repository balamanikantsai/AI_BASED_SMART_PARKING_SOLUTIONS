"""
Utility functions for intrusion detection system.
"""
import numpy as np
import cv2
from typing import Tuple, List, Dict, Any


def calculate_bbox_center(bbox: Tuple[int, int, int, int]) -> Tuple[float, float]:
    """Calculate the center point of a bounding box."""
    x1, y1, x2, y2 = bbox
    center_x = (x1 + x2) / 2
    center_y = (y1 + y2) / 2
    return center_x, center_y


def point_inside_bbox(point: Tuple[float, float], bbox: Tuple[int, int, int, int]) -> bool:
    """Check if a point is inside a bounding box."""
    x, y = point
    x1, y1, x2, y2 = bbox
    return x1 <= x <= x2 and y1 <= y <= y2


def calculate_euclidean_distance(point1: Tuple[float, float], point2: Tuple[float, float]) -> float:
    """Calculate Euclidean distance between two points."""
    x1, y1 = point1
    x2, y2 = point2
    return np.sqrt((x2 - x1)**2 + (y2 - y1)**2)


def normalize_distance(distance: float, frame_shape: Tuple[int, int]) -> float:
    """Normalize distance by frame diagonal (used for proximity threshold)."""
    height, width = frame_shape[:2]
    frame_diagonal = np.sqrt(height**2 + width**2)
    return distance / frame_diagonal


def cosine_similarity(embedding1: np.ndarray, embedding2: np.ndarray) -> float:
    """Calculate cosine similarity between two embeddings."""
    embedding1_norm = embedding1 / np.linalg.norm(embedding1)
    embedding2_norm = embedding2 / np.linalg.norm(embedding2)
    similarity = np.dot(embedding1_norm, embedding2_norm)
    similarity = (similarity + 1) / 2  # Convert to 0-1 range
    return float(similarity)


def draw_visual_markers(frame: np.ndarray, person_bbox: Tuple[int, int, int, int], 
                        car_bbox: Tuple[int, int, int, int], 
                        color: Tuple[int, int, int] = (0, 255, 0),
                        thickness: int = 3) -> np.ndarray:
    """Draw visual markers (circles) on person and car centers for VLM analysis."""
    frame_copy = frame.copy()
    
    person_center = calculate_bbox_center(person_bbox)
    car_center = calculate_bbox_center(car_bbox)
    
    # Draw circles on centers
    cv2.circle(frame_copy, (int(person_center[0]), int(person_center[1])), 
               radius=15, color=color, thickness=thickness)
    cv2.circle(frame_copy, (int(car_center[0]), int(car_center[1])), 
               radius=15, color=color, thickness=thickness)
    
    # Draw line between centers
    cv2.line(frame_copy, 
             (int(person_center[0]), int(person_center[1])),
             (int(car_center[0]), int(car_center[1])),
             color=color, thickness=2)
    
    return frame_copy


def crop_face_from_bbox(frame: np.ndarray, person_bbox: Tuple[int, int, int, int],
                        face_region_ratio: float = 0.3) -> np.ndarray:
    """Crop face region from person bounding box (upper portion)."""
    x1, y1, x2, y2 = person_bbox
    person_height = y2 - y1
    face_y2 = int(y1 + person_height * face_region_ratio)
    face_crop = frame[y1:face_y2, x1:x2]
    return face_crop


def bbox_area(bbox: Tuple[int, int, int, int]) -> int:
    """Calculate area of bounding box."""
    x1, y1, x2, y2 = bbox
    return (x2 - x1) * (y2 - y1)


def is_valid_detection(bbox: Tuple[int, int, int, int], 
                       frame_shape: Tuple[int, int],
                       min_area: int = 500) -> bool:
    """Validate if detection is reasonable (not too small, within frame bounds)."""
    height, width = frame_shape[:2]
    x1, y1, x2, y2 = bbox
    
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
        return False
    if bbox_area(bbox) < min_area:
        return False
    if x2 <= x1 or y2 <= y1:
        return False
    
    return True


def format_intrusion_alert(camera_id: str, slot_id: str, person_id: str,
                          session_id: str, timestamp: str,
                          vlm_analysis: Dict[str, Any]) -> Dict[str, Any]:
    """Format intrusion alert data for MQTT publishing."""
    alert = {
        "alert_type": "parking_intrusion",
        "camera_id": camera_id,
        "slot_id": slot_id,
        "person_id": person_id,
        "session_id": session_id,
        "timestamp": timestamp,
        "distance_analysis": vlm_analysis.get("distance", "unknown"),
        "behavior_analysis": vlm_analysis.get("behavior", "unknown"),
        "risk_level": vlm_analysis.get("risk_level", "medium"),
        "confidence": vlm_analysis.get("confidence", 0.0)
    }
    return alert
