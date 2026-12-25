"""
Digital Twin Service for Unified Digital Twin Server

Handles digital twin management operations including:
- Twin CRUD operations
- Emotion integration  
- Consent management
- Dashboard data generation
"""

import os
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any

class DigitalTwinService:
    """Digital Twin management service"""
    
    def __init__(self, mongodb_service):
        """Initialize Digital Twin service with MongoDB backend"""
        self.logger = logging.getLogger(__name__)
        self.mongodb = mongodb_service
        
        # Verify MongoDB connection
        if not self.mongodb.health_check():
            self.logger.error("MongoDB service not available")
            raise ConnectionError("MongoDB service not available")
        
        self.logger.info("Digital Twin service initialized with MongoDB")
    
    def create_twin(self, user_id: str, username: str, email: str, additional_metadata: Dict = None) -> Optional[Dict]:
        """Create a new digital twin"""
        try:
            twin_data = {
                'user_id': user_id,
                'username': username,
                'email': email,
                'privacy_settings': {
                    'data_retention_days': 365,
                    'allow_emotion_tracking': True,
                    'allow_data_sharing': False
                },
                'metadata': additional_metadata or {}
            }
            
            result = self.mongodb.create_twin(twin_data)
            
            if result:
                self.logger.info(f"Created digital twin for user: {user_id}")
                return self._format_twin_response(result)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to create twin: {e}")
            return None
    
    def get_twin(self, user_id: str) -> Optional[Dict]:
        """Get digital twin by user ID"""
        try:
            twin = self.mongodb.get_twin(user_id)
            
            if twin:
                return self._format_twin_response(twin)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get twin: {e}")
            return None
    
    def update_twin(self, user_id: str, update_data: Dict) -> bool:
        """Update digital twin"""
        try:
            success = self.mongodb.update_twin(user_id, update_data)
            
            if success:
                self.logger.info(f"Updated twin for user: {user_id}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to update twin: {e}")
            return False
    
    def delete_twin(self, user_id: str) -> bool:
        """Delete digital twin and all related data"""
        try:
            success = self.mongodb.delete_twin(user_id)
            
            if success:
                self.logger.info(f"Deleted twin for user: {user_id}")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to delete twin: {e}")
            return False
    
    def add_emotion_record(self, user_id: str, emotion: str, confidence: float,
                          session_id: str = None, detection_method: str = "api") -> bool:
        """Add emotion record to digital twin"""
        try:
            # Verify twin exists
            twin = self.mongodb.get_twin(user_id)
            if not twin:
                self.logger.error(f"Twin not found for user: {user_id}")
                return False
            
            emotion_data = {
                'emotion': emotion,
                'confidence': confidence,
                'session_id': session_id or f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                'detection_method': detection_method
            }
            
            success = self.mongodb.add_emotion_record(user_id, emotion_data)
            
            if success:
                self.logger.info(f"Added emotion record for user: {user_id} - {emotion} ({confidence})")
            
            return success
            
        except Exception as e:
            self.logger.error(f"Failed to add emotion record: {e}")
            return False
    
    def grant_consent(self, user_id: str, data_type: str, shared_with: str,
                     purpose: str, duration_hours: int = 24) -> Optional[str]:
        """Grant consent for data sharing"""
        try:
            # Verify twin exists
            twin = self.mongodb.get_twin(user_id)
            if not twin:
                self.logger.error(f"Twin not found for user: {user_id}")
                return None
            
            consent_data = {
                'data_type': data_type,
                'shared_with': shared_with,
                'purpose': purpose,
                'duration_hours': duration_hours
            }
            
            consent_id = self.mongodb.add_consent_record(user_id, consent_data)
            
            if consent_id:
                self.logger.info(f"Granted consent for user: {user_id} - {data_type}")
            
            return consent_id
            
        except Exception as e:
            self.logger.error(f"Failed to grant consent: {e}")
            return None
    
    def get_active_consents(self, user_id: str) -> List[Dict]:
        """Get active consents for user"""
        try:
            consents = self.mongodb.get_active_consents(user_id)
            return consents
            
        except Exception as e:
            self.logger.error(f"Failed to get consents: {e}")
            return []
    
    def get_dashboard_data(self, user_id: str) -> Optional[Dict]:
        """Get comprehensive dashboard data for user"""
        try:
            # Get twin data
            twin = self.mongodb.get_twin(user_id)
            if not twin:
                return None
            
            # Get recent emotions
            recent_emotions = self.mongodb.get_emotions(user_id, limit=10)
            
            # Get active consents
            active_consents = self.get_active_consents(user_id)
            
            # Calculate privacy score
            privacy_score = self._calculate_privacy_score(twin, active_consents)
            
            # Get last emotion
            last_emotion = recent_emotions[0] if recent_emotions else None
            
            dashboard_data = {
                'user_id': user_id,
                'username': twin.get('username'),
                'email': twin.get('email'),
                'created_at': twin.get('created_at'),
                'last_updated': twin.get('last_updated'),
                'last_emotion': last_emotion.get('emotion') if last_emotion else 'Unknown',
                'last_emotion_confidence': last_emotion.get('confidence') if last_emotion else 0.0,
                'last_emotion_time': last_emotion.get('timestamp') if last_emotion else None,
                'privacy_score': privacy_score,
                'total_emotions': len(recent_emotions),
                'total_consents': len(active_consents),
                'recent_emotions': recent_emotions[:5],  # Last 5 emotions
                'active_consents': active_consents,
                'privacy_settings': twin.get('privacy_settings', {})
            }
            
            return dashboard_data
            
        except Exception as e:
            self.logger.error(f"Failed to get dashboard data: {e}")
            return None
    
    def get_analytics(self, user_id: str) -> Optional[Dict]:
        """Get analytics data for user"""
        try:
            analytics = self.mongodb.get_user_analytics(user_id)
            
            if analytics:
                # Add some computed metrics
                analytics['analytics_generated_at'] = datetime.now(timezone.utc).isoformat()
                analytics['user_id'] = user_id
                
                # Calculate emotion trends
                emotion_distribution = analytics.get('emotion_distribution', [])
                if emotion_distribution:
                    most_common_emotion = max(emotion_distribution, key=lambda x: x['count'])
                    analytics['dominant_emotion'] = most_common_emotion['_id']
                    analytics['dominant_emotion_percentage'] = round(
                        (most_common_emotion['count'] / sum(e['count'] for e in emotion_distribution)) * 100, 1
                    )
            
            return analytics
            
        except Exception as e:
            self.logger.error(f"Failed to get analytics: {e}")
            return None
    
    def _format_twin_response(self, twin_data: Dict) -> Dict:
        """Format twin data for API response"""
        # Convert datetime objects to ISO strings
        formatted_twin = dict(twin_data)
        
        for key, value in formatted_twin.items():
            if isinstance(value, datetime):
                formatted_twin[key] = value.isoformat()
        
        return formatted_twin
    
    def _calculate_privacy_score(self, twin: Dict, active_consents: List[Dict]) -> float:
        """Calculate privacy score based on settings and consents"""
        try:
            score = 100.0  # Start with perfect privacy
            
            # Reduce score based on active consents
            consent_penalty = len(active_consents) * 5  # 5 points per active consent
            score -= min(consent_penalty, 30)  # Max 30 points penalty
            
            # Check privacy settings
            privacy_settings = twin.get('privacy_settings', {})
            
            if privacy_settings.get('allow_data_sharing', False):
                score -= 20
            
            if privacy_settings.get('allow_emotion_tracking', True):
                score -= 10  # Small penalty as it's core functionality
            
            # Ensure score is between 0 and 100
            return max(0.0, min(100.0, round(score, 1)))
            
        except Exception as e:
            self.logger.error(f"Error calculating privacy score: {e}")
            return 50.0  # Default middle score
    
    def get_service_stats(self) -> Dict:
        """Get service statistics"""
        try:
            mongodb_stats = self.mongodb.get_stats()
            
            return {
                'service_name': 'DigitalTwinService',
                'status': 'running',
                'mongodb_stats': mongodb_stats,
                'features': [
                    'Twin Management',
                    'Emotion Integration', 
                    'Consent Management',
                    'Analytics Dashboard',
                    'Privacy Controls'
                ]
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get service stats: {e}")
            return {'error': str(e)}
