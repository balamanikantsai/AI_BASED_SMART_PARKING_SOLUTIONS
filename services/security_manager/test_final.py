"""
Intelligent Parking Intrusion Detection System - Final Implementation
Complete Whitelist Matching + VLM Depth & Behavior Analysis
"""

import os
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'  # Suppress TensorFlow warnings
os.environ['CUDA_VISIBLE_DEVICES'] = '-1'  # Disable GPU to avoid memory issues

import cv2
import numpy as np
from ultralytics import YOLO
import threading
import time
import sqlite3
import pickle
from deepface import DeepFace
from shapely.geometry import Point, Polygon
import json
from datetime import datetime
from PIL import Image
import base64
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ================================
# CONFIGURATION
# ================================
VIDEO_PATHS = [
    "test_video_1_single_intrusion.mp4",
    "test_2_mixed.mp4"
]
YOLO_MODEL_PATH = "models/yolov8n.pt"
DATABASE_PATH = "parking_system.db"
OUTPUT_DIR = "vlm_analysis_output"
ANALYSIS_JSON = "vlm_analysis_results.json"
PROXIMITY_THRESHOLD = 0.15  # 15% of frame diagonal
SIMILARITY_THRESHOLD = 0.6  # For face matching
IGNORE_SIMILARITY_THRESHOLD = 0.80 # Higher threshold for ignoring already-seen faces

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "YOUR_API_KEY_HERE")
GEMINI_API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
GEMINI_API_DELAY = 2.0  # Delay between API calls to avoid rate limiting

# Global variables
ignored_embeddings_by_slot = {}  # Format: {slot_id: [embedding1, embedding2, ...]}
ignored_embeddings_lock = threading.Lock()
thread_count = 0
thread_count_lock = threading.Lock()
analysis_results = []
analysis_results_lock = threading.Lock()
vlm_call_count = 0  # Track VLM calls
vlm_call_count_lock = threading.Lock()
MAX_VLM_CALLS = 5  # Stop after 5 VLM calls
stop_processing = False  # Flag to stop video processing
stop_processing_lock = threading.Lock()
deepface_lock = threading.Lock()  # Prevent concurrent DeepFace calls
vlm_timing_data = []  # Store timing information for each VLM call
vlm_timing_lock = threading.Lock()

# Colors for visualization
PERSON_COLOR = (0, 255, 0)  # Green dot for person
CAR_COLOR = (255, 0, 0)     # Blue dot for car

# ================================
# DEEPFACE MODEL PRE-LOADING
# ================================
print("[INIT] Pre-loading DeepFace models (Facenet + RetinaFace)...")
preload_start = time.time()

# Create a small dummy image to force model loading
dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
try:
    DeepFace.represent(
        img_path=dummy_img,
        model_name="Facenet",
        detector_backend="retinaface",
        enforce_detection=False
    )
    preload_time = time.time() - preload_start
    print(f"[INIT] DeepFace models loaded successfully in {preload_time:.2f}s")
    print("[INIT] Models will be reused for all face extractions (FAST!)")
except Exception as e:
    print(f"[WARNING] DeepFace pre-loading failed: {e}")
    print("[WARNING] Models will be loaded on first use (slower)")

# ================================
# UTILITY FUNCTIONS
# ================================

def point_in_polygon(point, polygon_coords):
    """Check if a point is inside a polygon using Shapely"""
    point_obj = Point(point[0], point[1])
    polygon_points = [(coord['x'], coord['y']) for coord in polygon_coords]
    polygon_obj = Polygon(polygon_points)
    return polygon_obj.contains(point_obj)

def get_parking_slot_from_car_bbox(car_bbox, parking_slots, frame_width, frame_height):
    """Determine which parking slot the car is in (with coordinate scaling)"""
    car_center_x = (car_bbox[0] + car_bbox[2]) / 2
    car_center_y = (car_bbox[1] + car_bbox[3]) / 2
    car_center = (car_center_x, car_center_y)
    
    # Reference image size
    ref_width = 1408
    ref_height = 768
    
    # Scaling factors
    scale_x = frame_width / ref_width
    scale_y = frame_height / ref_height
    
    for slot_id, slot_data in parking_slots.items():
        scaled_coords = [
            {'x': coord['x'] * scale_x, 'y': coord['y'] * scale_y}
            for coord in slot_data['coordinates']
        ]
        
        if point_in_polygon(car_center, scaled_coords):
            return slot_id
    
    return None

