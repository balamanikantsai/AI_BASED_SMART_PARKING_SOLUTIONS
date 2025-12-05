from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List, Tuple, Dict, Any, Optional


class IFaceTracker(ABC):
    """Interface for tracking faces across frames using embeddings and spatial matching.
    
    This interface defines methods for:
    - Updating tracked faces with new frame data
    - Retrieving currently tracked faces
    - Matching faces across frames using IoU (Intersection over Union) and embeddings
    """

    @abstractmethod
    def update_faces(self, frame_path: str, region: Tuple[int, int, int, int]) -> None:
        """Process a new frame, detect faces in the region, and update tracked faces.
        
        This method should:
        1. Extract faces from the specified region in the frame
        2. Match detected faces with existing tracked faces using spatial overlap (IoU)
        3. Update existing tracks with better embeddings (higher confidence)
        4. Create new tracks for unmatched faces
        
        Args:
            frame_path: Path to the current frame image file
            region: Tuple of (x1, y1, x2, y2) defining the region to track faces in
        """
        raise NotImplementedError

    @abstractmethod
    def get_tracked_faces(self) -> Dict[str, Dict[str, Any]]:
        """Return the current set of tracked faces.
        
        Returns:
            Dictionary mapping face_id (str) to face information:
                - 'embedding': List[float] - face embedding vector
                - 'bbox': Dict[str, int] - current bounding box with keys x, y, w, h
                - 'confidence': float - detection confidence score
        """
        raise NotImplementedError


class IFaceService(ABC):
    """Minimal face-service interface for embedding-based face recognition.

    Requirements:
    - extract_all_faces_embeddings: detect all faces in an image and return embeddings, bounding boxes, and confidence scores
    - extract_faces_embeddings_in_region: detect faces within a specific region and return embeddings, bounding boxes, and confidence scores
    - find_most_similar_face: compare a person embedding against a dictionary of embeddings and return the best match above threshold
    """

    @abstractmethod
    def extract_all_faces_embeddings(self, image_path: str) -> List[Dict[str, Any]]:
        """Detect all faces in image and return their embeddings, bounding boxes, and confidence scores.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            List of dictionaries with keys:
                - 'embedding': List[float] - face embedding vector
                - 'bbox': Dict[str, int] - bounding box with keys x, y, w, h
                - 'confidence': float - detection confidence score
        """
        raise NotImplementedError

    @abstractmethod
    def extract_faces_embeddings_in_region(
        self, 
        image_path: str, 
        region: Tuple[int, int, int, int]
    ) -> List[Dict[str, Any]]:
        """Detect faces only inside the given region (x1, y1, x2, y2) and return embeddings, bounding boxes, and confidence scores.
        
        Args:
            image_path: Path to the image file
            region: Tuple of (x1, y1, x2, y2) defining the region to search
            
        Returns:
            List of dictionaries with keys:
                - 'embedding': List[float] - face embedding vector
                - 'bbox': Dict[str, int] - bounding box with keys x, y, w, h
                - 'confidence': float - detection confidence score
        """
        raise NotImplementedError

    @abstractmethod
    def find_most_similar_face(
        self, 
        person_embedding: List[float], 
        embeddings_dict: Dict[str, List[float]], 
        threshold: float = 0.6
    ) -> Optional[str]:
        """Compare a person embedding against a dictionary of embeddings and return the key of the best match above threshold.
        
        Args:
            person_embedding: The query face embedding vector
            embeddings_dict: Dictionary mapping face IDs/keys to embedding vectors
            threshold: Similarity threshold (higher means more similar, typically 0.0-1.0)
            
        Returns:
            The key of the most similar face if similarity > threshold, otherwise None
        """
        raise NotImplementedError

    @abstractmethod
    def is_face_in_frame(self, image_path: str) -> bool:
        """Check if any face is detected in the entire frame.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            True if at least one face is detected, False otherwise
        """
        raise NotImplementedError

    @abstractmethod
    def is_face_in_region(self, image_path: str, region: Tuple[int, int, int, int]) -> bool:
        """Check if any face is detected in a specific region of the frame.
        
        Args:
            image_path: Path to the image file
            region: (x1, y1, x2, y2) defining the region to check
            
        Returns:
            True if at least one face is detected in the region, False otherwise
        """
        raise NotImplementedError

