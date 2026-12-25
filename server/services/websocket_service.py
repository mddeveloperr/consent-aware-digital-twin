"""
WebSocket Service for Real-time Digital Twin Updates
Provides real-time communication for emotion detection, consent management, and twin state changes
"""

import asyncio
import json
import logging
from typing import Dict, Set, Any, Optional
from datetime import datetime, timezone
import uuid

logger = logging.getLogger(__name__)

class WebSocketService:
    """
    Manages WebSocket connections for real-time digital twin updates
    """
    
    def __init__(self):
        """Initialize WebSocket service"""
        # Store active connections by user_id
        self.user_connections: Dict[str, Set[Any]] = {}
        # Store connection metadata
        self.connection_metadata: Dict[str, Dict[str, Any]] = {}
        logger.info("WebSocket service initialized")
    
    async def connect_user(self, websocket, user_id: str) -> str:
        """
        Connect a user to WebSocket service
        Returns connection_id for tracking
        """
        try:
            connection_id = str(uuid.uuid4())
            
            # Initialize user connections if not exists
            if user_id not in self.user_connections:
                self.user_connections[user_id] = set()
            
            # Add connection
            self.user_connections[user_id].add(websocket)
            
            # Store metadata
            self.connection_metadata[connection_id] = {
                "user_id": user_id,
                "websocket": websocket,
                "connected_at": datetime.now(timezone.utc).isoformat(),
                "last_ping": datetime.now(timezone.utc).isoformat()
            }
            
            logger.info(f"User {user_id} connected via WebSocket (connection: {connection_id})")
            
            # Send welcome message
            await self.send_to_user(user_id, {
                "type": "connection_established",
                "data": {
                    "connection_id": connection_id,
                    "user_id": user_id,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "message": "Real-time digital twin connection established"
                }
            })
            
            return connection_id
            
        except Exception as e:
            logger.error(f"Failed to connect user {user_id}: {e}")
            raise
    
    async def disconnect_user(self, websocket, user_id: str, connection_id: str = None):
        """Disconnect a user from WebSocket service"""
        try:
            # Remove from user connections
            if user_id in self.user_connections:
                self.user_connections[user_id].discard(websocket)
                
                # Clean up empty user connection sets
                if not self.user_connections[user_id]:
                    del self.user_connections[user_id]
            
            # Remove metadata
            if connection_id and connection_id in self.connection_metadata:
                del self.connection_metadata[connection_id]
            
            logger.info(f"User {user_id} disconnected from WebSocket")
            
        except Exception as e:
            logger.error(f"Failed to disconnect user {user_id}: {e}")
    
    async def send_to_user(self, user_id: str, message: Dict[str, Any]):
        """Send message to all connections for a specific user"""
        if user_id not in self.user_connections:
            logger.debug(f"No active connections for user {user_id}")
            return
        
        # Add timestamp to message
        message["timestamp"] = datetime.now(timezone.utc).isoformat()
        message_json = json.dumps(message)
        
        # Send to all user connections
        disconnected_websockets = []
        for websocket in self.user_connections[user_id].copy():
            try:
                await websocket.send(message_json)
                logger.debug(f"Sent message to user {user_id}: {message['type']}")
            except Exception as e:
                logger.warning(f"Failed to send message to user {user_id}: {e}")
                disconnected_websockets.append(websocket)
        
        # Clean up disconnected websockets
        for websocket in disconnected_websockets:
            self.user_connections[user_id].discard(websocket)
    
    async def broadcast_emotion_update(self, user_id: str, emotion_data: Dict[str, Any]):
        """Broadcast emotion detection update to user's connections"""
        message = {
            "type": "emotion_update",
            "data": {
                "user_id": user_id,
                "emotion": emotion_data.get("emotion"),
                "confidence": emotion_data.get("confidence"),
                "timestamp": emotion_data.get("timestamp", datetime.now(timezone.utc).isoformat()),
                "context": emotion_data.get("context", "real_time_detection")
            }
        }
        await self.send_to_user(user_id, message)
    
    async def broadcast_consent_update(self, user_id: str, consent_data: Dict[str, Any]):
        """Broadcast consent status change to user's connections"""
        message = {
            "type": "consent_update",
            "data": {
                "user_id": user_id,
                "action": consent_data.get("action"),  # granted, revoked, modified
                "app_id": consent_data.get("app_id"),
                "data_types": consent_data.get("data_types"),
                "status": consent_data.get("status"),
                "timestamp": consent_data.get("timestamp", datetime.now(timezone.utc).isoformat())
            }
        }
        await self.send_to_user(user_id, message)
    
    async def broadcast_twin_update(self, user_id: str, twin_data: Dict[str, Any]):
        """Broadcast digital twin state update to user's connections"""
        message = {
            "type": "twin_update",
            "data": {
                "user_id": user_id,
                "update_type": twin_data.get("update_type", "general"),
                "changed_features": twin_data.get("changed_features", []),
                "attributes": twin_data.get("attributes"),
                "timestamp": twin_data.get("timestamp", datetime.now(timezone.utc).isoformat())
            }
        }
        await self.send_to_user(user_id, message)
    
    async def broadcast_system_notification(self, user_id: str, notification: Dict[str, Any]):
        """Broadcast system notification to user's connections"""
        message = {
            "type": "system_notification",
            "data": {
                "user_id": user_id,
                "level": notification.get("level", "info"),  # info, warning, error
                "title": notification.get("title"),
                "message": notification.get("message"),
                "action_required": notification.get("action_required", False),
                "timestamp": notification.get("timestamp", datetime.now(timezone.utc).isoformat())
            }
        }
        await self.send_to_user(user_id, message)
    
    def get_active_connections(self) -> Dict[str, int]:
        """Get count of active connections per user"""
        return {
            user_id: len(connections) 
            for user_id, connections in self.user_connections.items()
        }
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get detailed connection statistics"""
        total_connections = sum(len(connections) for connections in self.user_connections.values())
        return {
            "total_connections": total_connections,
            "unique_users": len(self.user_connections),
            "connections_per_user": self.get_active_connections(),
            "service_status": "active"
        }

# Global WebSocket service instance
websocket_service = WebSocketService()