def load_parking_slots_from_db():
    """Load parking slot coordinates from database"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT slot_id, location FROM parking_slot")
    rows = cursor.fetchall()
    
    parking_slots = {}
    for row in rows:
        slot_id = row[0]
        location_json = row[1]
        coordinates = json.loads(location_json)
        parking_slots[slot_id] = {
            'slot_id': slot_id,
            'coordinates': coordinates
        }
    
    conn.close()
    return parking_slots

def get_session_id_from_slot(slot_id):
    """Get session_id from parking slot_id"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT session_id FROM sessions WHERE slot_id = ?", (slot_id,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return result[0]
    return None

def get_embeddings_from_session(session_id):
    """Get all face embeddings for a session from database"""
    conn = sqlite3.connect(DATABASE_PATH)
    cursor = conn.cursor()
    
    cursor.execute("SELECT embedding FROM people_info WHERE session_id = ?", (session_id,))
    rows = cursor.fetchall()
    conn.close()
    
    embeddings = []
    for row in rows:
        embedding_blob = row[0]
        embedding = pickle.loads(embedding_blob)
        embeddings.append(embedding)
    
    return embeddings

def compare_embeddings(embedding1, embedding2):
    """Compare two embeddings using cosine similarity"""
    embedding1 = np.array(embedding1).flatten()
    embedding2 = np.array(embedding2).flatten()
    
    dot_product = np.dot(embedding1, embedding2)
    norm1 = np.linalg.norm(embedding1)
    norm2 = np.linalg.norm(embedding2)
    
    similarity = dot_product / (norm1 * norm2)
    return similarity

def extract_face_embedding(frame, person_bbox):
    """Extract face embedding from person bounding box"""
    global deepface_lock
    
    extraction_start = time.time()
    
    x1, y1, x2, y2 = person_bbox
    person_crop = frame[int(y1):int(y2), int(x1):int(x2)]
    
    if person_crop.size == 0:
        return None
    
    try:
        with deepface_lock:
            deepface_start = time.time()
            result = DeepFace.represent(
                img_path=person_crop,
                model_name="Facenet",
                detector_backend="retinaface",
                enforce_detection=False
            )
            deepface_time = time.time() - deepface_start
        
        if result and len(result) > 0:
            embedding = result[0]['embedding']
            total_time = time.time() - extraction_start
            print(f"    [TIMING] Face extraction: {total_time:.2f}s (DeepFace: {deepface_time:.2f}s, Wait: {total_time - deepface_time:.2f}s)")
            return np.array(embedding)
        else:
            return None
            
    except Exception as e:
        print(f"    [ERROR] Face extraction failed: {e}")
        return None

# ================================
# VLM ANALYSIS FUNCTIONS
# ================================

def create_marked_image(frame, person_bbox, car_bbox):
    """Create image with colored dots marking person and car"""
    marked_image = frame.copy()
    
    person_center = (
        int((person_bbox[0] + person_bbox[2]) / 2),
        int((person_bbox[1] + person_bbox[3]) / 2)
    )
    car_center = (
        int((car_bbox[0] + car_bbox[2]) / 2),
        int((car_bbox[1] + car_bbox[3]) / 2)
    )
    
    cv2.circle(marked_image, person_center, 20, PERSON_COLOR, -1)
    cv2.circle(marked_image, car_center, 20, CAR_COLOR, -1)
    
    cv2.circle(marked_image, person_center, 20, (255, 255, 255), 3)
    cv2.circle(marked_image, car_center, 20, (255, 255, 255), 3)
    
    cv2.putText(marked_image, "PERSON", (person_center[0] - 40, person_center[1] - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, PERSON_COLOR, 2)
    cv2.putText(marked_image, "CAR", (car_center[0] - 20, car_center[1] - 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, CAR_COLOR, 2)
    
    return marked_image

def vlm_depth_analysis(marked_image):
    """VLM Depth Analysis: Check if person and car are actually close"""
    start_time = time.time()
    
    marked_image_rgb = cv2.cvtColor(marked_image, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(marked_image_rgb)
    
    import io
    buffer = io.BytesIO()
    pil_image.save(buffer, format="JPEG")
    image_base64 = base64.b64encode(buffer.getvalue()).decode()
    
    prep_time = time.time() - start_time
    
    prompt = """
You are analyzing a parking lot surveillance image. Two objects are marked with colored dots:
- GREEN DOT: Person
- BLUE DOT: Car

TASK: Determine if the person (green dot) and car (blue dot) are ACTUALLY CLOSE to each other in 3D space.

Consider:
1. Depth perception: Are they on the same depth plane or is one in foreground/background?
2. Physical proximity: If they are on the same plane, are they within touching distance?
3. Visual occlusion: Does the person appear to be directly interacting with or standing next to the car?

Return your analysis in JSON format:
{
    "are_close": true/false,
    "explanation": "Brief explanation of why they are or aren't close (2-3 sentences)"
}

IMPORTANT: 
- Return ONLY the JSON object, no additional text
- If they appear close in 2D but are actually far apart in depth, return false
- If person is standing next to or touching the car, return true
"""
    
    try:
        api_start = time.time()
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": image_base64
                        }
                    }
                ]
            }]
        }
        
        time.sleep(GEMINI_API_DELAY)
        
        response = requests.post(GEMINI_API_URL, json=payload, timeout=30)
        response.raise_for_status()
        api_time = time.time() - api_start
        
        result_data = response.json()
        response_text = result_data['candidates'][0]['content']['parts'][0]['text'].strip()
        
        if response_text.startswith("```json"):
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif response_text.startswith("```"):
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        result = json.loads(response_text)
        result['api_time'] = api_time
        result['prep_time'] = prep_time
        
        print(f"    [TIMING] Prep: {prep_time:.2f}s, API: {api_time:.2f}s, Total: {prep_time + api_time:.2f}s")
        
        return result
        
    except Exception as e:
        print(f"    [ERROR] VLM depth analysis failed: {e}")
        return {
            "are_close": True,
            "explanation": f"VLM analysis failed, assuming close. Error: {str(e)[:100]}",
            "api_time": 0,
            "prep_time": prep_time
        }

