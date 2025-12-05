from __future__ import annotations

import argparse
import asyncio
import os
import sys
import time
from services.entrance_manager.implementation import create_managers_from_config

def _ensure_services_path():
    services_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if services_path not in sys.path:
        sys.path.insert(0, services_path)


async def process_entrance(mgr, entrance_id: str, interval: float):
    """Process a single entrance continuously."""
    print(f"[Runner] Starting continuous processing on entrance '{entrance_id}'")
    while True:
        try:
            result = await mgr.process_next_vehicle()
            if result.get("ok"):
                print(f"[Runner][{entrance_id}] ✓ Processed vehicle successfully:")
                print(f"  - Session ID: {result.get('session_id')}")
                print(f"  - Plate: {result.get('plate')}")
                print(f"  - Slot: {result.get('slot_id')}")
                print(f"  - QR URL: {result.get('qr_url')}")
                print("="*60)
            else:
                msg = result.get("message", "No vehicle detected")
                print(f"[Runner][{entrance_id}] ⏸  {msg} - waiting {interval}s...")
                await asyncio.sleep(interval)
        except Exception as e:
            print(f"[Runner][{entrance_id}] ❌ Error: {e}")
            print(f"[Runner][{entrance_id}] Retrying in {interval}s...")
            await asyncio.sleep(interval)

async def main():
    parser = argparse.ArgumentParser(description="Run continuous entrance processing loop for all entrances")
    parser.add_argument("--config", default=os.path.join(os.path.dirname(__file__), "entrances.json"), help="Path to entrances.json")
    parser.add_argument("--interval", type=float, default=2.0, help="Sleep seconds between loops when idle")
    args = parser.parse_args()

    _ensure_services_path()
    
    print(f"[Runner] Loading config from {args.config}")
    
    try:
        managers = create_managers_from_config(args.config)
    except FileNotFoundError:
        print(f"[Runner] ERROR: Config file not found: {args.config}")
        return
    except Exception as e:
        print(f"[Runner] ERROR: Failed to load config: {e}")
        return
    
    if not managers:
        print("[Runner] ERROR: No entrances configured in config file")
        return
    
    print(f"[Runner] Found {len(managers)} entrances: {list(managers.keys())}")
    print(f"[Runner] Press Ctrl+C to stop")
    print(f"[Runner] Idle interval: {args.interval} seconds")
    print("="*60)

    # Create tasks for all entrances
    tasks = []
    for entrance_id, mgr in managers.items():
        task = asyncio.create_task(process_entrance(mgr, entrance_id, args.interval))
        tasks.append(task)

    try:
        # Wait for all tasks to complete (or until interrupted)
        await asyncio.gather(*tasks)
    except KeyboardInterrupt:
        print("\n[Runner] 🛑 Stopping all entrances by user request")
        # Cancel all running tasks
        for task in tasks:
            task.cancel()
        try:
            # Wait for all tasks to be cancelled
            await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.CancelledError:
            pass
    finally:
        # Cleanup any resources if needed
        for entrance_id, mgr in managers.items():
            try:
                mgr.camera.release()
            except:
                pass


if __name__ == "__main__":
    asyncio.run(main())
