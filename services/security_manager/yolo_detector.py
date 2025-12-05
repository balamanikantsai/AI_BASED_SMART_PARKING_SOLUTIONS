"""
YOLOv8 detector for person and car detection.
"""
import cv2
import numpy as np
from ultralytics import YOLO
from typing import List, Tuple, Dict
import logging
import torch

logger = logging.getLogger(__name__)


class YOLODetector:
    """YOLOv8 detector for person and car detection."""
    
    def __init__(self, model_path: str, confidence_threshold: float = 0.5, 
                 iou_threshold: float = 0.4):
        """Initialize YOLO detector."""
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.iou_threshold = iou_threshold
        
        try:
            # Set torch to allow loading YOLO weights
            torch.serialization.add_safe_globals([type(None)])
            self.model = YOLO(model_path)
            logger.info(f"YOLOv8 model loaded from {model_path}")
        except Exception as e:
            logger.error(f"Failed to load YOLO model: {e}")
            raise
        
        self.PERSON_CLASS_ID = 0
        self.CAR_CLASS_ID = 2
    
    def detect_persons_and_cars(self, frame: np.ndarray) -> Dict[str, List[Tuple[int, int, int, int]]]:
        """Detect persons and cars in a frame."""
        try:
            results = self.model(frame, conf=self.confidence_threshold, 
                               iou=self.iou_threshold, verbose=False)
            
            persons = []
            cars = []
            
            for result in results:
                boxes = result.boxes
                for box in boxes:
                    cls_id = int(box.cls[0])
                    confidence = float(box.conf[0])
                    
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    bbox = (int(x1), int(y1), int(x2), int(y2))
                    
                    if cls_id == self.PERSON_CLASS_ID and confidence >= self.confidence_threshold:
                        persons.append(bbox)
                    elif cls_id == self.CAR_CLASS_ID and confidence >= self.confidence_threshold:
                        cars.append(bbox)
            
            logger.debug(f"Detected {len(persons)} persons and {len(cars)} cars")
            
            return {'persons': persons, 'cars': cars}
        
        except Exception as e:
            logger.error(f"YOLO detection failed: {e}")
            return {'persons': [], 'cars': []}
