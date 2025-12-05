from __future__ import annotations

import os
import time
import tempfile
from pathlib import Path
from typing import Optional

import cv2  # type: ignore
import numpy as np  # type: ignore
import qrcode  # QR code generation
from PIL import Image  # For QR code image handling
from .interfaces import ICameraManager, IDisplayManager, IBoomGateManager, IQRGenerator


class CameraManager(ICameraManager):
    def __init__(self, url: str):
        self.url = url
        self.cap: Optional[cv2.VideoCapture] = None

    def connect(self) -> None:
        self.cap = cv2.VideoCapture(self.url)
        if not self.cap or not self.cap.isOpened():
            raise RuntimeError(f"Failed to open camera: {self.url}")

    def get_current_frame(self):
        if not self.cap:
            raise RuntimeError("Camera is not connected")
        ok, frame = self.cap.read()
        if not ok:
            raise RuntimeError("Failed to read frame")
        return frame

    def record_clip(self, duration_sec: int, output_path: Optional[str] = None) -> str:
        """Record a short clip using pure OpenCV VideoWriter (no ffmpeg dependency).

        Attempts MP4 with 'mp4v' codec; if that fails, falls back to AVI with 'MJPG'.
        """
        if not self.cap or not self.cap.isOpened():
            # Try to (re)connect if not connected
            self.connect()

        # Read a first frame to determine size
        ok, frame = self.cap.read()
        if not ok or frame is None:
            raise RuntimeError("Failed to read initial frame for recording")

        height, width = frame.shape[:2]
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        if not fps or fps <= 0:
            fps = 20.0  # reasonable default for streams

        # Decide output path and codec
        chosen_ext = ".mp4"
        if output_path is None:
            tmp = tempfile.NamedTemporaryFile(suffix=chosen_ext, delete=False)
            output_path = tmp.name
            tmp.close()

        # Try MP4 with 'mp4v'
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
        if not writer.isOpened():
            # Fallback to AVI MJPG
            if output_path.endswith(".mp4"):
                output_path = output_path[:-4] + ".avi"
            fourcc = cv2.VideoWriter_fourcc(*"MJPG")
            writer = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
            if not writer.isOpened():
                raise RuntimeError("Failed to open VideoWriter for recording")

        # Write the first frame we already captured
        writer.write(frame)

        # Record until duration elapsed
        end_time = time.time() + max(0, duration_sec)
        while time.time() < end_time:
            ok, frame = self.cap.read()
            if not ok or frame is None:
                break
            writer.write(frame)

        writer.release()
        return output_path

    def release(self) -> None:
        try:
            if self.cap:
                self.cap.release()
        finally:
            self.cap = None

class VideoCameraManager(ICameraManager):
    """Camera manager that reads frames from a local video file for testing.

    It loops back to the beginning when the video ends, simulating a continuous stream.
    """
    def __init__(self, video_path: str):
        self.video_path = video_path
        self.cap: Optional[cv2.VideoCapture] = None

    def connect(self) -> None:
        if not os.path.isfile(self.video_path):
            raise RuntimeError(f"Video not found: {self.video_path}")
        self.cap = cv2.VideoCapture(self.video_path)
        if not self.cap or not self.cap.isOpened():
            raise RuntimeError(f"Failed to open video: {self.video_path}")

    def _ensure_open(self) -> None:
        if not self.cap or not self.cap.isOpened():
            self.connect()

    def get_current_frame(self):
        self._ensure_open()
        ok, frame = self.cap.read()
        if not ok or frame is None:
            # loop to start
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.cap.read()
            if not ok or frame is None:
                raise RuntimeError("Failed to read frame from video")
        return frame

    def record_clip(self, duration_sec: int, output_path: Optional[str] = None) -> str:
        # For testing, record from the video source to a new file using OpenCV
        self._ensure_open()
        fps = self.cap.get(cv2.CAP_PROP_FPS) or 20.0
        ok, frame = self.cap.read()
        if not ok or frame is None:
            raise RuntimeError("Failed to read initial frame for recording from video")
        h, w = frame.shape[:2]
        if output_path is None:
            tmp = tempfile.NamedTemporaryFile(suffix=".avi", delete=False)
            output_path = tmp.name
            tmp.close()
        fourcc = cv2.VideoWriter_fourcc(*"MJPG")
        writer = cv2.VideoWriter(output_path, fourcc, fps, (w, h))
        writer.write(frame)
        end_time = time.time() + max(0, duration_sec)
        while time.time() < end_time:
            ok, frame = self.cap.read()
            if not ok or frame is None:
                # loop back and continue
                self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    break
            writer.write(frame)
        writer.release()
        return output_path

    def release(self) -> None:
        try:
            if self.cap:
                self.cap.release()
        finally:
            self.cap = None


