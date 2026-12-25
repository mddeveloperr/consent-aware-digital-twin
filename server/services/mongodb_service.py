"""
MongoDB Service for Unified Digital Twin Server

Handles all MongoDB operations including:
- Database connection management
- CRUD operations for twins, emotions, consents
- Health checks and statistics
"""

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.errors import ConnectionFailure, DuplicateKeyError
from bson import ObjectId
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

# Add parent directories to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Import Digital Twin models
try:
    from Digital_Twin_System.models.digital_twin import DigitalTwin, EmotionState, EmotionRecord, ConsentRecord
except ImportError:
    # Fallback for when models aren't available
    pass

class MongoDBService:
    """MongoDB service for Digital Twin data management"""
    
    def __init__(self):
        """Initialize MongoDB connection"""
        self.logger = logging.getLogger(__name__)
        
        # Get MongoDB configuration from environment
        self.connection_string = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
        self.database_name = os.getenv('MONGODB_DB_NAME', 'Digital_Twin')  # Use MONGODB_DB_NAME from server/.env
        
        # Initialize connection
        self._connect()
        self._setup_collections()
        self._create_indexes()
    
    def _connect(self):
        """Establish MongoDB connection"""
        try:
            self.client = MongoClient(self.connection_string, serverSelectionTimeoutMS=5001)
            # Test connection
            self.client.admin.command('ping')
            self.db = self.client[self.database_name]
            self.logger.info(f"Connected to MongoDB: {self.database_name}")
        except ConnectionFailure as e:
            self.logger.error(f"Failed to connect to MongoDB: {e}")
            raise
    
    def _setup_collections(self):
        """Setup MongoDB collections"""
        # Regular database collections
        self.twins_collection = self.db.digital_twins
        self.emotions_collection = self.db.emotion_history
        self.consents_collection = self.db.consent_logs
        self.sessions_collection = self.db.login_sessions
        
        # Twin Data collections (separate storage)
        self.twin_emotions_collection = self.db.twin_emotions_data
        self.twin_consents_collection = self.db.twin_consents_data
        self.twin_states_collection = self.db.twin_states_data
        self.twin_features_collection = self.db.twin_features_data
        self.twin_profiles_collection = self.db.twin_profiles_data
    
    def _create_indexes(self):
        """Create database indexes for better performance"""
        try:
            # Digital Twins indexes
            self.twins_collection.create_index([("user_id", ASCENDING)], unique=True)
            self.twins_collection.create_index([("email", ASCENDING)])
            
            # Emotion History indexes (regular database)
            self.emotions_collection.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
            self.emotions_collection.create_index([("emotion", ASCENDING)])
            
            # Consent Logs indexes (regular database)
            self.consents_collection.create_index([("user_id", ASCENDING), ("is_active", ASCENDING)])
            self.consents_collection.create_index([("expires_at", ASCENDING)])
            
            # Twin Data indexes (separate twin storage)
            self.twin_emotions_collection.create_index([("user_id", ASCENDING), ("timestamp", DESCENDING)])
            self.twin_emotions_collection.create_index([("twin_id", ASCENDING), ("timestamp", DESCENDING)])
            self.twin_emotions_collection.create_index([("emotion", ASCENDING)])
            
            self.twin_consents_collection.create_index([("user_id", ASCENDING), ("is_active", ASCENDING)])
            self.twin_consents_collection.create_index([("twin_id", ASCENDING), ("is_active", ASCENDING)])
            self.twin_profiles_collection.create_index([("user_id", ASCENDING)], unique=True)
            
            self.twin_states_collection.create_index([("user_id", ASCENDING)], unique=True)
            self.twin_states_collection.create_index([("twin_id", ASCENDING)], unique=True)
            
            self.twin_features_collection.create_index([("user_id", ASCENDING), ("feature_id", ASCENDING)])
            self.twin_features_collection.create_index([("twin_id", ASCENDING), ("feature_id", ASCENDING)])
            
            self.logger.info("Database indexes created successfully (including twin data collections)")
        except Exception as e:
            self.logger.error(f"Failed to create indexes: {e}")
    
    def health_check(self):
        """Check MongoDB connection health"""
        try:
            self.client.admin.command('ping')
            return True
        except Exception:
            return False
    
    def get_stats(self):
        """Get database statistics"""
        try:
            return {
                "total_twins": self.twins_collection.count_documents({}),
                "total_emotions": self.emotions_collection.count_documents({}),
                "total_consents": self.consents_collection.count_documents({}),
                "total_sessions": self.sessions_collection.count_documents({}),
                "database_name": self.database_name,
                "connection_status": "connected" if self.health_check() else "disconnected"
            }
        except Exception as e:
            self.logger.error(f"Failed to get stats: {e}")
            return {"error": str(e)}
    
    # Twin CRUD operations
    def create_twin(self, twin_data):
        """Create a new digital twin"""
        try:
            # Ensure required fields
            if not all(key in twin_data for key in ['user_id', 'username', 'email']):
                raise ValueError("Missing required twin fields")
            
            # Add timestamps
            now = datetime.now(timezone.utc)
            twin_data.update({
                'created_at': now,
                'last_updated': now,
                '_id': twin_data['user_id']  # Use user_id as document ID
            })
            
            result = self.twins_collection.insert_one(twin_data)
            
            if result.inserted_id:
                self.logger.info(f"Created twin for user: {twin_data['user_id']}")
                return twin_data
            return None
            
        except DuplicateKeyError:
            self.logger.error(f"Twin already exists for user: {twin_data.get('user_id')}")
            return None
        except Exception as e:
            self.logger.error(f"Failed to create twin: {e}")
            return None
    
    def get_twin(self, user_id):
        """Get digital twin by user ID"""
        try:
            twin = self.twins_collection.find_one({"_id": user_id})
            if twin:
                # Convert ObjectId to string for JSON serialization
                if '_id' in twin:
                    twin['_id'] = str(twin['_id'])
                self.logger.info(f"Retrieved twin for user: {user_id}")
                return twin
            return None
        except Exception as e:
            self.logger.error(f"Failed to get twin: {e}")
            return None
    
    def update_twin(self, user_id, update_data):
        """Update digital twin"""
        try:
            update_data['last_updated'] = datetime.now(timezone.utc)
            
            result = self.twins_collection.update_one(
                {"_id": user_id},
                {"$set": update_data}
            )
            
            if result.modified_count > 0:
                self.logger.info(f"Updated twin for user: {user_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to update twin: {e}")
            return False
    
    def delete_twin(self, user_id):
        """Delete digital twin and all related data"""
        try:
            # Delete twin
            twin_result = self.twins_collection.delete_one({"_id": user_id})
            
            # Delete related data
            self.emotions_collection.delete_many({"user_id": user_id})
            self.consents_collection.delete_many({"user_id": user_id})
            self.sessions_collection.delete_many({"user_id": user_id})
            
            if twin_result.deleted_count > 0:
                self.logger.info(f"Deleted twin and related data for user: {user_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to delete twin: {e}")
            return False
    
    # Emotion operations
    def add_emotion_record(self, user_id, emotion_data):
        """Add emotion record to database with duplicate prevention"""
        try:
            current_time = datetime.now(timezone.utc)
            emotion = emotion_data['emotion']
            confidence = emotion_data['confidence']
            
            # Use provided timestamp if available, otherwise use current time
            if 'timestamp' in emotion_data and emotion_data['timestamp']:
                if isinstance(emotion_data['timestamp'], str):
                    # Parse ISO format timestamp
                    try:
                        record_time = datetime.fromisoformat(emotion_data['timestamp'].replace('Z', '+00:00'))
                    except ValueError:
                        record_time = current_time
                else:
                    record_time = emotion_data['timestamp']
            else:
                record_time = current_time
            
            # Check for duplicate within last 10 seconds
            time_threshold = current_time - timedelta(seconds=10)
            existing_emotion = self.emotions_collection.find_one({
                "user_id": user_id,
                "emotion": emotion,
                "timestamp": {"$gte": time_threshold},
                "confidence": {"$gte": confidence - 0.05, "$lte": confidence + 0.05}  # Similar confidence
            })
            
            if existing_emotion:
                self.logger.info(f"Duplicate emotion prevented for user: {user_id} - {emotion} ({confidence})")
                return True  # Return True to indicate "success" but no actual insert
            
            emotion_record = {
                "user_id": user_id,
                "emotion": emotion,
                "confidence": confidence,
                "timestamp": record_time,
                "session_id": emotion_data.get('session_id'),
                "detection_method": emotion_data.get('detection_method', 'api'),
                "source": emotion_data.get('source', 'api'),
                "context": emotion_data.get('context', 'real_time_detection'),
                "processing_time": emotion_data.get('processing_time'),
                "faces_detected": emotion_data.get('faces_detected')
            }
            
            result = self.emotions_collection.insert_one(emotion_record)
            
            if result.inserted_id:
                # Update twin's last_updated timestamp
                self.update_twin(user_id, {})
                self.logger.info(f"Added emotion record for user: {user_id} - {emotion} ({confidence}) at {record_time}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to add emotion record: {e}")
            return False
    
    def get_emotions(self, user_id, limit=10):
        """Get recent emotions for user"""
        try:
            emotions = list(self.emotions_collection.find(
                {"user_id": user_id}
            ).sort("timestamp", DESCENDING).limit(limit))
            
            # Convert ObjectId to string
            for emotion in emotions:
                emotion['_id'] = str(emotion['_id'])
            
            return emotions
        except Exception as e:
            self.logger.error(f"Failed to get emotions: {e}")
            return []
    
    def store_emotion_analysis(self, user_id, emotion_data):
        """Store emotion analysis data (alias for add_emotion_record with enhanced data)"""
        try:
            # Convert emotion analysis format to emotion record format
            emotion_record_data = {
                'emotion': emotion_data.get('emotion'),
                'confidence': emotion_data.get('confidence'),
                'session_id': emotion_data.get('session_id'),
                'detection_method': emotion_data.get('source', 'api'),
                'timestamp': emotion_data.get('timestamp'),
                'context': emotion_data.get('context', 'emotion_analysis'),
                'processing_time': emotion_data.get('processing_time'),
                'faces_detected': emotion_data.get('faces_detected'),
                'source': emotion_data.get('source', 'api')
            }
            
            # Use the existing add_emotion_record method
            result = self.add_emotion_record(user_id, emotion_record_data)
            
            if result:
                self.logger.info(f"Stored emotion analysis for user: {user_id} - {emotion_data.get('emotion')} ({emotion_data.get('confidence')})")
                return True
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to store emotion analysis: {e}")
            return False
    
    # Consent operations
    def add_consent_record(self, user_id, consent_data):
        """Add consent record"""
        try:
            from datetime import timedelta
            
            consent_record = {
                "user_id": user_id,
                "consent_id": str(ObjectId()),
                "data_type": consent_data['data_type'],
                "shared_with": consent_data['shared_with'],
                "purpose": consent_data['purpose'],
                "granted_at": datetime.now(timezone.utc),
                "expires_at": datetime.now(timezone.utc) + timedelta(hours=consent_data.get('duration_hours', 24)),
                "is_active": True
            }
            
            result = self.consents_collection.insert_one(consent_record)
            
            if result.inserted_id:
                self.logger.info(f"Added consent record for user: {user_id}")
                return consent_record['consent_id']
            return None
        except Exception as e:
            self.logger.error(f"Failed to add consent record: {e}")
            return None
    
    def get_active_consents(self, user_id):
        """Get active consents for user"""
        try:
            now = datetime.now(timezone.utc)
            consents = list(self.consents_collection.find({
                "user_id": user_id,
                "is_active": True,
                "expires_at": {"$gt": now}
            }))
            
            # Convert ObjectId to string
            for consent in consents:
                consent['_id'] = str(consent['_id'])
            
            return consents
        except Exception as e:
            self.logger.error(f"Failed to get consents: {e}")
            return []
    
    def get_consent_logs(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get consent logs for a user from consent_logs collection"""
        try:
            # Get consent logs from MongoDB sorted by timestamp (newest first)
            consent_logs = list(
                self.consents_collection.find(
                    {"user_id": user_id}
                ).sort([("shared_on", -1)]).limit(limit)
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
    
    def add_twin_consent(self, user_id, consent_data, twin_id=None):
        """Add consent record to twin data storage (separate from regular database)"""
        try:
            from datetime import timedelta
            current_time = datetime.now(timezone.utc)
            
            # Generate twin_id if not provided
            if not twin_id:
                twin_id = f"twin:{user_id}"
            
            twin_consent_record = {
                "user_id": user_id,
                "twin_id": twin_id,
                "consent_id": str(ObjectId()),
                "data_type": consent_data.get('data_type', 'unknown'),
                "shared_with": consent_data.get('shared_with', 'unknown'),
                "purpose": consent_data.get('purpose', 'unknown'),
                "granted_at": current_time,
                "expires_at": current_time + timedelta(hours=consent_data.get('duration_hours', 24)),
                "is_active": True,
                "source": consent_data.get('source', 'twin_storage'),
                "context": consent_data.get('context', 'digital_twin'),
                "data_type_twin": "twin_consent",
                "created_at": current_time
            }
            
            result = self.twin_consents_collection.insert_one(twin_consent_record)
            
            if result.inserted_id:
                self.logger.info(f"Added twin consent record for user: {user_id} - {consent_data.get('data_type')}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to add twin consent record: {e}")
            return False
    
    def get_user_analytics(self, user_id):
        """Get analytics data for user"""
        try:
            # Emotion distribution
            emotion_pipeline = [
                {"$match": {"user_id": user_id}},
                {"$group": {
                    "_id": "$emotion",
                    "count": {"$sum": 1},
                    "avg_confidence": {"$avg": "$confidence"}
                }}
            ]
            emotion_stats = list(self.emotions_collection.aggregate(emotion_pipeline))
            
            # Recent activity
            recent_emotions = self.get_emotions(user_id, 10)
            active_consents = self.get_active_consents(user_id)
            
            return {
                "emotion_distribution": emotion_stats,
                "recent_emotions": recent_emotions,
                "active_consents": active_consents,
                "total_emotions": len(recent_emotions),
                "total_consents": len(active_consents)
            }
        except Exception as e:
            self.logger.error(f"Failed to get analytics: {e}")
            return {}
    
    # ===========================
    # TWIN DATA OPERATIONS (Separate Storage)
    # ===========================
    
    def add_twin_emotion_record(self, user_id, emotion_data, twin_id=None):
        """Add emotion record to twin data storage (separate from regular database)"""
        try:
            current_time = datetime.now(timezone.utc)
            emotion = emotion_data['emotion']
            confidence = emotion_data['confidence']
            
            # Generate twin_id if not provided
            if not twin_id:
                twin_id = f"twin:{user_id}"
            
            # Use provided timestamp if available, otherwise use current time
            if 'timestamp' in emotion_data and emotion_data['timestamp']:
                if isinstance(emotion_data['timestamp'], str):
                    try:
                        record_time = datetime.fromisoformat(emotion_data['timestamp'].replace('Z', '+00:00'))
                    except ValueError:
                        record_time = current_time
                else:
                    record_time = emotion_data['timestamp']
            else:
                record_time = current_time
            
            # Check for duplicate within last 10 seconds in twin data
            time_threshold = current_time - timedelta(seconds=10)
            existing_emotion = self.twin_emotions_collection.find_one({
                "user_id": user_id,
                "emotion": emotion,
                "timestamp": {"$gte": time_threshold},
                "confidence": {"$gte": confidence - 0.05, "$lte": confidence + 0.05}
            })
            
            if existing_emotion:
                self.logger.info(f"Duplicate twin emotion prevented for user: {user_id} - {emotion} ({confidence})")
                return True
            
            twin_emotion_record = {
                "user_id": user_id,
                "twin_id": twin_id,
                "emotion": emotion,
                "confidence": confidence,
                "timestamp": record_time,
                "session_id": emotion_data.get('session_id'),
                "detection_method": emotion_data.get('detection_method', 'twin_api'),
                "source": emotion_data.get('source', 'twin_storage'),
                "context": emotion_data.get('context', 'digital_twin'),
                "processing_time": emotion_data.get('processing_time'),
                "faces_detected": emotion_data.get('faces_detected'),
                "data_type": "twin_emotion",
                "created_at": current_time
            }
            
            result = self.twin_emotions_collection.insert_one(twin_emotion_record)
            
            if result.inserted_id:
                self.logger.info(f"Added twin emotion record for user: {user_id} - {emotion} ({confidence}) at {record_time}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to add twin emotion record: {e}")
            return False
    
    def add_twin_emotion(self, user_id, emotion_data, twin_id=None):
        """Alias for add_twin_emotion_record - for unified database manager compatibility"""
        return self.add_twin_emotion_record(user_id, emotion_data, twin_id)
    
    def get_twin_emotions(self, user_id, limit=10):
        """Get recent emotions from twin data storage"""
        try:
            emotions = list(self.twin_emotions_collection.find(
                {"user_id": user_id}
            ).sort("timestamp", DESCENDING).limit(limit))
            
            # Convert ObjectId to string
            for emotion in emotions:
                emotion['_id'] = str(emotion['_id'])
            
            return emotions
        except Exception as e:
            self.logger.error(f"Failed to get twin emotions: {e}")
            return []
    
    def add_twin_state_record(self, user_id, state_data, twin_id=None):
        """Add or update twin state record"""
        try:
            current_time = datetime.now(timezone.utc)
            
            if not twin_id:
                twin_id = f"twin:{user_id}"
            
            twin_state_record = {
                "user_id": user_id,
                "twin_id": twin_id,
                "state_data": state_data,
                "last_updated": current_time,
                "data_type": "twin_state",
                "version": state_data.get('version', 1)
            }
            
            # Upsert (update if exists, insert if not)
            result = self.twin_states_collection.replace_one(
                {"user_id": user_id},
                twin_state_record,
                upsert=True
            )
            
            if result.upserted_id or result.modified_count > 0:
                self.logger.info(f"Updated twin state for user: {user_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to add twin state record: {e}")
            return False
    
    def get_twin_state(self, user_id):
        """Get twin state for user"""
        try:
            state = self.twin_states_collection.find_one({"user_id": user_id})
            if state:
                state['_id'] = str(state['_id'])
                return state
            return None
        except Exception as e:
            self.logger.error(f"Failed to get twin state: {e}")
            return None
    
    def add_twin_feature_record(self, user_id, feature_id, feature_data, twin_id=None):
        """Add or update twin feature record"""
        try:
            current_time = datetime.now(timezone.utc)
            
            if not twin_id:
                twin_id = f"twin:{user_id}"
            
            twin_feature_record = {
                "user_id": user_id,
                "twin_id": twin_id,
                "feature_id": feature_id,
                "feature_data": feature_data,
                "last_updated": current_time,
                "data_type": "twin_feature",
                "version": feature_data.get('version', 1)
            }
            
            # Upsert feature
            result = self.twin_features_collection.replace_one(
                {"user_id": user_id, "feature_id": feature_id},
                twin_feature_record,
                upsert=True
            )
            
            if result.upserted_id or result.modified_count > 0:
                self.logger.info(f"Updated twin feature {feature_id} for user: {user_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"Failed to add twin feature record: {e}")
            return False
    
    def get_twin_features(self, user_id):
        """Get all twin features for user"""
        try:
            features = list(self.twin_features_collection.find({"user_id": user_id}))
            
            # Convert ObjectId to string and organize by feature_id
            result = {}
            for feature in features:
                feature['_id'] = str(feature['_id'])
                feature_id = feature.get('feature_id')
                if feature_id:
                    result[feature_id] = feature
            
            return result
        except Exception as e:
            self.logger.error(f"Failed to get twin features: {e}")
            return {}
    
    def get_twin_analytics(self, user_id):
        """Get analytics data from twin storage"""
        try:
            # Emotion distribution from twin data
            emotion_pipeline = [
                {"$match": {"user_id": user_id}},
                {"$group": {
                    "_id": "$emotion",
                    "count": {"$sum": 1},
                    "avg_confidence": {"$avg": "$confidence"}
                }}
            ]
            emotion_stats = list(self.twin_emotions_collection.aggregate(emotion_pipeline))
            
            # Recent activity from twin data
            recent_emotions = self.get_twin_emotions(user_id, 10)
            twin_state = self.get_twin_state(user_id)
            twin_features = self.get_twin_features(user_id)
            
            return {
                "emotion_distribution": emotion_stats,
                "recent_emotions": recent_emotions,
                "twin_state": twin_state,
                "twin_features": twin_features,
                "total_emotions": len(recent_emotions),
                "source": "twin_data_storage"
            }
        except Exception as e:
            self.logger.error(f"Failed to get twin analytics: {e}")
            return {}
    
    def compare_twin_with_database(self, user_id, limit=20):
        """Compare twin data with regular database data"""
        try:
            # Get regular database data
            db_emotions = self.get_emotions(user_id, limit)
            db_consents = self.get_active_consents(user_id)
            
            # Get twin data
            twin_emotions = self.get_twin_emotions(user_id, limit)
            twin_state = self.get_twin_state(user_id)
            
            comparison = {
                "user_id": user_id,
                "database_data": {
                    "emotions_count": len(db_emotions),
                    "consents_count": len(db_consents),
                    "emotions": db_emotions,
                    "consents": db_consents
                },
                "twin_data": {
                    "emotions_count": len(twin_emotions),
                    "state_available": bool(twin_state),
                    "emotions": twin_emotions,
                    "state": twin_state
                },
                "comparison": {
                    "emotions_match": len(db_emotions) == len(twin_emotions),
                    "database_count": len(db_emotions),
                    "twin_count": len(twin_emotions),
                    "difference": len(db_emotions) - len(twin_emotions)
                }
            }
            
            return comparison
        except Exception as e:
            self.logger.error(f"Failed to compare twin with database: {e}")
            return {}
    
    def create_twin_profile(self, user_data: Dict[str, Any]) -> bool:
        """Create twin profile in twin data storage"""
        try:
            current_time = datetime.now(timezone.utc)
            user_id = user_data.get('user_id')
            
            if not user_id:
                self.logger.error("User ID required for twin profile creation")
                return False
            
            twin_profile = {
                "_id": user_id,  # Use user_id as primary key
                "user_id": user_id,
                "twin_id": f"twin:{user_id}",
                "username": user_data.get('username', user_id),
                "email": user_data.get('email', ''),
                "created_at": current_time,
                "last_updated": current_time,
                "privacy_settings": user_data.get('privacy_settings', {
                    'data_retention_days': 365,
                    'allow_emotion_tracking': True,
                    'allow_data_sharing': False
                }),
                "metadata": user_data.get('metadata', {}),
                "profile_type": "twin_profile",
                "is_active": True
            }
            
            # Use upsert to avoid duplicates
            result = self.twin_profiles_collection.replace_one(
                {"_id": user_id},
                twin_profile,
                upsert=True
            )
            
            if result.upserted_id or result.modified_count > 0:
                self.logger.info(f"✅ Created/updated twin profile for user: {user_id}")
                return True
            return False
        except Exception as e:
            self.logger.error(f"❌ Failed to create twin profile for {user_id}: {e}")
            return False
    
    def get_twin_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get twin profile from twin data storage"""
        try:
            profile = self.twin_profiles_collection.find_one({"_id": user_id})
            
            if profile:
                # Convert ObjectId fields to string if needed
                if '_id' in profile:
                    profile['_id'] = str(profile['_id'])
                
                self.logger.info(f"✅ Retrieved twin profile for user: {user_id}")
                return profile
            else:
                self.logger.info(f"ℹ️ No twin profile found for user: {user_id}")
                return None
        except Exception as e:
            self.logger.error(f"❌ Failed to get twin profile for {user_id}: {e}")
            return None
    
    def delete_twin_profile(self, user_id: str) -> bool:
        """Delete twin profile and all related twin data"""
        try:
            # Delete twin profile
            profile_result = self.twin_profiles_collection.delete_one({"_id": user_id})
            
            # Delete related twin data
            self.twin_emotions_collection.delete_many({"user_id": user_id})
            self.twin_consents_collection.delete_many({"user_id": user_id})
            
            if profile_result.deleted_count > 0:
                self.logger.info(f"✅ Deleted twin profile and related data for user: {user_id}")
                return True
            else:
                self.logger.warning(f"⚠️ No twin profile found to delete for user: {user_id}")
                return False
                
        except Exception as e:
            self.logger.error(f"❌ Failed to delete twin profile for {user_id}: {e}")
            return False
    
    def close(self):
        """Close MongoDB connection"""
        try:
            if hasattr(self, 'client'):
                self.client.close()
                self.logger.info("MongoDB connection closed")
        except Exception as e:
            self.logger.error(f"Error closing MongoDB connection: {e}")
