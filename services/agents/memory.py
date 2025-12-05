"""
MongoDB-backed Memory Store for per-user conversation history.

Stores conversation history for each user identified by user_id.
Used by agents to maintain context across interactions.
"""
from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class MemoryStore:
    """MongoDB-backed memory store for per-user conversations"""

    def __init__(self, uri: Optional[str] = None, db_name: str = "agent_memory") -> None:
        """
        Initialize memory store.
        
        Args:
            uri: MongoDB connection URI (defaults to MONGODB_URI env var or localhost)
            db_name: Database name (default: agent_memory)
        """
        uri = uri or os.getenv("MONGODB_URI", "mongodb://localhost:27017")
        self.uri = uri
        self.db_name = db_name
        
        try:
            from pymongo import MongoClient
            
            self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
            # Test connection
            self.client.admin.command('ping')
            
            self.db = self.client[db_name]
            self.col = self.db["conversations"]
            
            # Create index on user_id for fast lookups
            self.col.create_index("user_id")
            
            logger.info(f"Memory store connected to MongoDB at {uri}")
            
        except ImportError:
            logger.error("pymongo not installed. Install with: pip install pymongo")
            raise RuntimeError("pymongo is required for memory store")
        except Exception as e:
            logger.warning(f"MongoDB connection failed: {e}. Memory will not be persisted.")
            self.client = None
            self.db = None
            self.col = None

    def get_history(self, user_id: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Get conversation history for a user.
        
        Args:
            user_id: User identifier
            limit: Optional limit on number of messages to return (most recent)
        
        Returns:
            List of conversation messages with {ts, role, content}
        """
        if not self.col:
            return []
        
        try:
            doc = self.col.find_one({"user_id": user_id})
            if not doc:
                return []
            
            history = doc.get("history", [])
            
            if limit:
                # Return most recent N messages
                return history[-limit:]
            
            return history
            
        except Exception as e:
            logger.error(f"Error retrieving history for {user_id}: {e}")
            return []

    def append(self, user_id: str, role: str, content: Dict[str, Any]) -> None:
        """
        Append a message to user's conversation history.
        
        Args:
            user_id: User identifier
            role: Message role (user, assistant, system)
            content: Message content (dictionary)
        """
        if not self.col:
            logger.warning("MongoDB not connected, message not persisted")
            return
        
        try:
            now = datetime.now(timezone.utc).isoformat()
            
            self.col.update_one(
                {"user_id": user_id},
                {
                    "$push": {
                        "history": {
                            "ts": now,
                            "role": role,
                            "content": content
                        }
                    }
                },
                upsert=True
            )
            
            logger.debug(f"Appended message to history for {user_id}")
            
        except Exception as e:
            logger.error(f"Error appending to history for {user_id}: {e}")

    def clear_history(self, user_id: str) -> None:
        """
        Clear conversation history for a user.
        
        Args:
            user_id: User identifier
        """
        if not self.col:
            return
        
        try:
            self.col.delete_one({"user_id": user_id})
            logger.info(f"Cleared history for {user_id}")
        except Exception as e:
            logger.error(f"Error clearing history for {user_id}: {e}")

    def get_all_users(self) -> List[str]:
        """
        Get list of all user IDs with conversation history.
        
        Returns:
            List of user IDs
        """
        if not self.col:
            return []
        
        try:
            return [doc["user_id"] for doc in self.col.find({}, {"user_id": 1})]
        except Exception as e:
            logger.error(f"Error getting user list: {e}")
            return []
