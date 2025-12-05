from __future__ import annotations

import os
import time
import psycopg2
from datetime import datetime
from typing import Any, Dict, Optional
import cv2  # type: ignore
import numpy as np
try:
    import torch
except Exception:
    torch = None

from .interfaces import ICameraManager, IDisplayManager, IBoomGateManager, IQRGenerator
from services.cv_services.anpr.interfaces import IANPRService
from services.cv_services.anpr.implementation import FastALPRANPR
from services.allocation_service.interfaces import IAllocationService
from services.allocation_service.implementation import PostgresAllocationService
from .config import get_config


class EntranceManager:
    """Single-entrance manager that orchestrates one camera/display/gate set."""

    def __init__(self,
                 camera: ICameraManager,
                 display: IDisplayManager,
                 gate: IBoomGateManager,
                 qr: IQRGenerator,
                 *,
                 stop_timeout_sec: int = 30,
                 clear_timeout_sec: int = 20,
                 clear_required_frames: int = 10,
                 qr_display_duration_sec: int = 10):
        self.camera = camera
        self.display = display
        self.gate = gate
        self.qr = qr
        self.stop_timeout_sec = stop_timeout_sec
        self.clear_timeout_sec = clear_timeout_sec
        self.clear_required_frames = clear_required_frames
        self.qr_display_duration_sec = qr_display_duration_sec
        
        # Initialize services
        config = get_config()
        self.db_config = config.database
        self.anpr_service = FastALPRANPR()
        self.allocation_service = PostgresAllocationService()
        
        # Ensure camera is connected
        self.camera.connect()
        # Try to load detector once and reuse
        try:
            print("[EntranceManager] Loading YOLOv5 detector...")
            self.detector = torch.hub.load('ultralytics/yolov5', 'yolov5m', pretrained=True)
            self.detector.conf = 0.25
            self.detector.classes = [2, 3, 5, 7]
            print("[EntranceManager] ✅ YOLOv5 detector loaded successfully")
        except Exception as e:
            print(f"[EntranceManager] ⚠️ Failed to load YOLOv5: {e}")
            self.detector = None

    def _wait_for_vehicle_stop(self, cam: ICameraManager, timeout_sec: int | None = None) -> bool:
        """Detect vehicle using YOLO detector and decide it has stopped.

        This method waits indefinitely (or until timeout if specified) for a vehicle to arrive and stop.
        - Run object detection on sampled frames (4 samples / second).
        - Look for the largest 'car' bounding box in the ROI.
        - Condition A: bbox_area >= 10% of frame area.
        - Condition B: centroid movement below a small threshold for N consecutive samples.
        Return True when both conditions are met.
        """
        # If timeout_sec is provided, use it; otherwise wait indefinitely
        use_timeout = timeout_sec is not None
        if use_timeout:
            deadline = time.monotonic() + timeout_sec
        else:
            deadline = None

        # Sampling parameters
        samples_per_second = 4
        sample_interval = 1.0 / samples_per_second
        required_consecutive_stationary = 4  # number of sampled frames that must be stationary

        # Movement threshold (pixels) relative to frame size
        movement_fraction = 0.01

        # Use detector loaded at init (may be None if loading failed)
        model = getattr(self, 'detector', None)

        consecutive_stationary = 0
        prev_centroid: Optional[tuple] = None

        while True:
            # Check timeout if specified
            if deadline is not None and time.monotonic() >= deadline:
                return False
            start = time.monotonic()
            frame = cam.get_current_frame()
            if frame is None:
                # no frame; sleep a bit to avoid busy loop
                time.sleep(sample_interval)
                continue

            h, w = frame.shape[:2]
            frame_area = h * w

            # Use full frame or lower ROI depending on camera setup (keep full frame for detector)
            img = frame

            # Find largest car-like bbox either via detector or fallback background-subtractor
            best_bbox = None
            best_area = 0

            if model is None:
                print("[DEBUG] YOLO detector not available, using background subtraction fallback")
                # Fallback: use simple background subtraction on a lower ROI
                try:
                    roi_y = int(h * 0.4)
                    roi = cv2.cvtColor(frame[roi_y:, :], cv2.COLOR_BGR2GRAY)
                except Exception:
                    roi_y = int(h * 0.4)
                    roi = frame[roi_y:, :]

                back_sub = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=True)
                fg = back_sub.apply(roi)
                kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
                fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel, iterations=1)
                fg = cv2.dilate(fg, kernel, iterations=2)
                _, binmask = cv2.threshold(fg, 200, 255, cv2.THRESH_BINARY)
                contours, _ = cv2.findContours(binmask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                for cnt in contours:
                    x, y, bw, bh = cv2.boundingRect(cnt)
                    area = bw * bh
                    if area > best_area:
                        best_area = area
                        # convert back to frame coordinates
                        best_bbox = (x, y + roi_y, x + bw, y + bh + roi_y)
            else:
                try:
                    # model expects RGB
                    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                    results = model(img_rgb, size=640)
                    detections = results.xyxy[0].cpu().numpy()  # [x1,y1,x2,y2,conf,class]
                    print(f"[DEBUG] YOLO detected {len(detections)} objects")
                except Exception as e:
                    print(f"[DEBUG] YOLO detection failed: {e}")
                    detections = None

                if detections is not None and detections.size > 0:
                    for det in detections:
                        x1, y1, x2, y2, conf, cls = det
                        # COCO class 2 is car; sometimes trucks/buses may be detected - treat them as vehicles
                        if int(cls) not in (2, 3, 5, 7):
                            continue
                        bw = max(0, x2 - x1)
                        bh = max(0, y2 - y1)
                        area = bw * bh
                        print(f"[DEBUG] Vehicle detected: class={int(cls)}, confidence={conf:.2f}, area={area:.0f} ({area/frame_area*100:.1f}% of frame)")
                        if area > best_area:
                            best_area = area
                            best_bbox = (int(x1), int(y1), int(x2), int(y2))

            # If no detection, reset stationarity and continue looping
            if best_bbox is None:
                consecutive_stationary = 0
                prev_centroid = None
                print("[DEBUG] No vehicle detected in this frame")
                # sleep until next sample
                elapsed = time.monotonic() - start
                to_sleep = max(0.0, sample_interval - elapsed)
                time.sleep(to_sleep)
                continue

            # Evaluate bbox size condition (>=10% of frame area - lowered from 30%)
            bbox_area = best_area
            area_percentage = bbox_area / frame_area * 100
            if bbox_area < 0.10 * frame_area:
                print(f"[DEBUG] Vehicle too small: {area_percentage:.1f}% of frame (need >= 10%)")
                consecutive_stationary = 0
                prev_centroid = None
                elapsed = time.monotonic() - start
                to_sleep = max(0.0, sample_interval - elapsed)
                time.sleep(to_sleep)
                continue

            # Compute centroid of bbox
            x1, y1, x2, y2 = best_bbox
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)

            # Movement threshold in pixels
            move_thresh = max(4, int(movement_fraction * min(w, h)))

            if prev_centroid is not None:
                dx = abs(cx - prev_centroid[0])
                dy = abs(cy - prev_centroid[1])
                if dx <= move_thresh and dy <= move_thresh:
                    consecutive_stationary += 1
                    print(f"[DEBUG] Vehicle stationary: {consecutive_stationary}/{required_consecutive_stationary} frames")
                else:
                    print(f"[DEBUG] Vehicle moving: dx={dx}, dy={dy} (threshold={move_thresh})")
                    consecutive_stationary = 0
            else:
                consecutive_stationary = 1
                print(f"[DEBUG] First detection of vehicle at position ({cx}, {cy})")

            prev_centroid = (cx, cy)

            # Check both conditions: large bbox + consecutive stationary samples
            if consecutive_stationary >= required_consecutive_stationary:
                print(f"[DEBUG] ✅ Vehicle detected and stopped!")
                return True

            # Sleep to enforce sampling rate
            elapsed = time.monotonic() - start
            to_sleep = max(0.0, sample_interval - elapsed)
            time.sleep(to_sleep)

        return False

    # _wait_for_vehicle_clear removed: gate opening/closing is now handled by BoomGateManager.open_and_close_after_delay

    async def process_next_vehicle(self) -> Dict[str, Any]:
        cam = self.camera
        display = self.display
        gate = self.gate

        # Ensure barrier is down before processing the next vehicle
        try:
            gate.lower_barrier()
        except Exception:
            pass

        # 1) Wait for vehicle arrival and stop
        stopped = self._wait_for_vehicle_stop(cam)
        if not stopped:
            return {"ok": False, "message": "No vehicle detected"}

        # 2) Grab current frame and run ANPR
        frame = cam.get_current_frame()
        # encode to JPEG bytes for the ANPR service
        ok, buf = cv2.imencode('.jpg', frame)
        if not ok:
            return {"ok": False, "message": "Failed to encode frame"}
        img_bytes = buf.tobytes()

        # Use instance ANPR service
        try:
            plate_result = self.anpr_service.recognize_plate(img_bytes)
            plate = plate_result.plate_text
        except Exception as e:
            # Raise a clear, specific error when ANPR fails instead of silent fallback
            raise RuntimeError("No plate recognized in CCTV") from e

        # 3) Create new session in database
        try:
            with psycopg2.connect(self.db_config.connection_string) as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        INSERT INTO sessions 
                        (start_timestamp, vehicle_plate_number, status) 
                        VALUES (CURRENT_TIMESTAMP, %s, 'created')
                        RETURNING session_id
                    """, (plate,))
                    session_id = cur.fetchone()[0]
                    conn.commit()
        except Exception as e:
            raise RuntimeError("Failed to create session in database") from e

        # 4) Allocate parking slot
        slot_id = self.allocation_service.allocate_lot(str(session_id))
        if slot_id:
            # Update session with allocated slot
            try:
                with psycopg2.connect(self.db_config.connection_string) as conn:
                    with conn.cursor() as cur:
                        cur.execute("""
                            UPDATE sessions 
                            SET slot_id = %s 
                            WHERE session_id = %s
                        """, (slot_id, session_id))
                        conn.commit()
            except Exception as e:
                raise RuntimeError("Failed to update session with slot_id") from e

        # 5) Generate QR URL and display it
        qr_url = self.qr.generate(session_id, plate)
        display.show_qr(qr_url, session_id, slot_id)

        # Wait for configured duration for user to scan QR code
        print(f"[EntranceManager] Displaying QR for {self.qr_display_duration_sec} seconds... (Session: {session_id})")
        time.sleep(self.qr_display_duration_sec)
        
        # Close QR display window
        try:
            cv2.destroyWindow("Scan QR Code to Link Telegram")
            cv2.waitKey(1)  # Process window close event
        except Exception:
            pass
        
        print("[EntranceManager] QR display time completed. Opening barrier...")

        # 6) Open boom gate, wait for vehicle to pass, then lower the barrier
        gate.open_and_close_after_delay(delay_sec=6)

        return {
            "ok": True,
            "session_id": session_id,
            "plate": plate,
            "slot_id": slot_id,
            "qr_url": qr_url,
        }