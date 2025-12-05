"""Deprecated shim: DeepFaceService has been moved into implementation.py.

This file re-exports DeepFaceService for backward compatibility.
"""

from .implementation import DeepFaceService  # noqa: F401

__all__ = ["DeepFaceService"]

