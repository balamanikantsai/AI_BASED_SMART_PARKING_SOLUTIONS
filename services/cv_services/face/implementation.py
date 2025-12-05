from __future__ import annotations

import os
import uuid
import tempfile
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any

import cv2
import numpy as np
from deepface import DeepFace

from .interfaces import IFaceService, IFaceTracker


class DeepFaceService(IFaceService):
    """DeepFace-based implementation for face embedding extraction and comparison.

    - Uses RetinaFace detector for face detection
    - Uses Facenet model for embedding extraction
    - Compares embeddings using cosine similarity
    """

    def __init__(self, model_name: str = "Facenet", detector_backend: str = "retinaface") -> None:
        self.model_name = model_name
        self.detector_backend = detector_backend

    def extract_all_faces_embeddings(self, image_path: str) -> List[Dict[str, Any]]:
        """Extract embeddings, bounding boxes, and confidence scores for all faces in the image.
        
        Returns:
            List of dicts with keys: 'embedding', 'bbox', 'confidence'
        """
        results = []
        
        try:
            # Step 1: Detect faces and get bounding boxes + confidence
            face_objs = DeepFace.extract_faces(
                img_path=image_path,
                detector_backend=self.detector_backend,
                enforce_detection=False
            )
            
            if not face_objs:
                return []
            
            # Read the original image once
            img = cv2.imread(image_path)
            if img is None:
                return []
            
            # Step 2: For each detected face, crop it and extract embedding individually
            for face_obj in face_objs:
                facial_area = face_obj.get("facial_area", {})
                confidence = face_obj.get("confidence", 0.0)
                
                # Extract bbox coordinates
                x = facial_area.get("x", 0)
                y = facial_area.get("y", 0)
                w = facial_area.get("w", 0)
                h = facial_area.get("h", 0)
                
                # Crop the face region from the original image
                face_crop = img[y:y+h, x:x+w]
                
                # Save cropped face to temp file
                temp_path = os.path.join(tempfile.gettempdir(), f"temp_face_{uuid.uuid4().hex}.jpg")
                cv2.imwrite(temp_path, face_crop)
                
                try:
                    # Extract embedding for this specific cropped face
                    embedding_data = DeepFace.represent(
                        img_path=temp_path,
                        model_name=self.model_name,
                        detector_backend=self.detector_backend,
                        enforce_detection=False
                    )
                    
                    # Get the embedding (should only have 1 face since we cropped it)
                    if embedding_data and len(embedding_data) > 0:
                        embedding = embedding_data[0].get("embedding", [])
                        
                        results.append({
                            "embedding": embedding,
                            "bbox": facial_area,  # Dict with x, y, w, h
                            "confidence": confidence
                        })
                finally:
                    # Clean up temp file
                    try:
                        os.remove(temp_path)
                    except Exception:
                        pass
                
        except Exception as e:
            print(f"Error extracting faces: {e}")
            return []
        
        return results

    def extract_faces_embeddings_in_region(
        self, 
        image_path: str, 
        region: Tuple[int, int, int, int]
    ) -> List[Dict[str, Any]]:
        """Extract embeddings for faces only within the specified region.
        
        Args:
            image_path: Path to the image
            region: (x1, y1, x2, y2) defining the region
            
        Returns:
            List of dicts with keys: 'embedding', 'bbox', 'confidence'
        """
        x1, y1, x2, y2 = region
        
        # Read and crop the region
        img = cv2.imread(image_path)
        if img is None:
            return []
        
        region_img = img[y1:y2, x1:x2]
        
        # Save region to temp file
        temp_path = os.path.join(tempfile.gettempdir(), f"temp_region_{uuid.uuid4().hex}.jpg")
        cv2.imwrite(temp_path, region_img)
        
        try:
            # Extract embeddings from the region
            results = self.extract_all_faces_embeddings(temp_path)
            
            # Adjust bounding box coordinates back to original image coordinates
            for result in results:
                bbox = result["bbox"]
                if bbox:
                    bbox["x"] += x1
                    bbox["y"] += y1
            
            return results
            
        finally:
            # Clean up temp file
            try:
                os.remove(temp_path)
            except Exception:
                pass

    def find_most_similar_face(
        self, 
        person_embedding: List[float], 
        embeddings_dict: Dict[str, List[float]], 
        threshold: float = 0.6
    ) -> Optional[str]:
        """Find the most similar face by comparing embeddings using cosine similarity.
        
        Args:
            person_embedding: Query embedding vector
            embeddings_dict: Dictionary of {face_id: embedding_vector}
            threshold: Minimum similarity score (0-1, higher is more similar)
            
        Returns:
            The face_id with highest similarity above threshold, or None
        """
        if not embeddings_dict:
            return None
        
        person_vec = np.array(person_embedding)
        best_match = None
        best_similarity = threshold  # Start with threshold as minimum
        
        for face_id, embedding in embeddings_dict.items():
            emb_vec = np.array(embedding)
            
            # Compute cosine similarity
            similarity = self._cosine_similarity(person_vec, emb_vec)
            
            if similarity > best_similarity:
                best_similarity = similarity
                best_match = face_id
        
        return best_match

    def _cosine_similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Calculate cosine similarity between two vectors.
        
        Returns:
            Similarity score between 0 and 1 (1 = identical, 0 = orthogonal)
        """
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return float(dot_product / (norm1 * norm2))

    def is_face_in_frame(self, image_path: str) -> bool:
        """Check if any face is detected in the entire frame.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            True if at least one face is detected, False otherwise
        """
        try:
            face_objs = DeepFace.extract_faces(
                img_path=image_path,
                detector_backend=self.detector_backend,
                enforce_detection=False
            )
            return len(face_objs) > 0
        except Exception as e:
            print(f"Error checking for faces in frame: {e}")
            return False

    def is_face_in_region(self, image_path: str, region: Tuple[int, int, int, int]) -> bool:
        """Check if any face is detected in a specific region of the frame.
        
        Args:
            image_path: Path to the image file
            region: (x1, y1, x2, y2) defining the region to check
            
        Returns:
            True if at least one face is detected in the region, False otherwise
        """
        try:
            x1, y1, x2, y2 = region
            
            # Read and crop the region
            img = cv2.imread(image_path)
            if img is None:
                return False
            
            region_img = img[y1:y2, x1:x2]
            
            # Save region to temp file
            temp_path = os.path.join(tempfile.gettempdir(), f"temp_region_check_{uuid.uuid4().hex}.jpg")
            cv2.imwrite(temp_path, region_img)
            
            try:
                # Detect faces in the region
                face_objs = DeepFace.extract_faces(
                    img_path=temp_path,
                    detector_backend=self.detector_backend,
                    enforce_detection=False
                )
                return len(face_objs) > 0
                
            finally:
                # Clean up temp file
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
                    
        except Exception as e:
            print(f"Error checking for faces in region: {e}")
            return False



class FaceTracker(IFaceTracker):
    """Tracks faces across frames using DeepFace embeddings and confidence scores."""

    def __init__(self, model_name: str = "Facenet", detector_backend: str = "retinaface"):
        self.deepface_service = DeepFaceService(model_name=model_name, detector_backend=detector_backend)
        self.tracked_faces: Dict[str, Dict[str, Any]] = {}  # face_id → face info

    def update_faces(self, frame_path: str, region: Tuple[int, int, int, int]) -> None:
        """Process a new frame, detect faces, and update tracked faces.
        
        Only starts tracking faces that are initially detected inside the region,
        but continues tracking them even if they move outside the region.

        Args:
            frame_path: Path to the current frame image.
            region: (x1, y1, x2, y2) region to extract faces from.
        """
        # Step 1: Detect ALL faces in the entire frame (not just the region)
        all_faces = self.deepface_service.extract_all_faces_embeddings(frame_path)
        
        # Step 2: Separate faces into "in region" and "all faces"
        faces_in_region = []
        for face in all_faces:
            if self._is_bbox_in_region(face["bbox"], region):
                faces_in_region.append(face)
        
        # Step 3: Try to match ALL detected faces (including outside region) with existing tracked faces
        matched_face_ids = set()
        
        for face in all_faces:
            face_bbox = face["bbox"]
            face_conf = face["confidence"]
            face_emb = face["embedding"]
            
            matched_face_id = None
            highest_iou = 0
            
            # Try to match with existing tracked faces
            for face_id, stored_face in self.tracked_faces.items():
                iou = self._compute_iou(face_bbox, stored_face["bbox"])
                
                if iou > 0.5 and iou > highest_iou:
                    matched_face_id = face_id
                    highest_iou = iou
            
            # If matched with existing tracked face, update it
            if matched_face_id:
                matched_face_ids.add(matched_face_id)
                existing_face = self.tracked_faces[matched_face_id]
                
                # Update only if new face has higher confidence
                if face_conf > existing_face["confidence"]:
                    existing_face["embedding"] = face_emb
                    existing_face["confidence"] = face_conf
                
                # Always update bbox to track movement (even outside region)
                existing_face["bbox"] = face_bbox
        
        # Step 4: Add NEW faces ONLY if they are in the region
        for face in faces_in_region:
            face_bbox = face["bbox"]
            face_conf = face["confidence"]
            face_emb = face["embedding"]
            
            # Check if this face was already matched with an existing track
            is_already_tracked = False
            for face_id, stored_face in self.tracked_faces.items():
                iou = self._compute_iou(face_bbox, stored_face["bbox"])
                if iou > 0.5:
                    is_already_tracked = True
                    break
            
            # Only add if it's a new face in the region
            if not is_already_tracked:
                new_face_id = str(uuid.uuid4())
                self.tracked_faces[new_face_id] = {
                    "embedding": face_emb,
                    "confidence": face_conf,
                    "bbox": face_bbox
                }

    def get_tracked_faces(self) -> Dict[str, Dict[str, Any]]:
        """Return the current set of tracked faces."""
        return self.tracked_faces

    # ---------------- Helper Methods ----------------
    def _is_bbox_in_region(self, bbox: Dict[str, int], region: Tuple[int, int, int, int]) -> bool:
        """Check if a bounding box is within the defined region.
        
        Args:
            bbox: Bounding box dict with keys x, y, w, h
            region: Region tuple (x1, y1, x2, y2)
            
        Returns:
            True if the center of the bbox is within the region, False otherwise
        """
        x1, y1, x2, y2 = region
        
        # Calculate center of bounding box
        center_x = bbox["x"] + bbox["w"] // 2
        center_y = bbox["y"] + bbox["h"] // 2
        
        # Check if center is within region
        return x1 <= center_x <= x2 and y1 <= center_y <= y2
    
    def _compute_iou(self, boxA: Dict[str, int], boxB: Dict[str, int]) -> float:
        """Compute Intersection over Union between two bounding boxes."""
        xA = max(boxA["x"], boxB["x"])
        yA = max(boxA["y"], boxB["y"])
        xB = min(boxA["x"] + boxA["w"], boxB["x"] + boxB["w"])
        yB = min(boxA["y"] + boxA["h"], boxB["y"] + boxB["h"])

        interArea = max(0, xB - xA) * max(0, yB - yA)

        boxAArea = boxA["w"] * boxA["h"]
        boxBArea = boxB["w"] * boxB["h"]

        iou = interArea / float(boxAArea + boxBArea - interArea + 1e-6)
        return iou
    

