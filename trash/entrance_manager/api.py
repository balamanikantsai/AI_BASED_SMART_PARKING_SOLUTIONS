"""FastAPI endpoints for multi-entrance manager.

This module exposes endpoints to interact with the orchestrated entrance flow implemented
in `manager_impl.EntranceManager`. All demo endpoints have been removed.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict
import os
import sys

# Ensure services path for manager_impl imports
SERVICES_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVICES_PATH not in sys.path:
    sys.path.insert(0, SERVICES_PATH)
# Do not import EntranceManager at module import time to avoid heavy deps
from typing import Any
from entrance_manager.implementations import create_managers_from_config  # type: ignore


# Create router for entrance manager
entrance_router = APIRouter(prefix="/api/v1/entrance", tags=["entrance"])

class EntranceInfo(BaseModel):
    id: str
    camera_url: str
    display_port: Optional[int] = None
    boom_gate_id: Optional[str] = None


class ProcessNextResponse(BaseModel):
    ok: bool
    message: Optional[str] = None
    session_id: Optional[str] = None
    plate: Optional[str] = None
    slot_id: Optional[str] = None
    qr_url: Optional[str] = None


from entrance_manager.implementations import create_managers_from_config  # type: ignore

# Singleton map: entrance_id -> single-entrance manager
_managers: Dict[str, Any] = {}


def get_multi_manager_map() -> Dict[str, Any]:
    global _managers
    if not _managers:
        cfg_path = os.path.join(os.path.dirname(__file__), "entrances.json")
        _managers = create_managers_from_config(cfg_path)
    return _managers




@entrance_router.get("/health")
async def entrance_health():
    """Health check for entrance manager"""
    return {"service": "entrance_manager", "status": "healthy"}


# New multi-entrance endpoints powered by manager_impl.EntranceManager

@entrance_router.get("/entrances", response_model=List[EntranceInfo])
async def list_entrances(managers = Depends(get_multi_manager_map)):
    infos = []
    # Build response from config-derived managers
    for k, _mgr in managers.items():
        # We don't store the full config on the manager; re-read config here
        # for lightweight info (id, camera_url). Alternatively, we could augment manager.
        # To keep things simple, just return the id and empty fields we know.
        infos.append(EntranceInfo(
            id=k, camera_url="", display_port=None, boom_gate_id=None
        ))
    return infos


@entrance_router.post("/entrances/{entrance_id}/process-next", response_model=ProcessNextResponse)
async def process_next(entrance_id: str, managers = Depends(get_multi_manager_map)):
    try:
        mgr = managers.get(entrance_id)
        if not mgr:
            raise ValueError(f"Entrance {entrance_id} not found")
        result = await mgr.process_next_vehicle()
        if not result.get("ok"):
            return ProcessNextResponse(ok=False, message=result.get("message"))
        return ProcessNextResponse(
            ok=True,
            session_id=result.get("session_id"),
            plate=result.get("plate"),
            slot_id=result.get("slot_id"),
            qr_url=result.get("qr_url"),
        )
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing entrance {entrance_id}: {e}")


# Optional: endpoints to reload config or start/stop continuous loops could be added later