def vlm_behavior_analysis(marked_image, slot_id):
    """VLM Behavior Analysis: Analyze what the person is doing near the car"""
    start_time = time.time()
    
    marked_image_rgb = cv2.cvtColor(marked_image, cv2.COLOR_BGR2RGB)
    pil_image = Image.fromarray(marked_image_rgb)
    
    import io
    buffer = io.BytesIO()
    pil_image.save(buffer, format="JPEG")
    image_base64 = base64.b64encode(buffer.getvalue()).decode()
    
    prep_time = time.time() - start_time
    
    prompt = f"""
You are analyzing a parking lot surveillance image for security purposes. Two objects are marked:
- GREEN DOT: Person
- BLUE DOT: Car (in parking slot {slot_id})

TASK: Analyze the person's behavior and determine if there is any security threat.

Analyze:
1. What is the person doing? (walking past, standing near, touching car, looking inside, breaking in, etc.)
2. Body posture and orientation relative to the car
3. Any suspicious actions or tools visible
4. Overall context and intent

Return your analysis in JSON format:
{{
    "behavior": "Brief description of what the person is doing (1-2 sentences)",
    "threat_level": "none/low/medium/high",
    "threat_description": "Explanation of any potential threat or 'No threat detected' (2-3 sentences)"
}}

Threat Level Guidelines:
- none: Person walking past, not interacting with car
- low: Person standing near car, possibly owner
- medium: Person touching car, looking inside windows, circling vehicle
- high: Person attempting to break in, using tools, prying doors/windows

IMPORTANT: Return ONLY the JSON object, no additional text
"""
    
    try:
        api_start = time.time()
        payload = {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": "image/jpeg",
                            "data": image_base64
                        }
                    }
                ]
            }]
        }
        
        time.sleep(GEMINI_API_DELAY)
        
        response = requests.post(GEMINI_API_URL, json=payload, timeout=30)
        response.raise_for_status()
        api_time = time.time() - api_start
        
        result_data = response.json()
        response_text = result_data['candidates'][0]['content']['parts'][0]['text'].strip()
        
        if response_text.startswith("```json"):
            response_text = response_text.split("```json")[1].split("```")[0].strip()
        elif response_text.startswith("```"):
            response_text = response_text.split("```")[1].split("```")[0].strip()
        
        result = json.loads(response_text)
        result['api_time'] = api_time
        result['prep_time'] = prep_time
        
        print(f"    [TIMING] Prep: {prep_time:.2f}s, API: {api_time:.2f}s, Total: {prep_time + api_time:.2f}s")
        
        return result
        
    except Exception as e:
        print(f"    [ERROR] VLM behavior analysis failed: {e}")
        return {
            "behavior": f"Analysis failed: {e}",
            "threat_level": "unknown",
            "threat_description": "Unable to analyze behavior due to error",
            "api_time": 0,
            "prep_time": prep_time
        }

