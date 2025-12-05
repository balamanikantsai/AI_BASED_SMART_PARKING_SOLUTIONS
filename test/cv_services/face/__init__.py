"""
Face Recognition Service Test Suite

This package contains comprehensive tests for the DeepFaceService implementation.

Test Coverage:
- _bbox_intersects: Bounding box intersection logic
- _get_next_face_number: Sequential face numbering system
- extract_all_faces: Face detection and extraction
- store_faces_in_region: Face storage to filesystem and database
- _store_face_in_db: Database integration

Usage:
    python test/cv_services/face/test_face_implementation.py

Requirements:
    - Test image 'image.png' with exactly 3 faces
    - DeepFace, RetinaFace, OpenCV, Pillow installed
"""

__version__ = "1.0.0"
__author__ = "Capstone Project Team"
