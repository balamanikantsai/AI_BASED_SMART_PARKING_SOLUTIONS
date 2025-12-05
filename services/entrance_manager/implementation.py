"""Factory utilities for multi-entrance manager.

This module contains a factory to create multiple single-entrance managers (one per
camera/video) based on the entrances.json configuration.

All demo/test implementations have been removed from this package.
"""

from typing import Dict

# For multi-entrance factory
import json
from .interfaces import EntranceConfig
from .managers import CameraManager, VideoCameraManager, DisplayManager, BoomGateManager, QRGenerator
from .manager_impl import EntranceManager as SingleEntranceManager


# ========= Multi-Entrance Factory =========

def load_entrances_config(path: str) -> Dict[str, EntranceConfig]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    entrances: Dict[str, EntranceConfig] = {}
    for e in data.get("entrances", []):
        cfg = EntranceConfig(
            id=e["id"],
            camera_url=e.get("camera_url", ""),
            video_path=e.get("video_path"),
            display_port=e.get("display_port"),
            boom_gate_id=e.get("boom_gate_id"),
        )
        entrances[cfg.id] = cfg
    return entrances


def create_managers_from_config(path: str) -> Dict[str, SingleEntranceManager]:
    """Create one EntranceManager per entrance based on config (camera or video)."""
    configs = load_entrances_config(path)
    managers: Dict[str, SingleEntranceManager] = {}
    for entrance_id, cfg in configs.items():
        # choose camera type
        camera = VideoCameraManager(cfg.video_path) if cfg.video_path else CameraManager(cfg.camera_url)
        display = DisplayManager()
        gate = BoomGateManager()
        qr = QRGenerator()
        mgr = SingleEntranceManager(camera=camera, display=display, gate=gate, qr=qr)
        managers[entrance_id] = mgr
    return managers