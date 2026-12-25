"""
Custom Digital Twin Service
Replacement for ditto_service.py using our custom platform

This service provides the same interface as the original DittoService
but uses our custom digital twin platform instead of Eclipse Ditto.
"""

import os
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
import requests
from dotenv import load_dotenv
from services.custom_digital_twin_platform import CustomDigitalTwinPlatform

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

class CustomDittoService:
    """
    Custom Digital Twin Service - Compatible replacement for DittoService
    
    Provides the same interface as the original DittoService but uses
    our custom platform instead of Eclipse Ditto.
    """
    
    def __init__(self, mongodb_client = None, namespace: str = "consent.aware"):
        """Initialize the Custom Ditto Service"""
        self.logger = logging.getLogger(__name__)
        self.namespace = namespace
        self._socketio_emitter = None  # Will be set by app.py
        self.mongodb_client = mongodb_client  # Store reference to MongoDB client
        
        if mongodb_client:
            self.platform = CustomDigitalTwinPlatform(mongodb_client)
            self.connected = True
            # Setup MongoDB collections for direct storage
            self.db = mongodb_client[os.getenv('MONGODB_DB_NAME', 'Digital_Twin')]
            self.emotions_collection = self.db.emotion_history
        else:
            self.platform = None
            self.connected = False
            self.db = None
            self.emotions_collection = None
            
        self.logger.info(f"Initialized CustomDittoService with namespace: {self.namespace}")
    
    def set_socketio_emitter(self, emitter_func):
        """Set the SocketIO emitter function for real-time updates"""
        self._socketio_emitter = emitter_func
        self.logger.info("SocketIO emitter configured for real-time updates")
    
    def _emit_real_time_update(self, user_id: str, event_type: str, data: Dict[str, Any]):
        """Emit real-time update via WebSocket if available"""
        if self._socketio_emitter:
            try:
                self._socketio_emitter(user_id, event_type, data)
            except Exception as e:
                self.logger.warning(f"Failed to emit real-time update: {e}")
    
    def health_check(self) -> bool:
        """Check if the custom platform is healthy"""
        if not self.platform:
            return False
            
        try:
            health = self.platform.health_check()
            return health.get("status") == "healthy"
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return False
    
    def create_thing(self, user_id: str, user_info: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new digital twin"""
        if not self.platform:
            raise Exception("Platform not initialized")
            
        try:
            # Prepare attributes
            attributes = {
                "userId": user_id,
                "name": user_info.get('name', 'Unknown User'),
                "email": user_info.get('email', ''),
                "consentStatus": user_info.get('consent_status', 'revoked'),
                "createdAt": datetime.now(timezone.utc).isoformat(),
                "lastUpdated": datetime.now(timezone.utc).isoformat(),
                "version": "1.0.0"
            }
            
            # Prepare features
            features = {
                "emotionDetection": {
                    "definition": [f"{self.namespace}:EmotionDetector:1.0.0"],
                    "properties": {
                        "currentEmotion": "neutral",
                        "confidence": 0.0,
                        "lastUpdated": datetime.now(timezone.utc).isoformat(),
                        "isActive": False,
                        "modelVersion": "emotion_model.h5",
                        "detectionCount": 0
                    },
                    "desiredProperties": {
                        "detectionEnabled": True,
                        "sampleRate": 30,
                        "confidenceThreshold": 0.5
                    }
                },
                "emotionHistory": {
                    "definition": [f"{self.namespace}:EmotionHistory:1.0.0"],
                    "properties": {
                        "recentEmotions": [],
                        "sessionCount": 0,
                        "totalDetections": 0,
                        "lastSessionDate": datetime.now(timezone.utc).isoformat()
                    }
                },
                "dataConsent": {
                    "definition": [f"{self.namespace}:DataConsent:1.0.0"],
                    "properties": {
                        "dataRetentionDays": 365,
                        "allowAnalytics": True,
                        "allowSharing": False,
                        "consentGivenAt": datetime.now(timezone.utc).isoformat(),
                        "lastUpdated": datetime.now(timezone.utc).isoformat()
                    }
                }
            }
            
            # Create the thing
            result = self.platform.create_thing(
                thing_id=user_id,
                namespace=self.namespace,
                attributes=attributes,
                features=features
            )
            
            self.logger.info(f"Successfully created digital twin: {user_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to create thing {user_id}: {e}")
            raise
    
    def get_thing(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get a digital twin by user ID"""
        if not self.platform:
            return None
            
        return self.platform.get_thing(user_id, self.namespace)
    
    def get_thing_data(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get complete digital twin data including features"""
        if not self.platform:
            return None
        
        try:
            # Get the main thing data
            thing_data = self.platform.get_thing(user_id, self.namespace)
            
            if not thing_data:
                return None
            
            # Get all features for this thing
            features = self.platform.get_all_features(user_id, self.namespace)
            if features:
                thing_data['features'] = features
            
            return thing_data
            
        except Exception as e:
            self.logger.error(f"Failed to get thing data for {user_id}: {e}")
            return None
    
    def update_emotion_data(self, user_id: str, emotion_data: Dict[str, Any]) -> bool:
        """Update emotion detection data for a digital twin"""
        if not self.platform:
            return False
            
        try:
            # Update emotion detection feature
            emotion_properties = {
                "currentEmotion": emotion_data.get('emotion', 'neutral'),
                "confidence": float(emotion_data.get('confidence', 0.0)),
                "lastUpdated": datetime.now(timezone.utc).isoformat(),
                "isActive": True,
                "detectionCount": emotion_data.get('detection_count', 1)
            }
            
            # Update emotion detection feature
            self.platform.update_feature_properties(
                user_id, "emotionDetection", emotion_properties, self.namespace
            )
            
            # Add to emotion history (Digital Twin feature)
            self._add_to_emotion_history(user_id, emotion_data)
            
            # Store in MongoDB emotion_history collection
            self._store_in_mongodb_emotion_history(user_id, emotion_data)
            
            # Emit real-time update
            self._emit_real_time_update(user_id, 'emotion_update', {
                'emotion': emotion_data.get('emotion', 'neutral'),
                'confidence': emotion_data.get('confidence', 0.0),
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'context': emotion_data.get('context', 'real_time_detection')
            })
            
            self.logger.info(f"Updated emotion data for user: {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update emotion data for {user_id}: {e}")
            return False
    
    def _add_to_emotion_history(self, user_id: str, emotion_data: Dict[str, Any]):
        """Add emotion to history feature"""
        try:
            # Get current history
            current_feature = self.platform.get_feature(user_id, "emotionHistory", self.namespace)
            
            if current_feature:
                history = current_feature.get('properties', {})
                recent_emotions = history.get('recentEmotions', [])
                
                # Add new emotion to history
                new_emotion = {
                    "emotion": emotion_data.get('emotion', 'neutral'),
                    "confidence": float(emotion_data.get('confidence', 0.0)),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "session_id": emotion_data.get('session_id', 'default')
                }
                
                recent_emotions.append(new_emotion)
                
                # Keep only last 50 emotions
                if len(recent_emotions) > 50:
                    recent_emotions = recent_emotions[-50:]
                
                # Update history properties
                updated_properties = {
                    "recentEmotions": recent_emotions,
                    "totalDetections": history.get('totalDetections', 0) + 1,
                    "lastSessionDate": datetime.now(timezone.utc).isoformat()
                }
                
                self.platform.update_feature_properties(
                    user_id, "emotionHistory", updated_properties, self.namespace
                )
            
        except Exception as e:
            self.logger.error(f"Failed to add emotion to history for {user_id}: {e}")
    
    def _store_in_mongodb_emotion_history(self, user_id: str, emotion_data: Dict[str, Any]):
        """Store emotion data directly in MongoDB emotion_history collection"""
        try:
            if self.emotions_collection is None:
                self.logger.warning("MongoDB emotions collection not available")
                return
            
            # Prepare emotion record for MongoDB
            emotion_record = {
                "user_id": user_id,
                "emotion": emotion_data.get('emotion', 'neutral'),
                "confidence": float(emotion_data.get('confidence', 0.0)),
                "timestamp": datetime.now(timezone.utc),
                "source": emotion_data.get('source', 'api'),
                "context": emotion_data.get('context', 'emotion_detection'),
                "session_id": emotion_data.get('session_id', 'default'),
                "processing_time": emotion_data.get('processing_time'),
                "faces_detected": emotion_data.get('faces_detected', 1)
            }
            
            # Insert into MongoDB
            result = self.emotions_collection.insert_one(emotion_record)
            
            if result.inserted_id:
                self.logger.info(f"✅ Stored emotion record in MongoDB for user {user_id}: {emotion_data.get('emotion')}")
                return str(result.inserted_id)
            else:
                self.logger.error(f"❌ Failed to insert emotion record in MongoDB for user {user_id}")
                return None
                
        except Exception as e:
            self.logger.error(f"❌ Exception storing emotion in MongoDB for {user_id}: {e}")
            return None

    def update_consent_status(self, user_id: str, consent_data: Dict[str, Any]) -> bool:
        """Update consent status for a digital twin"""
        if not self.platform:
            return False
            
        try:
            # Update consent feature
            consent_properties = {
                "dataRetentionDays": consent_data.get('data_retention_days', 365),
                "allowAnalytics": consent_data.get('allow_analytics', False),
                "allowSharing": consent_data.get('allow_sharing', False),
                "lastUpdated": datetime.now(timezone.utc).isoformat()
            }
            
            # Update attributes
            attributes = {
                "consentStatus": consent_data.get('consent_status', 'revoked'),
                "lastUpdated": datetime.now(timezone.utc).isoformat()
            }
            
            # Update both feature and attributes
            self.platform.update_feature_properties(
                user_id, "dataConsent", consent_properties, self.namespace
            )
            self.platform.update_thing_attributes(user_id, attributes, self.namespace)
            
            # Emit real-time consent update
            self._emit_real_time_update(user_id, 'consent_update', {
                'action': 'updated',
                'status': consent_data.get('consent_status', 'revoked'),
                'data_retention_days': consent_data.get('data_retention_days', 365),
                'allow_analytics': consent_data.get('allow_analytics', False),
                'allow_sharing': consent_data.get('allow_sharing', False),
                'timestamp': datetime.now(timezone.utc).isoformat()
            })
            
            self.logger.info(f"Updated consent status for user: {user_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update consent for {user_id}: {e}")
            return False
    
    def search_things(self, query: str = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Search for digital twins"""
        if not self.platform:
            return []
            
        return self.platform.search_things(query, self.namespace, limit)
    
    def delete_thing(self, user_id: str) -> bool:
        """Delete a digital twin"""
        if not self.platform:
            return False
            
        return self.platform.delete_thing(user_id, self.namespace)
    
    def get_thing_stats(self, user_id: str) -> Dict[str, Any]:
        """Get statistics for a digital twin"""
        if not self.platform:
            return {}
            
        try:
            thing = self.platform.get_thing(user_id, self.namespace)
            if not thing:
                return {}
            
            # Get emotion history stats
            emotion_feature = self.platform.get_feature(user_id, "emotionHistory", self.namespace)
            emotion_stats = {}
            
            if emotion_feature:
                properties = emotion_feature.get('properties', {})
                recent_emotions = properties.get('recentEmotions', [])
                
                # Calculate emotion distribution
                emotion_counts = {}
                for emotion_entry in recent_emotions:
                    emotion = emotion_entry.get('emotion', 'unknown')
                    emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1
                
                emotion_stats = {
                    "total_detections": properties.get('totalDetections', 0),
                    "recent_count": len(recent_emotions),
                    "emotion_distribution": emotion_counts,
                    "last_session": properties.get('lastSessionDate')
                }
            
            return {
                "thing_id": thing.get('thingId'),
                "created_at": thing.get('createdAt'),
                "last_modified": thing.get('lastModified'),
                "revision": thing.get('revision', 1),
                "emotion_stats": emotion_stats,
                "consent_status": thing.get('attributes', {}).get('consentStatus', 'unknown')
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get stats for {user_id}: {e}")
            return {}
    
    def get_platform_status(self) -> Dict[str, Any]:
        """Get platform status and statistics"""
        if not self.platform:
            return {
                "status": "disconnected",
                "platform": "custom_digital_twin",
                "connected": False
            }
        
        try:
            health = self.platform.health_check()
            stats = self.platform.get_platform_stats()
            
            return {
                "status": health.get("status", "unknown"),
                "platform": "custom_digital_twin",
                "version": "1.0.0",
                "connected": self.connected,
                "namespace": self.namespace,
                "statistics": stats,
                "health": health
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get platform status: {e}")
            return {
                "status": "error",
                "error": str(e),
                "connected": False
            }

    def get_consent_logs(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get consent logs for a user from MongoDB"""
        try:
            if self.consent_collection is None:
                self.logger.warning("Consent collection not available")
                return []
            
            # Get consent logs from MongoDB sorted by timestamp (newest first)
            consent_logs = list(
                self.consent_collection.find(
                    {"user_id": user_id}
                ).sort([("timestamp", -1)]).limit(limit)
            )
            
            # Convert ObjectId to string for JSON serialization
            for log in consent_logs:
                if '_id' in log:
                    log['_id'] = str(log['_id'])
            
            self.logger.info(f"Retrieved {len(consent_logs)} consent logs for user: {user_id}")
            return consent_logs
            
        except Exception as e:
            self.logger.error(f"Failed to get consent logs for {user_id}: {e}")
            return []
