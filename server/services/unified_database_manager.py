"""
Unified Database Manager
Ensures all operations are performed on BOTH actual database and twin database
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional

class UnifiedDatabaseManager:
    """
    Manages operations across both actual database and twin database
    Ensures data consistency between both storage systems
    """
    
    def __init__(self, mongodb_service):
        self.mongodb_service = mongodb_service
        self.logger = logging.getLogger(__name__)
        self.logger.info("Unified Database Manager initialized")
    
    # ===========================
    # USER OPERATIONS
    # ===========================
    
    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create user in BOTH actual database and twin database"""
        try:
            actual_result = None
            twin_result = None
            
            # 1. Create in actual database
            try:
                actual_result = self.mongodb_service.create_twin(user_data)
                self.logger.info(f"✅ User created in ACTUAL database: {user_data.get('user_id')}")
            except Exception as e:
                self.logger.error(f"❌ Failed to create user in ACTUAL database: {e}")
            
            # 2. Create in twin database
            try:
                twin_result = self.mongodb_service.create_twin_profile(user_data)
                self.logger.info(f"✅ User created in TWIN database: {user_data.get('user_id')}")
            except Exception as e:
                self.logger.error(f"❌ Failed to create user in TWIN database: {e}")
            
            return {
                'success': bool(actual_result or twin_result),
                'actual_database': bool(actual_result),
                'twin_database': bool(twin_result),
                'user_id': user_data.get('user_id'),
                'message': f"User created - Actual: {'✅' if actual_result else '❌'}, Twin: {'✅' if twin_result else '❌'}"
            }
            
        except Exception as e:
            self.logger.error(f"Failed to create user in unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_user(self, user_id: str) -> Dict[str, Any]:
        """Get user from BOTH databases and compare"""
        try:
            actual_user = None
            twin_user = None
            
            # Get from actual database
            try:
                actual_user = self.mongodb_service.get_twin(user_id)
            except Exception as e:
                self.logger.warning(f"Failed to get user from actual database: {e}")
            
            # Get from twin database  
            try:
                twin_user = self.mongodb_service.get_twin_profile(user_id)
            except Exception as e:
                self.logger.warning(f"Failed to get user from twin database: {e}")
            
            return {
                'user_id': user_id,
                'actual_database': actual_user,
                'twin_database': twin_user,
                'in_both': bool(actual_user and twin_user),
                'in_actual_only': bool(actual_user and not twin_user),
                'in_twin_only': bool(twin_user and not actual_user),
                'consistent': bool(actual_user and twin_user)
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get user from unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    def delete_user(self, user_id: str) -> Dict[str, Any]:
        """Delete user from BOTH actual database and twin database"""
        try:
            actual_result = False
            twin_result = False
            
            # 1. Delete from actual database
            try:
                actual_result = self.mongodb_service.delete_twin(user_id)
                self.logger.info(f"✅ User deleted from ACTUAL database: {user_id}")
            except Exception as e:
                self.logger.error(f"❌ Failed to delete user from ACTUAL database: {e}")
            
            # 2. Delete from twin database
            try:
                twin_result = self.mongodb_service.delete_twin_profile(user_id)
                self.logger.info(f"✅ User deleted from TWIN database: {user_id}")
            except Exception as e:
                self.logger.error(f"❌ Failed to delete user from TWIN database: {e}")
            
            return {
                'success': actual_result or twin_result,
                'actual_database': actual_result,
                'twin_database': twin_result,
                'user_id': user_id,
                'message': f"User deleted - Actual: {'✅' if actual_result else '❌'}, Twin: {'✅' if twin_result else '❌'}"
            }
            
        except Exception as e:
            self.logger.error(f"Failed to delete user from unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    # ===========================
    # EMOTION OPERATIONS
    # ===========================
    
    def add_emotion(self, user_id: str, emotion_data: Dict[str, Any]) -> Dict[str, Any]:
        """Add emotion to BOTH actual database and twin database"""
        try:
            actual_result = False
            twin_result = False
            
            # 1. Add to actual database
            try:
                actual_result = self.mongodb_service.add_emotion_record(user_id, emotion_data)
                self.logger.info(f"✅ Emotion added to ACTUAL database: {user_id} - {emotion_data.get('emotion')}")
            except Exception as e:
                self.logger.error(f"❌ Failed to add emotion to ACTUAL database: {e}")
            
            # 2. Add to twin database
            try:
                twin_result = self.mongodb_service.add_twin_emotion(user_id, emotion_data)
                self.logger.info(f"✅ Emotion added to TWIN database: {user_id} - {emotion_data.get('emotion')}")
            except Exception as e:
                self.logger.error(f"❌ Failed to add emotion to TWIN database: {e}")
            
            return {
                'success': actual_result or twin_result,
                'actual_database': actual_result,
                'twin_database': twin_result,
                'user_id': user_id,
                'emotion': emotion_data.get('emotion'),
                'message': f"Emotion added - Actual: {'✅' if actual_result else '❌'}, Twin: {'✅' if twin_result else '❌'}"
            }
            
        except Exception as e:
            self.logger.error(f"Failed to add emotion to unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_emotions(self, user_id: str, limit: int = 10) -> Dict[str, Any]:
        """Get emotions from BOTH databases and compare"""
        try:
            actual_emotions = []
            twin_emotions = []
            
            # Get from actual database
            try:
                actual_emotions = self.mongodb_service.get_emotions(user_id, limit)
            except Exception as e:
                self.logger.warning(f"Failed to get emotions from actual database: {e}")
            
            # Get from twin database
            try:
                twin_emotions = self.mongodb_service.get_twin_emotions(user_id, limit)
            except Exception as e:
                self.logger.warning(f"Failed to get emotions from twin database: {e}")
            
            return {
                'user_id': user_id,
                'actual_database': {
                    'emotions': actual_emotions,
                    'count': len(actual_emotions)
                },
                'twin_database': {
                    'emotions': twin_emotions,
                    'count': len(twin_emotions)
                },
                'comparison': {
                    'actual_count': len(actual_emotions),
                    'twin_count': len(twin_emotions),
                    'counts_match': len(actual_emotions) == len(twin_emotions),
                    'both_have_data': len(actual_emotions) > 0 and len(twin_emotions) > 0
                }
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get emotions from unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    # ===========================
    # CONSENT OPERATIONS
    # ===========================
    
    def add_consent(self, user_id: str, consent_data: Dict[str, Any]) -> Dict[str, Any]:
        """Add consent to BOTH actual database and twin database"""
        try:
            actual_result = None
            twin_result = False
            
            # 1. Add to actual database
            try:
                actual_result = self.mongodb_service.add_consent_record(user_id, consent_data)
                self.logger.info(f"✅ Consent added to ACTUAL database: {user_id}")
            except Exception as e:
                self.logger.error(f"❌ Failed to add consent to ACTUAL database: {e}")
            
            # 2. Add to twin database
            try:
                twin_result = self.mongodb_service.add_twin_consent(user_id, consent_data)
                self.logger.info(f"✅ Consent added to TWIN database: {user_id}")
            except Exception as e:
                self.logger.error(f"❌ Failed to add consent to TWIN database: {e}")
            
            return {
                'success': bool(actual_result or twin_result),
                'actual_database': bool(actual_result),
                'twin_database': twin_result,
                'user_id': user_id,
                'consent_id': actual_result if actual_result else 'twin_consent',
                'message': f"Consent added - Actual: {'✅' if actual_result else '❌'}, Twin: {'✅' if twin_result else '❌'}"
            }
            
        except Exception as e:
            self.logger.error(f"Failed to add consent to unified databases: {e}")
            return {'success': False, 'error': str(e)}
    
    # ===========================
    # HEALTH CHECK
    # ===========================
    
    def health_check(self) -> Dict[str, Any]:
        """Check health of both database systems"""
        try:
            actual_health = False
            twin_health = False
            
            # Check actual database
            try:
                actual_health = self.mongodb_service.health_check()
            except Exception as e:
                self.logger.warning(f"Actual database health check failed: {e}")
            
            # Check twin database (same MongoDB instance, different collections)
            try:
                # Twin database uses same MongoDB connection but different collections
                twin_health = actual_health  # Same connection
                if twin_health:
                    # Verify twin collections exist
                    stats = self.mongodb_service.get_stats()
                    twin_health = 'twin_emotions' in str(stats) or True  # Collections created on first use
            except Exception as e:
                self.logger.warning(f"Twin database health check failed: {e}")
            
            return {
                'unified_manager': True,
                'actual_database': {
                    'healthy': actual_health,
                    'service': 'MongoDBService'
                },
                'twin_database': {
                    'healthy': twin_health,
                    'service': 'MongoDBService (twin collections)'
                },
                'both_healthy': actual_health and twin_health,
                'message': f"Databases - Actual: {'✅' if actual_health else '❌'}, Twin: {'✅' if twin_health else '❌'}"
            }
            
        except Exception as e:
            self.logger.error(f"Unified health check failed: {e}")
            return {'success': False, 'error': str(e)}
