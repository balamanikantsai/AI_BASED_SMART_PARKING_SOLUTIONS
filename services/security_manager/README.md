# Intelligent Parking Intrusion Detection System

**Capstone Project - Final Implementation**

This system detects and analyzes potential security intrusions in a parking lot using a 6-stage hierarchical filtering pipeline that combines YOLOv8 object detection, DeepFace face recognition, and Google Gemini VLM for semantic analysis.

---

## 📋 Prerequisites

- **Python**: 3.10 or higher (tested on 3.12)
- **Operating System**: Windows, Linux, or macOS
- **Hardware**: 
  - Minimum: 8GB RAM, Intel Core i5 or equivalent
  - Recommended: 16GB RAM, Intel Core i7/AMD Ryzen 7, NVIDIA GPU (optional)
- **Internet Connection**: Required for downloading models and VLM API calls

---

## 📦 Required Files

Before running the system, ensure you have the following files in the `capstone` folder:

### ✅ Included Files
- `test_final.py` - Main system script
- `requirements.txt` - Python dependencies
- `.env` - API key configuration (DO NOT SHARE PUBLICLY)
- `README.md` - This file

### 📥 Files You Need to Add

1. **YOLOv8 Model**
   - Create a `models/` folder
   - Download YOLOv8n model: [yolov8n.pt](https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8n.pt)
   - Place it at: `capstone/models/yolov8n.pt`

2. **Database**
   - Copy `parking_system.db` from the main project folder, OR
   - Run database creation scripts (see Database Setup section below)

3. **Test Videos**
   - Add your test videos to the `capstone` folder:
     - `test_video_1_single_intrusion.mp4`
     - `test_2_mixed.mp4`
   - Or update `VIDEO_PATHS` in `test_final.py` to point to your video files

4. **Sample Faces** (for whitelist)
   - Copy the `sample_faces/` folder if you have pre-existing face data
   - Or the database should already contain authorized face embeddings

---

## 🚀 Installation & Setup

### Step 1: Create Python Environment (Recommended)

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux/macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 2: Install Dependencies

```powershell
pip install -r requirements.txt
```

**Note**: The first run of DeepFace will automatically download face recognition models (~200MB). This is normal and only happens once.

### Step 3: Configure API Key

The `.env` file already contains the API key. If you need to use your own key:

