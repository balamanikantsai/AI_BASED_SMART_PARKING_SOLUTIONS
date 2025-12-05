"""
In-Process Message Bus

Async pub/sub message bus for agent communication.
Topics are strings, messages are dictionaries.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, Awaitable, Callable, Dict, List


Handler = Callable[[Dict[str, Any]], Awaitable[None]]


class MessageBus:
    """In-process async pub/sub message bus"""

    def __init__(self) -> None:
        self._subs: Dict[str, List[Handler]] = defaultdict(list)
        self._lock = asyncio.Lock()

    async def subscribe(self, topic: str, handler: Handler) -> None:
        """Subscribe a handler to a topic"""
        async with self._lock:
            self._subs[topic].append(handler)

    async def publish(self, topic: str, message: Dict[str, Any]) -> None:
        """Publish a message to all subscribers of a topic (fire-and-forget)"""
        handlers = list(self._subs.get(topic, ()))
        for h in handlers:
            asyncio.create_task(h(message))
    
    def publish_sync(self, topic: str, message: Dict[str, Any]) -> None:
        """
        Synchronous publish for tool executors (non-async contexts).
        
        This allows tools to publish messages to the bus from
        non-async functions (e.g., AutoGen tool executors).
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # We're in an async context with running loop
                asyncio.run_coroutine_threadsafe(self.publish(topic, message), loop)
            else:
                # Loop exists but not running
                loop.run_until_complete(self.publish(topic, message))
        except RuntimeError:
            # No event loop in current thread
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(self.publish(topic, message))
            loop.close()