class DisplayManager(IDisplayManager):
    def show_qr(self, url: str, session_id: int, slot_id: Optional[str]) -> None:
        """Display QR code information and show the QR code as ASCII art.
        
        Args:
            url: The URL encoded in the QR code
            session_id: The session ID
            slot_id: The allocated parking slot ID
        """
        print("\n" + "="*60)
        print("           PARKING ENTRY - SCAN QR CODE")
        print("="*60)
        print(f"  Session ID    : {session_id}")
        if slot_id:
            print(f"  Allocated Slot: {slot_id}")
        else:
            print(f"  Allocated Slot: NOT AVAILABLE")
        print(f"  QR URL        : {url}")
        print("="*60)
        
        # Try to find and display the QR code image
        qr_dir = tempfile.gettempdir()
        # Look for the QR code file
        qr_files = list(Path(qr_dir).glob(f"qr_session_{session_id}_*.png"))
        
        if qr_files:
            qr_path = str(qr_files[0])
            print(f"  📱 QR Code saved to: {qr_path}")
            
            # Display QR code as ASCII art in terminal
            try:
                
                qr = qrcode.QRCode()
                qr.add_data(url)
                qr.make()
                
                print("\n  Scan this QR code:")
                print("  " + "-"*56)
                qr.print_ascii(invert=True)
                print("  " + "-"*56)
            except Exception as e:
                print(f"  ⚠️  Could not display QR code as ASCII: {e}")
        else:
            print("  ⚠️  QR code image not found")
        
        print("="*60 + "\n")


class BoomGateManager(IBoomGateManager):
    def raise_barrier(self) -> None:
        print("[BoomGate] Barrier UP")

    def lower_barrier(self) -> None:
        print("[BoomGate] Barrier DOWN")

    def open_and_close_after_delay(self, delay_sec: int) -> None:
        print(f"[BoomGate] Opening for {delay_sec} seconds...")
        self.raise_barrier()
        time.sleep(delay_sec)
        self.lower_barrier()
        print("[BoomGate] Cycle complete.")


class QRGenerator(IQRGenerator):
    def __init__(self, bot_username: Optional[str] = None, qr_output_dir: Optional[str] = None):
        """Initialize QR code generator.
        
        Args:
            bot_username: Telegram bot username
            qr_output_dir: Directory to save QR code images. If None, uses temp directory.
        """
        self.bot_username = bot_username or os.getenv("TELEGRAM_BOT_USERNAME", "your_bot")
        self.qr_output_dir = qr_output_dir or tempfile.gettempdir()
        
        # Create output directory if it doesn't exist
        Path(self.qr_output_dir).mkdir(parents=True, exist_ok=True)

    def generate(self, session_id: int, plate_text: str) -> str:
        """Generate a QR code image for the given session and return the URL.
        
        Args:
            session_id: The session ID
            plate_text: The vehicle plate number
            
        Returns:
            The Telegram bot deep link URL
        """
        # Generate Telegram bot deep link URL
        url = f"https://t.me/{self.bot_username}?start={session_id}"
        
        # Create QR code
        qr = qrcode.QRCode(
            version=1,  # Controls the size of the QR code
            error_correction=qrcode.constants.ERROR_CORRECT_H,  # High error correction
            box_size=10,  # Size of each box in pixels
            border=4,  # Border size in boxes
        )
        qr.add_data(url)
        qr.make(fit=True)
        
        # Create QR code image
        qr_img = qr.make_image(fill_color="black", back_color="white")
        
        # Save QR code image
        qr_filename = f"qr_session_{session_id}_{plate_text}.png"
        qr_path = os.path.join(self.qr_output_dir, qr_filename)
        qr_img.save(qr_path)
        
        print(f"[QRGenerator] ✅ QR code saved to: {qr_path}")
        
        return url
    