1. Get a Google Gemini API key from [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Edit `.env` file:
   ```
   GEMINI_API_KEY=your_api_key_here
   ```

**IMPORTANT**: Do NOT share your API key publicly or commit it to version control!

### Step 4: Database Setup

**Option A: Copy Existing Database**
```powershell
# Copy parking_system.db from the main project folder
Copy-Item ..\intrusion_detection\test_scripts\parking_system.db .
```

**Option B: Create New Database** (if you have the scripts)
```powershell
python create_database.py
python create_sample_data.py
```

### Step 5: Download YOLOv8 Model

Create the models folder and download the model:
```powershell
mkdir models
# Then download yolov8n.pt manually and place it in the models/ folder
```

Or the Ultralytics library will auto-download it on first run.

---

## ▶️ Running the System

### Basic Run
```powershell
python test_final.py
```

### Expected Output

The system will:
1. Pre-load DeepFace models (~5-10 seconds on first run)
2. Load YOLO model
3. Load parking slots from database
4. Process videos frame-by-frame (every 30th frame)
5. Detect persons and cars
6. Perform proximity filtering
7. Check face recognition whitelist
8. Run VLM analysis for unauthorized persons
9. Save results to `vlm_analysis_output/vlm_analysis_results.json`

### Output Files

- **JSON Results**: `vlm_analysis_output/vlm_analysis_results.json`
  - Contains all intrusion analyses with threat levels and VLM explanations
- **Marked Images**: `vlm_analysis_output/marked_thread_XX.jpg`
  - Visual representations of analyzed events (person = green dot, car = blue dot)

---

## 🏗️ System Architecture

### 6-Stage Hierarchical Pipeline

1. **Object Detection** (YOLOv8n)
   - Detects persons and cars in video frames
   - Confidence threshold: 50%

2. **Geometric Proximity Filtering**
   - Calculates 2D distance between person and car centers
   - Threshold: 15% of frame diagonal

3. **Authorization Verification** (Face Recognition)
   - Maps car to parking slot using trapezium coordinates
   - Retrieves authorized face embeddings from database
   - Compares detected face with whitelist using cosine similarity
   - Threshold: 0.60 (60% similarity)

4. **Temporal Consolidation** (Ignore List)
   - Prevents re-analyzing the same person
   - Similarity threshold: 0.80 (80%)

5. **VLM Semantic Analysis** (Google Gemini 2.5 Flash)
   - **Depth Analysis**: Confirms 3D proximity (eliminates perspective errors)
   - **Behavior Analysis**: Classifies threat level (none/low/medium/high)

6. **Result Aggregation**
   - Saves detailed JSON records with timestamps, bboxes, and VLM outputs

---

## 📊 Performance

- **Face Recognition**: ~0.5-1.5s per face (with pre-loaded models)
- **VLM Depth Analysis**: ~2-4s per call
- **VLM Behavior Analysis**: ~2-4s per call
- **Total per intrusion**: ~5-10s (for unauthorized events)
- **Authorized persons**: <2s (fast-path exit)

**VLM Call Limit**: The system stops after 5 VLM calls by default to control costs. Adjust `MAX_VLM_CALLS` in `test_final.py` if needed.

---

## ⚙️ Configuration

Edit `test_final.py` to customize:

```python
# Video inputs
VIDEO_PATHS = ["test_video_1.mp4", "test_video_2.mp4"]

# Thresholds
PROXIMITY_THRESHOLD = 0.15          # 15% of frame diagonal
SIMILARITY_THRESHOLD = 0.6          # Face match threshold (0.6 = 60%)
IGNORE_SIMILARITY_THRESHOLD = 0.80  # Ignore list threshold (0.8 = 80%)

# VLM settings
MAX_VLM_CALLS = 5                   # Stop after N VLM analyses
GEMINI_API_DELAY = 2.0              # Seconds between API calls

# Paths
YOLO_MODEL_PATH = "models/yolov8n.pt"
DATABASE_PATH = "parking_system.db"
OUTPUT_DIR = "vlm_analysis_output"
```

---

## 🐛 Troubleshooting

### Issue: "Could not open video"
- **Solution**: Ensure video files exist in the capstone folder or update `VIDEO_PATHS`

### Issue: "DeepFace models not loading"
- **Solution**: On first run, DeepFace downloads models. Ensure internet connection. If it fails, manually download models from DeepFace GitHub.

### Issue: "VLM analysis failed"
- **Solution**: Check API key in `.env` file. Verify you have an active internet connection and API quota remaining.

### Issue: "Database error"
- **Solution**: Ensure `parking_system.db` exists and contains valid data. Run database creation scripts if needed.

### Issue: "TensorFlow warnings"
- **Solution**: These are suppressed by default. The script disables GPU to avoid memory issues (runs on CPU).

---

## 📈 Understanding Results

### JSON Output Structure
```json
{
  "timestamp": "2025-11-09T10:30:00Z",
  "thread_id": 1,
  "camera_id": "video_1",
  "frame_number": 300,
  "parking_slot_id": "P1",
  "face_matching": {
    "max_similarity": 0.45,
    "match_found": false
  },
  "depth_analysis": {
    "are_close": true,
    "explanation": "Person is standing next to the car door..."
  },
  "behavior_analysis": {
    "behavior": "Person is looking into car windows",
    "threat_level": "medium",
    "threat_description": "Suspicious behavior detected..."
  }
}
```

### Threat Levels
- **none**: Person walking past, no interaction
- **low**: Person near car, possibly the owner
- **medium**: Person touching car, looking inside windows
- **high**: Person attempting break-in, using tools

---

## 🔒 Security Notes

- **Never share your `.env` file** or commit it to public repositories
- The included API key is for demonstration purposes only
- Rotate API keys regularly for production use
- Consider using environment variables instead of `.env` for production

---

## 📞 Support

For issues or questions about this system, refer to:
- `project_explanation.txt` - Detailed project documentation
- Main project folder: `intrusion_detection/` for additional scripts and tests

---

## 🎓 Academic Use

This is a capstone/academic project demonstrating:
- Multi-stage AI pipeline design
- Computer vision and deep learning integration
- VLM semantic reasoning
- Real-time video processing with threading
- Face recognition and authorization systems

**Citation**: If using this code for research, please cite appropriately and ensure compliance with your institution's academic integrity policies.

---

## ✅ Quick Start Checklist

- [ ] Python 3.10+ installed
- [ ] Virtual environment created and activated
- [ ] Dependencies installed (`pip install -r requirements.txt`)
- [ ] `.env` file configured with valid API key
- [ ] `models/yolov8n.pt` downloaded
- [ ] `parking_system.db` present
- [ ] Test videos added or paths updated
- [ ] Run `python test_final.py`

**Good luck with your project! 🚀**
