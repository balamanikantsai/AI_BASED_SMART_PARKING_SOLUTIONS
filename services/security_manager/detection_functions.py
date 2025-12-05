"""
Detection functions for proximity, whitelist, VLM, and slot finding.
"""
import numpy as np
import cv2
from typing import Tuple, List, Dict, Optional, Any
import logging
from utils import (calculate_bbox_center, point_inside_bbox, 
                  calculate_euclidean_distance, normalize_distance,
                  cosine_similarity, draw_visual_markers)
import google.generativeai as genai
from PIL import Image
import os

logger = logging.getLogger(__name__)

# Initialize Gemini API
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))


def calculate_proximity_distance(person_bbox: Tuple[int, int, int, int],
                                 car_bbox: Tuple[int, int, int, int],
                                 frame_shape: Tuple[int, int]) -> float:
    """
    Calculate normalized proximity distance between person and car.
    
    Args:
        person_bbox: Person bounding box (x1, y1, x2, y2)
        car_bbox: Car bounding box (x1, y1, x2, y2)
        frame_shape: Frame dimensions (height, width)
    
    Returns:
        Normalized distance (0 to 1)
    """
    person_center = calculate_bbox_center(person_bbox)
    car_center = calculate_bbox_center(car_bbox)
    
    # Calculate Euclidean distance
    distance = calculate_euclidean_distance(person_center, car_center)
    
    # Normalize by frame diagonal
    normalized_distance = normalize_distance(distance, frame_shape)
    
    return normalized_distance


def find_slot_from_bbox(car_bbox: Tuple[int, int, int, int],
                        slot_coordinates: List[Dict[str, any]]) -> Optional[str]:
    """
    Find which parking slot a car bbox belongs to by checking distance to slot coordinate.
    Uses nearest slot within reasonable distance instead of strict bbox containment.
    
    Args:
        car_bbox: Car bounding box (x1, y1, x2, y2)
        slot_coordinates: List of slot coordinate dicts with slot_id, coordinate_x, coordinate_y
    
    Returns:
        Slot ID if found, None otherwise
    """
    car_center_x = (car_bbox[0] + car_bbox[2]) // 2
    car_center_y = (car_bbox[1] + car_bbox[3]) // 2
    car_center = (car_center_x, car_center_y)
    
    # Find nearest slot within threshold (300 pixels)
    nearest_slot = None
    min_distance = float('inf')
    distance_threshold = 300  # pixels
    
    for slot in slot_coordinates:
        slot_point = (slot['coordinate_x'], slot['coordinate_y'])
        
        # Calculate Euclidean distance
        dx = car_center[0] - slot_point[0]
        dy = car_center[1] - slot_point[1]
        distance = (dx**2 + dy**2) ** 0.5
        
        logger.debug(f"Car center {car_center} -> Slot {slot['slot_id']} {slot_point}: distance={distance:.1f}")
        
        if distance < min_distance and distance < distance_threshold:
            min_distance = distance
            nearest_slot = slot['slot_id']
    
    if nearest_slot:
        logger.info(f"Car bbox matched to slot {nearest_slot} (distance: {min_distance:.1f}px)")
        return nearest_slot
    
    logger.debug(f"Car bbox at {car_center} did not match any parking slot (min distance: {min_distance:.1f}px)")
    return None


def whitelist_check(person_embedding: np.ndarray,
                   whitelist_embeddings: List[np.ndarray],
                   threshold: float = 0.6) -> bool:
    """
    Check if person embedding matches any whitelist embedding.
    
    Args:
        person_embedding: Person's face embedding
        whitelist_embeddings: List of authorized face embeddings
        threshold: Similarity threshold (0 to 1)
    
    Returns:
        True if person is in whitelist (authorized), False otherwise
    """
    if not whitelist_embeddings:
        logger.debug("Whitelist is empty, person not authorized")
        return False
    
    for whitelist_embedding in whitelist_embeddings:
        similarity = cosine_similarity(person_embedding, whitelist_embedding)
        
        if similarity >= threshold:
            logger.debug(f"Person matched whitelist (similarity={similarity:.3f})")
            return True
    
    logger.debug("Person not in whitelist")
    return False