# ================================
# THREAD FUNCTION - COMPLETE ANALYSIS
# ================================

def complete_analysis_thread(thread_id, frame, person_bbox, car_bbox, parking_slots, camera_id, frame_number, frame_timestamp):
    """Complete analysis thread with whitelist matching + VLM analysis"""
    global thread_count, analysis_results, vlm_call_count, stop_processing, vlm_timing_data
    
    thread_start_time = time.time()
    
    try:
        print(f"\n{'='*80}")
        print(f"[THREAD {thread_id}] Starting complete analysis...")
        print(f"  Camera: {camera_id}, Frame: {frame_number}")
        print(f"  Person bbox: {person_bbox}")
        print(f"  Car bbox: {car_bbox}")
        print("="*80)
        
        frame_height, frame_width = frame.shape[:2]
        
        # ANALYSIS THREAD STEP 1: Find parking slot. 
        #   1.1: Calls get_parking_slot_from_car_bbox() to identify which pre-defined parking space the car is in.
        slot_id = get_parking_slot_from_car_bbox(car_bbox, parking_slots, frame_width, frame_height)
        print(f"  [STEP 1] Parking slot: {slot_id}")
        
        if not slot_id:
            print(f"  [END] Car not in any parking slot. Ending thread.")
            with thread_count_lock:
                thread_count -= 1
            return
        
        # ANALYSIS THREAD STEP 2: Get session.
        #   2.1: Calls get_session_id_from_slot() to query the database for an active session associated with the slot.
        session_id = get_session_id_from_slot(slot_id)
        print(f"  [STEP 2] Session ID: {session_id}")
        
        if not session_id:
            print(f"  [END] No session for slot {slot_id}. Ending thread.")
            with thread_count_lock:
                thread_count -= 1
            return
        
        # ANALYSIS THREAD STEP 3: Get authorized embeddings.
        #   3.1: Calls get_embeddings_from_session() to retrieve the stored face embeddings of the authorized user(s).
        authorized_embeddings = get_embeddings_from_session(session_id)
        print(f"  [STEP 3] Found {len(authorized_embeddings)} authorized embeddings")
        
        if not authorized_embeddings:
            print(f"  [END] No embeddings found. Ending thread.")
            with thread_count_lock:
                thread_count -= 1
            return
        
        # ANALYSIS THREAD STEP 4: Extract face from person.
        #   4.1: Calls extract_face_embedding() which uses DeepFace to generate a vector representation of the detected person's face.
        print(f"  [STEP 4] Extracting face embedding...")
        detected_embedding = extract_face_embedding(frame, person_bbox)
        
        if detected_embedding is None:
            print(f"  [END] Could not extract face. Ending thread.")
            with thread_count_lock:
                thread_count -= 1
            return
        
        print(f"  [STEP 4] Face extracted (128-dim)")
        
        # ANALYSIS THREAD STEP 5: Compare embeddings (Whitelist Check).
        #   5.1: Loops through authorized embeddings and calls compare_embeddings() to calculate cosine similarity against the detected face.
        print(f"  [STEP 5] Comparing with authorized faces...")
        max_similarity = 0.0
        match_found = False
        
        for i, auth_embedding in enumerate(authorized_embeddings):
            similarity = compare_embeddings(detected_embedding, auth_embedding)
            print(f"    Face {i+1}: Similarity = {similarity:.4f}")
            
            if similarity > max_similarity:
                max_similarity = similarity
            
            if similarity >= SIMILARITY_THRESHOLD:
                match_found = True
                print(f"    MATCH FOUND! (similarity: {similarity:.4f})")
                break
        
        # If match found: AUTHORIZED - End thread
        if match_found:
            print(f"  [RESULT] AUTHORIZED - Person matches owner of {slot_id}")
            print(f"  [END] Thread completed. No further analysis needed.")
            
            with thread_count_lock:
                thread_count -= 1
            return
        
        # No match: Proceed to VLM analysis
        print(f"  [RESULT] UNAUTHORIZED (max similarity: {max_similarity:.4f})")
        
        # Check if we've reached VLM call limit
        with vlm_call_count_lock:
            if vlm_call_count >= MAX_VLM_CALLS:
                print(f"  [SKIP] VLM call limit reached ({MAX_VLM_CALLS}). Ending thread.")
                with thread_count_lock:
                    thread_count -= 1
                return
            vlm_call_count += 1
            current_vlm_call = vlm_call_count
        
        # ANALYSIS THREAD STEP 6: VLM Analysis (for Unauthorized Persons).
        #   6.1: Calls create_marked_image() to generate a visual aid for the VLM.
        #   6.2: Calls vlm_depth_analysis() to ask the VLM to confirm 3D proximity.
        #   6.3: Calls vlm_behavior_analysis() to ask the VLM to assess the person's actions and assign a threat level.
        print(f"\n{'#'*80}")
        print(f"  [STEP 6] Starting VLM analysis (Call {current_vlm_call}/{MAX_VLM_CALLS})...")
        print(f"{'#'*80}\n")
        
        vlm_start_time = time.time()
        frame_to_vlm_time = vlm_start_time - frame_timestamp
        print(f"  [TIMING] Time from frame detection to VLM start: {frame_to_vlm_time:.2f}s")
        
        # Step 6a: Create marked image for VLM
        marked_image = create_marked_image(frame, person_bbox, car_bbox)
        marked_image_path = f"{OUTPUT_DIR}/marked_thread_{thread_id:02d}.jpg"
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        cv2.imwrite(marked_image_path, marked_image)
        print(f"  [STEP 6a] Marked image saved: {marked_image_path}")
        
        # Step 6b: VLM Depth Analysis to confirm 3D proximity
        print(f"  [STEP 6b] VLM Depth Analysis...")
        depth_result = vlm_depth_analysis(marked_image)
        print(f"\n  >>> DEPTH ANALYSIS RESULT <<<")
        print(f"    Are close: {depth_result['are_close']}")
        print(f"    Explanation: {depth_result['explanation']}")
        print()
        
        # If NOT actually close: Don't add to ignore list, end thread
        if not depth_result['are_close']:
            print(f"  [END] Person and car NOT actually close. May need future verification.")
            print(f"  [END] NOT adding to ignore list. Thread completed.")
            
            with thread_count_lock:
                thread_count -= 1
            return
        
        # Step 6c: VLM Behavior Analysis to determine threat
        print(f"  [STEP 6c] VLM Behavior Analysis...")
        behavior_result = vlm_behavior_analysis(marked_image, slot_id)
        print(f"\n  >>> BEHAVIOR ANALYSIS RESULT <<<")
        print(f"    Behavior: {behavior_result['behavior']}")
        print(f"    Threat Level: {behavior_result['threat_level']}")
        print(f"    Threat: {behavior_result['threat_description']}")
        print()
        
        # Calculate total VLM time
        total_vlm_time = time.time() - vlm_start_time
        total_thread_time = time.time() - thread_start_time
        
        # Store timing data
        timing_record = {
            "vlm_call_number": current_vlm_call,
            "camera_id": camera_id,
            "frame_number": frame_number,
            "frame_to_vlm_start": frame_to_vlm_time,
            "depth_prep_time": depth_result.get('prep_time', 0),
            "depth_api_time": depth_result.get('api_time', 0),
            "behavior_prep_time": behavior_result.get('prep_time', 0),
            "behavior_api_time": behavior_result.get('api_time', 0),
            "total_vlm_time": total_vlm_time,
            "total_thread_time": total_thread_time
        }
        with vlm_timing_lock:
            vlm_timing_data.append(timing_record)
        
        print(f"  [TIMING] Total VLM processing: {total_vlm_time:.2f}s")
        print(f"  [TIMING] Total thread time: {total_thread_time:.2f}s")
        
        # Check if we should stop processing after this VLM call
        with vlm_call_count_lock:
            if vlm_call_count >= MAX_VLM_CALLS:
                print(f"\n{'#'*80}")
                print(f"  [STOP] Reached VLM call limit ({MAX_VLM_CALLS})")
                print(f"  [STOP] Setting stop flag to end video processing")
                print(f"{'#'*80}\n")
                with stop_processing_lock:
                    stop_processing = True
        
        # ANALYSIS THREAD STEP 7: Save complete analysis to a structured record.
        #   7.1: Compiles all collected data (timestamps, IDs, bbox, results) into a dictionary.
        #   7.2: Appends the dictionary to the global 'analysis_results' list for final saving.
        analysis_record = {
            "timestamp": datetime.now().isoformat(),
            "thread_id": thread_id,
            "camera_id": camera_id,
            "frame_number": frame_number,
            "parking_slot_id": slot_id,
            "session_id": session_id,
            "person_bbox": {
                "x1": float(person_bbox[0]),
                "y1": float(person_bbox[1]),
                "x2": float(person_bbox[2]),
                "y2": float(person_bbox[3])
            },
            "car_bbox": {
                "x1": float(car_bbox[0]),
                "y1": float(car_bbox[1]),
                "x2": float(car_bbox[2]),
                "y2": float(car_bbox[3])
            },
            "face_matching": {
                "max_similarity": float(max_similarity),
                "threshold": SIMILARITY_THRESHOLD,
                "match_found": match_found
            },
            "depth_analysis": depth_result,
            "behavior_analysis": behavior_result,
            "marked_image_path": marked_image_path
        }
        
        with analysis_results_lock:
            analysis_results.append(analysis_record)
        
        print(f"  [STEP 7] Analysis saved to results")
        
        # ANALYSIS THREAD STEP 8: Add person to ignore list to prevent re-analysis.
        #   8.1: Adds the detected person's face embedding to an in-memory list for the current parking slot.
        with ignored_embeddings_lock:
            if slot_id not in ignored_embeddings_by_slot:
                ignored_embeddings_by_slot[slot_id] = []
            ignored_embeddings_by_slot[slot_id].append(detected_embedding)
        print(f"  [STEP 8] Added person to ignore list for slot {slot_id}")
        
        print(f"\n{'='*80}")
        print(f"  [END] Thread {thread_id} completed successfully")
        print(f"{'='*80}\n")
        
        with thread_count_lock:
            thread_count -= 1
    
    except Exception as e:
        print(f"[THREAD {thread_id}] ERROR: {e}")
        import traceback
        traceback.print_exc()
        with thread_count_lock:
            thread_count -= 1

