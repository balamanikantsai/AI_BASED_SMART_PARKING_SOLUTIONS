# System Architecture: A Hierarchical Filtering Pipeline

The Intelligent Parking Intrusion Detection System is designed around a **6-stage hierarchical filtering pipeline**. The core principle is to use progressively more computationally expensive and "intelligent" checks at each stage. This ensures that the system can process video streams efficiently, discarding non-threatening events quickly and dedicating powerful AI analysis only to the most suspicious situations.

This layered approach is critical for building a scalable and real-time system, as it prevents the most resource-intensive components (like the VLM) from being overwhelmed with irrelevant data.

---

### Phase 1: Broad Object Detection (YOLOv8)

*   **Purpose:** To perform a fast, initial scan of the video frame to identify all relevant objects. This is the top of the funnel.
*   **Technology:** `YOLOv8n`, a lightweight and fast object detection model.
*   **Process:**
    1.  The video frame is fed into the YOLO model.
    2.  The model returns bounding boxes for all detected `persons` and `cars`.
*   **Outcome:** A list of all potential actors (persons) and targets (cars) in the scene. This is a low-cost, high-recall step designed to miss nothing important.

---

### Phase 2: Geometric Proximity Filtering

*   **Purpose:** To filter out the vast majority of non-events by checking which persons are physically close to which cars *in the 2D image*.
*   **Technology:** Simple Euclidean distance calculation using NumPy.
*   **Process:**
    1.  Calculate the center point of each person's and each car's bounding box.
    2.  Measure the pixel distance between every person-car pair.
    3.  If the distance is less than a predefined `PROXIMITY_THRESHOLD` (a percentage of the frame's diagonal), the pair is considered a potential interaction and passed to the next phase.
*   **Outcome:** Only person-car pairs that are close enough to be a potential concern are kept. This dramatically reduces the number of events that need further analysis.

---

### Phase 3: Authorization & Whitelist Verification

*   **Purpose:** To determine if the person near the car is the authorized owner or a registered user. This is the first truly "intelligent" check.
*   **Technology:** `DeepFace` (using the Facenet model) for face recognition and a `SQLite` database for storing authorized user data.
*   **Process:**
    1.  Identify the parking slot occupied by the car using its bounding box.
    2.  Query the database to retrieve the pre-registered face embeddings of the authorized user(s) for that slot.
    3.  Crop the person's face from the video frame.
    4.  Use `DeepFace` to generate a face embedding (a 128-dimensional vector) for the detected person.
    5.  Compare the detected person's embedding with the authorized embeddings using **cosine similarity**.
    6.  If the similarity score is above the `SIMILARITY_THRESHOLD`, the person is **AUTHORIZED**, and the analysis for this event stops.
*   **Outcome:** If the person is not on the whitelist, they are flagged as **UNAUTHORIZED**, and the event is escalated to the next, more advanced, analysis phase.

---

### Phase 4: Temporal Ignore List

*   **Purpose:** To prevent the system from repeatedly analyzing the same unauthorized person frame after frame, which would waste resources and trigger multiple identical alerts.
*   **Technology:** An in-memory Python dictionary (`ignored_embeddings_by_slot`) and cosine similarity.
*   **Process:**
    1.  Before starting a full analysis, the system checks if the detected person's face embedding is highly similar to any embedding already in the ignore list for that specific parking slot.
    2.  If a high similarity is found (above `IGNORE_SIMILARITY_THRESHOLD`), the event is skipped.
    3.  If the person is new, and after a full analysis is completed (in Phase 5), their embedding is added to the ignore list for that slot.
*   **Outcome:** Each unique individual is fully analyzed only once per parking slot, making the system highly efficient over time.

---

### Phase 5: VLM Depth & Behavior Analysis

*   **Purpose:** To apply deep, contextual understanding to an event that has been confirmed to involve an unauthorized individual. This is the most powerful and resource-intensive stage.
*   **Technology:** Google's `Gemini 2.5 Flash` Visual Language Model (VLM).
*   **Process:**
    1.  **Marked Image Creation:** An image is generated with colored dots and labels marking the person and the car to provide clear context for the VLM.
    2.  **Depth Analysis:** The first VLM call asks the model to determine if the person and car are truly close in 3D space, filtering out cases where perspective might be misleading (e.g., a person walking in the foreground far from a car in the background). If they are not close, the analysis stops.
    3.  **Behavior Analysis:** If 3D proximity is confirmed, a second VLM call asks the model to act as a security expert. It analyzes the person's actions, posture, and interaction with the car to determine a `threat_level` (none, low, medium, or high) and provide a textual description.
*   **Outcome:** A detailed, AI-generated report on the nature of the intrusion, including a quantifiable threat level.

---

### Phase 6: Logging and Reporting

*   **Purpose:** To create a permanent, structured record of every fully analyzed intrusion event for review, auditing, or further action.
*   **Technology:** Python's `json` library.
*   **Process:**
    1.  All data from the analysis thread (timestamps, bounding boxes, similarity scores, VLM results, etc.) is compiled into a single dictionary.
    2.  This dictionary is appended to a global list.
    3.  At the end of the program, the entire list of analysis records is written to a single, well-formatted JSON file (`vlm_analysis_results.json`).
*   **Outcome:** A comprehensive JSON log file that serves as the final output of the system, detailing every detected and verified security event.
