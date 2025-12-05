"""
DeepFace service for face embedding extraction.
"""
import numpy as np
from deepface import DeepFace
import cv2
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class DeepFaceService:
    """Service for face embedding extraction using DeepFace."""
    
    def __init__(self, model_name: str = "Facenet", detector_backend: str = "ssd"):
        """Initialize DeepFace service."""
        self.model_name = model_name
        self.detector_backend = detector_backend
        logger.info(f"DeepFace initialized with model={model_name}, detector={detector_backend}")
    
    def extract_embedding(self, face_image: np.ndarray) -> Optional[np.ndarray]:
        """Extract face embedding from face image."""
        try:
            face_image_rgb = cv2.cvtColor(face_image, cv2.COLOR_BGR2RGB)
            
            embedding_objs = DeepFace.represent(
                img_path=face_image_rgb,
                model_name=self.model_name,
                detector_backend=self.detector_backend,
                enforce_detection=True
            )
            
            if len(embedding_objs) > 0:
                embedding = np.array(embedding_objs[0]["embedding"])
                logger.debug(f"Extracted embedding with shape {embedding.shape}")
                return embedding
            else:
                logger.warning("No face detected in image")
                return None
        
        except ValueError as e:
            logger.warning(f"Face detection failed: {e}")
            return None
        except Exception as e:
            logger.error(f"Embedding extraction failed: {e}")
            return None
    
    def extract_embedding_from_bbox(self, frame: np.ndarray, 
                                   person_bbox: tuple,
                                   face_region_ratio: float = 0.3) -> Optional[np.ndarray]:
        """Extract face embedding from person bounding box."""
        try:
            x1, y1, x2, y2 = person_bbox
            person_height = y2 - y1
            face_y2 = int(y1 + person_height * face_region_ratio)
            face_y2 = max(face_y2, y1 + 10)
            
            face_crop = frame[y1:face_y2, x1:x2]
            
            if face_crop.size == 0 or face_crop.shape[0] < 10 or face_crop.shape[1] < 10:
                logger.warning("Face crop too small or empty")
                return None
            
            embedding = self.extract_embedding(face_crop)
            return embedding
        
        except Exception as e:
            logger.error(f"Failed to extract embedding from bbox: {e}")
            return None