def vlm_depth_and_behavior_analysis(frame: np.ndarray,
                                   person_bbox: Tuple[int, int, int, int],
                                   car_bbox: Tuple[int, int, int, int],
                                   draw_markers: bool = True) -> Dict[str, Any]:
    """
    Perform VLM-based depth and behavior analysis using Gemini.
    
    Args:
        frame: Input image frame
        person_bbox: Person bounding box
        car_bbox: Car bounding box
        draw_markers: Whether to draw visual markers (circles)
    
    Returns:
        Analysis result dictionary with distance, behavior, risk_level, confidence
    """
    try:
        # Draw visual markers if enabled
        if draw_markers:
            marked_frame = draw_visual_markers(frame, person_bbox, car_bbox)
        else:
            marked_frame = frame.copy()
        
        # Convert to PIL Image
        marked_frame_rgb = cv2.cvtColor(marked_frame, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(marked_frame_rgb)
        
        # Construct VLM prompt
        prompt = """
You are a parking security AI analyzing potential vehicle intrusions. 

In this image, there are TWO GREEN CIRCLES marking:
1. A PERSON (one circle on their body center)
2. A PARKED CAR (one circle on the car center)

Your task: Analyze the distance and behavior to determine intrusion risk.

**DISTANCE ANALYSIS:**
- TOUCHING/VERY CLOSE (<0.5m): Person is directly touching or within arm's reach of the car
- CLOSE (0.5-2m): Person is nearby but not touching
- FAR (>2m): Person is distant from the car

**BEHAVIOR ANALYSIS:**
- SUSPICIOUS: Person appears to be touching car, looking into windows, trying door handles, or exhibiting theft-like behavior
- NEUTRAL: Person walking past, standing nearby without interaction
- AUTHORIZED: Person appears to be the owner (entering/exiting vehicle normally)

Respond in this EXACT JSON format:
{
  "distance": "TOUCHING/VERY CLOSE" or "CLOSE" or "FAR",
  "behavior": "SUSPICIOUS" or "NEUTRAL" or "AUTHORIZED",
  "risk_level": "high" or "medium" or "low",
  "confidence": 0.0-1.0,
  "reasoning": "Brief explanation"
}

Be precise. If person is touching/very close AND suspicious → HIGH RISK.
"""
        
        # Call Gemini VLM
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content([prompt, pil_image])
        
        # Parse response
        response_text = response.text.strip()
        
        # Extract JSON (handle markdown code blocks)
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        # Parse JSON
        import json
        analysis = json.loads(response_text)
        
        logger.info(f"VLM Analysis: distance={analysis['distance']}, "
                   f"behavior={analysis['behavior']}, risk={analysis['risk_level']}")
        
        return analysis
    
    except Exception as e:
        logger.error(f"VLM analysis failed: {e}")
        
        # Return default analysis on error
        return {
            "distance": "unknown",
            "behavior": "unknown",
            "risk_level": "medium",
            "confidence": 0.0,
            "reasoning": f"Analysis failed: {str(e)}"
        }


def check_ignore_list(person_embedding: np.ndarray,
                     ignore_list: List[np.ndarray],
                     threshold: float = 0.6) -> bool:
    """
    Check if person embedding is in per-slot ignore list.
    
    Args:
        person_embedding: Person's face embedding
        ignore_list: List of ignored embeddings for this slot
        threshold: Similarity threshold
    
    Returns:
        True if person should be ignored (already processed), False otherwise
    """
    if not ignore_list:
        return False
    
    for ignored_embedding in ignore_list:
        similarity = cosine_similarity(person_embedding, ignored_embedding)
        
        if similarity >= threshold:
            logger.debug(f"Person in ignore list (similarity={similarity:.3f})")
            return True
    
    return False