# ================================
# MAIN PROCESSING
# ================================

def process_videos():
    """Process all videos with complete analysis"""
    global thread_count, analysis_results, stop_processing
    
    print("=" * 80)
    print("INTELLIGENT PARKING INTRUSION DETECTION SYSTEM")
    print(f"VLM Call Limit: {MAX_VLM_CALLS} (will stop after reaching limit)")
    print("=" * 80)
    
    # MAIN WORKFLOW STEP 1: Initialization.
    #   1.1: Checks for API key.
    #   1.2: Calls YOLO() to load the object detection model.
    #   1.3: Calls load_parking_slots_from_db() to get slot coordinates.
    
    # Check API key
    if GEMINI_API_KEY == "YOUR_API_KEY_HERE":
        print("\n[WARNING] Gemini API key not set!")
        print("Please set GEMINI_API_KEY in the .env file.")
        print("VLM analysis will fail without a valid API key.")
        response = input("\nContinue anyway? (y/n): ")
        if response.lower() != 'y':
            return
    
    # Load YOLO model
    print("\n[INIT] Loading YOLO model...")
    model = YOLO(YOLO_MODEL_PATH)
    
    # Load parking slots
    print("\n[INIT] Loading parking slots from database...")
    parking_slots = load_parking_slots_from_db()
    print(f"[INIT] Loaded {len(parking_slots)} parking slots: {list(parking_slots.keys())}")
    
    # MAIN WORKFLOW STEP 2: Video Loop.
    #   2.1: Iterates through each video file specified in VIDEO_PATHS.
    #   2.2: Calls cv2.VideoCapture() to open the video file.
    for video_idx, video_path in enumerate(VIDEO_PATHS):
        print(f"\n{'=' * 80}")
        print(f"PROCESSING VIDEO {video_idx + 1}: {video_path}")
        print("=" * 80)
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            print(f"[ERROR] Could not open video: {video_path}")
            continue
        
        frame_count = 0
        pairs_processed = set()
        
        # MAIN WORKFLOW STEP 3: Frame Processing Loop.
        #   3.1: Reads the video frame by frame, processing one frame every second (approx).
        #   3.2: Calls model() to run YOLO detection on the frame.
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            # Check stop flag
            with stop_processing_lock:
                if stop_processing:
                    print(f"\n[STOP] Stop flag set. Ending video {video_idx + 1} processing.")
                    break
            
            frame_count += 1
            
            # Process every 30th frame to save resources
            if frame_count % 30 != 0:
                continue
            
            print(f"\n[FRAME {frame_count}] Camera: {video_path.split('/')[-1]}")
            print(f"  Processing...")
            
            # Run YOLO detection
            results = model(frame, verbose=False)
            
            persons = []
            cars = []
            
            for result in results:
                boxes = result.boxes
                for box in boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    
                    if conf < 0.5:
                        continue
                    
                    xyxy = box.xyxy[0].cpu().numpy()
                    x1, y1, x2, y2 = xyxy
                    
                    if cls == 0:  # Person
                        persons.append((x1, y1, x2, y2))
                    elif cls == 2:  # Car
                        cars.append((x1, y1, x2, y2))
            
            print(f"  Detected: {len(persons)} persons, {len(cars)} cars")
            
            # MAIN WORKFLOW STEP 4: Proximity Check, Ignore List Check, and Thread Creation.
            #   4.1: Calculates Euclidean distance between person-car pairs.
            #   4.2: For close pairs, calls get_parking_slot_from_car_bbox(), extract_face_embedding(), and compare_embeddings() to check against the temporal ignore list.
            #   4.3: If the event is new, calls threading.Thread() to start complete_analysis_thread for full analysis.
            height, width = frame.shape[:2]
            diagonal = np.sqrt(width**2 + height**2)
            threshold_distance = PROXIMITY_THRESHOLD * diagonal
            
            for person_bbox in persons:
                px = (person_bbox[0] + person_bbox[2]) / 2
                py = (person_bbox[1] + person_bbox[3]) / 2
                
                for car_bbox in cars:
                    cx = (car_bbox[0] + car_bbox[2]) / 2
                    cy = (car_bbox[1] + car_bbox[3]) / 2
                    
                    distance = np.sqrt((px - cx)**2 + (py - cy)**2)
                    
                    if distance <= threshold_distance:
                        pair_id = (round(px), round(py), round(cx), round(cy))
                        
                        if pair_id in pairs_processed:
                            continue
                        
                        # Check ignore list before creating a thread
                        slot_id = get_parking_slot_from_car_bbox(car_bbox, parking_slots, width, height)
                        if slot_id:
                            detected_embedding = extract_face_embedding(frame, person_bbox)
                            if detected_embedding is not None:
                                is_ignored = False
                                with ignored_embeddings_lock:
                                    if slot_id in ignored_embeddings_by_slot:
                                        for ignored_emb in ignored_embeddings_by_slot[slot_id]:
                                            similarity = compare_embeddings(detected_embedding, ignored_emb)
                                            if similarity >= IGNORE_SIMILARITY_THRESHOLD:
                                                print(f"  [SKIP] Person is similar to an ignored one in slot {slot_id} (sim: {similarity:.2f}).")
                                                is_ignored = True
                                                break
                                if is_ignored:
                                    pairs_processed.add(pair_id)
                                    continue
                        
                        pairs_processed.add(pair_id)
                        
                        # Create thread for full analysis
                        with thread_count_lock:
                            thread_count += 1
                            current_thread_id = thread_count
                        
                        frame_timestamp = time.time()
                        
                        thread = threading.Thread(
                            target=complete_analysis_thread,
                            args=(current_thread_id, frame.copy(), person_bbox, car_bbox,
                                  parking_slots, f"video_{video_idx + 1}", frame_count, frame_timestamp)
                        )
                        thread.start()
                        
                        print(f"  [THREAD CREATED] Thread {current_thread_id} started")
        
        cap.release()
        print(f"\n[VIDEO {video_idx + 1}] Completed")
        
        # Check if we should stop processing more videos
        with stop_processing_lock:
            if stop_processing:
                print(f"\n[STOP] Stop flag set. Skipping remaining videos.")
                break
    
    # MAIN WORKFLOW STEP 5: Finalization.
    #   5.1: Waits for all background analysis threads to complete.
    #   5.2: Calls json.dump() to save all collected results to the final JSON output file.
    print("\n[WAIT] Waiting for all threads to complete...")
    while thread_count > 0:
        time.sleep(0.5)
    
    # Save all analysis results to JSON
    print("\n[SAVE] Saving analysis results to JSON...")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    json_path = f"{OUTPUT_DIR}/{ANALYSIS_JSON}"
    
    with open(json_path, 'w') as f:
        json.dump({
            "total_analyses": len(analysis_results),
            "analyses": analysis_results
        }, f, indent=2)
    
    print(f"[SAVE] Results saved to: {json_path}")
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"Total analyses completed: {len(analysis_results)}")
    
    total_ignored = sum(len(v) for v in ignored_embeddings_by_slot.values())
    print(f"Total unique persons added to ignore list: {total_ignored}")
    
    if analysis_results:
        print("\nThreat Summary:")
        threat_counts = {"none": 0, "low": 0, "medium": 0, "high": 0, "unknown": 0}
        for record in analysis_results:
            threat_level = record['behavior_analysis']['threat_level']
            threat_counts[threat_level] = threat_counts.get(threat_level, 0) + 1
        
        for level, count in threat_counts.items():
            if count > 0:
                print(f"  {level.upper()}: {count}")
    
    # Timing Analysis
    if vlm_timing_data:
        print("\n" + "=" * 80)
        print("VLM TIMING ANALYSIS")
        print("=" * 80)
        
        print(f"\nTotal VLM calls: {len(vlm_timing_data)}")
        
        avg_frame_to_vlm = sum(t['frame_to_vlm_start'] for t in vlm_timing_data) / len(vlm_timing_data)
        avg_depth_api = sum(t['depth_api_time'] for t in vlm_timing_data) / len(vlm_timing_data)
        avg_behavior_api = sum(t['behavior_api_time'] for t in vlm_timing_data) / len(vlm_timing_data)
        avg_total_vlm = sum(t['total_vlm_time'] for t in vlm_timing_data) / len(vlm_timing_data)
        
        print(f"\nAverage Timings:")
        print(f"  Frame detection → VLM start: {avg_frame_to_vlm:.2f}s")
        print(f"  Depth API call: {avg_depth_api:.2f}s")
        print(f"  Behavior API call: {avg_behavior_api:.2f}s")
        print(f"  Total VLM processing: {avg_total_vlm:.2f}s")
    
    print("\n✅ All processing completed!")
    print("=" * 80)

if __name__ == "__main__":
    process_videos()
