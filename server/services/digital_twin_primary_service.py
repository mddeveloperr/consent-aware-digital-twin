"""
Digital Twin Primary Service
==========================

Primary service for all data operations. Implements digital twin-first architecture
where the digital twin is the authoritative source of truth, with database used
for background persistence and analytics.

Author: Digital Twin System
Date: August 12, 2025
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import uuid
import asyncio
import threading

logger = logging.getLogger(__name__)

class DigitalTwinPrimaryService:
    """
    Primary service for all data operations.
    Digital Twin is the authoritative source of truth.
    Database is used for background persistence and analytics.
    """
    
    def __init__(self, ditto_service, mongodb_service, blockchain_service=None):
        """Initialize the primary service"""
        self.ditto_service = ditto_service
        self.mongodb_service = mongodb_service
        self.blockchain_service = blockchain_service
        
        # Background sync configuration
        self.sync_queue = []
        self.sync_lock = threading.Lock()
        self.sync_thread = None
        self.sync_running = False
        
        logger.info("Digital Twin Primary Service initialized - Digital Twin is authoritative source of truth")
    
    def start_background_sync(self):
        """Start background database synchronization"""
        if self.sync_running:
            return
        
        self.sync_running = True
        self.sync_thread = threading.Thread(target=self._background_sync_worker, daemon=True)
        self.sync_thread.start()
        logger.info("Started background database synchronization")
    
    def stop_background_sync(self):
        """Stop background database synchronization"""
        self.sync_running = False
        if self.sync_thread:
            self.sync_thread.join(timeout=5)
        logger.info("Stopped background database synchronization")
    
    def _background_sync_worker(self):
        """Background worker for database synchronization"""
        import time
        while self.sync_running:
            try:
                if self.sync_queue:
                    with self.sync_lock:
                        # Process all pending sync operations
                        sync_operations = self.sync_queue.copy()
                        self.sync_queue.clear()
                    
                    for operation in sync_operations:
                        self._execute_sync_operation(operation)
                
                time.sleep(2)  # Check for sync operations every 2 seconds
            except Exception as e:
                logger.error(f"Background sync error: {e}")
                time.sleep(5)
    
    def _execute_sync_operation(self, operation: Dict[str, Any]):
        """Execute a single sync operation"""
        try:
            op_type = operation.get('type')
            user_id = operation.get('user_id')
            data = operation.get('data')
            
            if op_type == 'emotion_sync':
                self._sync_emotion_to_database(user_id, data)
            elif op_type == 'consent_sync':
                self._sync_consent_to_database(user_id, data)
            elif op_type == 'twin_sync':
                self._sync_twin_to_database(user_id, data)
            
            logger.debug(f"Synced {op_type} for user {user_id}")
        except Exception as e:
            logger.error(f"Sync operation failed: {e}")
    
    def _sync_emotion_to_database(self, user_id: str, emotion_data: Dict[str, Any]):
        """Sync emotion data to database"""
        if self.mongodb_service:
            self.mongodb_service.store_emotion_analysis(user_id, emotion_data)
    
    def _sync_consent_to_database(self, user_id: str, consent_data: Dict[str, Any]):
        """Sync consent data to database"""
        if self.mongodb_service:
            self.mongodb_service.twin_consents_collection.insert_one({
                'user_id': user_id,
                'consent_id': consent_data.get('consent_id'),
                'decision': consent_data.get('decision'),
                'confidence': consent_data.get('confidence'),
                'is_active': consent_data.get('consent_status') == 'granted',
                'timestamp': consent_data.get('timestamp')
            })
    
    def _sync_twin_to_database(self, user_id: str, twin_data: Dict[str, Any]):
        """Sync complete twin state to database"""
        if self.mongodb_service:
            self.mongodb_service.create_twin_profile({**twin_data, 'user_id': user_id})
    
    def _queue_sync_operation(self, op_type: str, user_id: str, data: Dict[str, Any]):
        """Queue a sync operation for background processing"""
        operation = {
            'type': op_type,
            'user_id': user_id,
            'data': data,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        with self.sync_lock:
            self.sync_queue.append(operation)
    
    # ===========================
    # PRIMARY DATA OPERATIONS
    # ===========================
    
    def store_emotion_data(self, user_id: str, emotion_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Store emotion data - Digital Twin First
        1. Store in digital twin immediately (authoritative)
        2. Queue background database sync
        3. Return digital twin state
        """
        try:
            # Enhance emotion data with metadata
            enhanced_emotion_data = {
                **emotion_data,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'emotion_id': str(uuid.uuid4()),
                'source': 'primary_service'
            }
            
            # 1. Store in Digital Twin (AUTHORITATIVE)
            twin_result = self.ditto_service.update_emotion_data(user_id, enhanced_emotion_data)
            
            # 1.5. ALSO Store in Twin Database Collections (NEW)
            twin_db_result = False
            if self.mongodb_service:
                try:
                    twin_emotion_data = {
                        **enhanced_emotion_data,
                        'source': 'primary_service',
                        'twin_session_id': f"primary_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                        'twin_metadata': {
                            'storage_type': 'twin',
                            'created_by': 'digital_twin_primary_service',
                            'authoritative': True
                        }
                    }
                    twin_db_result = self.mongodb_service.add_twin_emotion(user_id, twin_emotion_data)
                    logger.info(f"Twin database storage: {'success' if twin_db_result else 'failed'} for user {user_id}")
                except Exception as e:
                    logger.error(f"Twin database storage failed in primary service: {e}")
                    twin_db_result = False
            
            if twin_result:
                logger.info(f"Emotion data stored in digital twin for user {user_id}")
                
                # 2. Queue background database sync
                self._queue_sync_operation('emotion_sync', user_id, enhanced_emotion_data)
                
                # 3. Return digital twin state
                twin_state = self.get_user_twin_state(user_id)
                
                return {
                    'success': True,
                    'message': 'Emotion data stored successfully',
                    'user_id': user_id,
                    'emotion_id': enhanced_emotion_data['emotion_id'],
                    'twin_state': twin_state.get('data', {}),
                    'sync_queued': True,
                    'stored_in_twin_platform': True,
                    'stored_in_twin_database': bool(twin_db_result)
                }
            else:
                return {
                    'success': False,
                    'error': 'Failed to store emotion data in digital twin',
                    'stored_in_twin_platform': False,
                    'stored_in_twin_database': bool(twin_db_result)
                }
                
        except Exception as e:
            logger.error(f"Failed to store emotion data for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def store_consent_decision(self, user_id: str, consent_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Store consent decision - Digital Twin First with Blockchain
        1. Store in digital twin immediately (authoritative)
        2. Record to blockchain if applicable
        3. Queue background database sync
        4. Return digital twin state with transaction info
        """
        try:
            # Enhance consent data with metadata
            enhanced_consent_data = {
                **consent_data,
                'user_id': user_id,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'consent_id': str(uuid.uuid4()),
                'source': 'primary_service'
            }
            
            # 1. Store in Digital Twin (AUTHORITATIVE)
            twin_result = self.ditto_service.update_consent_status(user_id, enhanced_consent_data)
            
            if twin_result:
                logger.info(f"Consent decision stored in digital twin for user {user_id}")
                
                # 2. Record to blockchain if service available
                blockchain_result = None
                if self.blockchain_service and consent_data.get('record_to_blockchain', True):
                    try:
                        blockchain_result = self.blockchain_service.record_consent_decision(enhanced_consent_data)
                        if blockchain_result.get('success'):
                            # Update digital twin with blockchain transaction hash
                            enhanced_consent_data['blockchain_tx_hash'] = blockchain_result.get('transaction_hash')
                            self.ditto_service.update_consent_status(user_id, enhanced_consent_data)
                    except Exception as blockchain_error:
                        logger.warning(f"Blockchain recording failed: {blockchain_error}")
                
                # 3. Queue background database sync
                self._queue_sync_operation('consent_sync', user_id, enhanced_consent_data)
                
                # 4. Return digital twin state with transaction info
                twin_state = self.get_user_twin_state(user_id)
                
                result = {
                    'success': True,
                    'message': 'Consent decision stored successfully',
                    'user_id': user_id,
                    'consent_id': enhanced_consent_data['consent_id'],
                    'twin_state': twin_state.get('data', {}),
                    'sync_queued': True
                }
                
                if blockchain_result:
                    result['blockchain'] = {
                        'recorded': blockchain_result.get('success', False),
                        'transaction_hash': blockchain_result.get('transaction_hash'),
                        'network': blockchain_result.get('network', 'unknown')
                    }
                
                return result
            else:
                return {
                    'success': False,
                    'error': 'Failed to store consent decision in digital twin'
                }
                
        except Exception as e:
            logger.error(f"Failed to store consent decision for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_user_twin_state(self, user_id: str) -> Dict[str, Any]:
        """
        Get complete user state from Digital Twin (authoritative source)
        """
        try:
            # Get data from Digital Twin (authoritative)
            twin_data = self.ditto_service.get_thing(user_id)
            
            if twin_data:
                # Extract features and format response
                features = twin_data.get('features', {})
                
                formatted_state = {
                    'user_id': user_id,
                    'last_emotion': features.get('emotion', {}).get('properties', {}),
                    'consent_status': features.get('consent', {}).get('properties', {}),
                    'session_info': features.get('session', {}).get('properties', {}),
                    'twin_metadata': {
                        'thing_id': twin_data.get('thingId'),
                        'policy_id': twin_data.get('policyId'),
                        'last_modified': twin_data.get('_modified'),
                        'revision': twin_data.get('_revision')
                    }
                }
                
                return {
                    'success': True,
                    'data': formatted_state,
                    'source': 'digital_twin_authoritative'
                }
            else:
                return {
                    'success': False,
                    'error': 'Digital twin not found for user',
                    'user_id': user_id
                }
                
        except Exception as e:
            logger.error(f"Failed to get twin state for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_user_consents(self, user_id: str, limit: int = 50) -> Dict[str, Any]:
        """
        Get user consent history from Digital Twin (authoritative source)
        """
        try:
            # Get current state from digital twin
            twin_state = self.get_user_twin_state(user_id)
            
            if twin_state.get('success'):
                consent_data = twin_state.get('data', {}).get('consent_status', {})
                
                # Format as consent list for frontend compatibility
                consents = []
                if consent_data:
                    consents.append({
                        'consent_id': consent_data.get('consent_id'),
                        'user_id': user_id,
                        'decision': consent_data.get('decision', 'unknown'),
                        'confidence': consent_data.get('confidence', 0.0),
                        'timestamp': consent_data.get('timestamp'),
                        'blockchain_tx_hash': consent_data.get('blockchain_tx_hash'),
                        'source': 'digital_twin'
                    })
                
                return {
                    'success': True,
                    'consents': consents,
                    'total': len(consents),
                    'source': 'digital_twin_authoritative'
                }
            else:
                return twin_state
                
        except Exception as e:
            logger.error(f"❌ Failed to get consents for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def get_user_emotions(self, user_id: str, limit: int = 50) -> Dict[str, Any]:
        """
        Get user emotion history from Digital Twin (authoritative source)
        """
        try:
            # Get current state from digital twin
            twin_state = self.get_user_twin_state(user_id)
            
            if twin_state.get('success'):
                emotion_data = twin_state.get('data', {}).get('last_emotion', {})
                
                # Format as emotion list for frontend compatibility
                emotions = []
                if emotion_data:
                    emotions.append({
                        'emotion_id': emotion_data.get('emotion_id'),
                        'user_id': user_id,
                        'emotion': emotion_data.get('emotion', 'unknown'),
                        'confidence': emotion_data.get('confidence', 0.0),
                        'timestamp': emotion_data.get('timestamp'),
                        'source': 'digital_twin'
                    })
                
                return {
                    'success': True,
                    'emotions': emotions,
                    'total': len(emotions),
                    'source': 'digital_twin_authoritative'
                }
            else:
                return twin_state
                
        except Exception as e:
            logger.error(f"❌ Failed to get emotions for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def analyze_consent_with_context(self, user_id: str, emotion_data: Dict[str, Any], context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyze consent decision using digital twin context
        1. Get current twin state for context
        2. Perform consent analysis
        3. Store decision in digital twin
        4. Return analysis with twin state
        """
        try:
            # Get current twin context
            twin_state = self.get_user_twin_state(user_id)
            current_context = twin_state.get('data', {}) if twin_state.get('success') else {}
            
            # Prepare analysis data with twin context
            analysis_context = {
                'user_id': user_id,
                'emotion_data': emotion_data,
                'twin_context': current_context,
                'additional_context': context or {}
            }
            
            # Import consent analyzer
            from services.smart_consent_analyzer import SmartConsentAnalyzer
            analyzer = SmartConsentAnalyzer(self.mongodb_service, self.ditto_service)
            
            # Perform analysis 
            analysis_result = analyzer.analyze_consent_decision(
                user_id=user_id,
                new_emotion_data=emotion_data,
                requester=context.get('requester', 'primary_service') if context else 'primary_service'
            )
            
            # Store decision in digital twin if analysis was successful
            if analysis_result.get('success') and analysis_result.get('decision'):
                consent_decision = {
                    # Chain logging is done once, by /api/blockchain/log
                    'record_to_blockchain': False,
                    'consent_status': 'granted' if analysis_result['decision'] == 'grant' else 'revoked',
                    'decision': analysis_result.get('decision'),
                    'confidence': analysis_result.get('confidence', 0.0),
                    'reasoning': analysis_result.get('reasoning', ''),
                    'trust_score': analysis_result.get('trust_score', 0.0),
                    'analysis_context': analysis_context
                }
                
                # Store in digital twin
                store_result = self.store_consent_decision(user_id, consent_decision)
                
                if store_result.get('success'):
                    analysis_result['twin_updated'] = True
                    analysis_result['twin_state'] = store_result.get('twin_state', {})
            
            return analysis_result
            
        except Exception as e:
            logger.error(f"❌ Failed consent analysis for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def _log_consent_decision(self, user_id: str, decision_result: Dict, requester: str):
        """Log consent decision to MongoDB consent_decisions collection"""
        try:
            logger.info(f"🔍 Attempting to log consent decision for {user_id}")
            logger.info(f"🔍 MongoDB service available: {self.mongodb_service is not None}")
            logger.info(f"🔍 MongoDB service has db: {hasattr(self.mongodb_service, 'db') if self.mongodb_service else False}")
            
            log_entry = {
                'user_id': user_id,
                'requester': requester,
                'decision': decision_result.get('decision'),
                'confidence': decision_result.get('confidence'),
                'reasoning': decision_result.get('reasoning'),
                'emotional_context': decision_result.get('emotional_context'),
                'timestamp': datetime.now(timezone.utc),
                'analyzer_version': '1.0.0'
            }
            
            logger.info(f"🔍 Log entry prepared: {log_entry}")
            
            # Store in MongoDB for audit trail
            if self.mongodb_service and hasattr(self.mongodb_service, 'db'):
                logger.info("🔍 MongoDB service and db are available, attempting insert...")
                consent_decisions = self.mongodb_service.db.consent_decisions
                result = consent_decisions.insert_one(log_entry)
                logger.info(f"📝 Primary service logged consent decision for {user_id} (requester: {requester}) - Insert ID: {result.inserted_id}")
            else:
                logger.warning(f"❌ MongoDB service not available for logging consent decision")
                logger.warning(f"   mongodb_service: {self.mongodb_service}")
                logger.warning(f"   has db attr: {hasattr(self.mongodb_service, 'db') if self.mongodb_service else 'N/A'}")
            
        except Exception as e:
            logger.error(f"Failed to log consent decision: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
    
    def create_user_twin(self, user_id: str, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new digital twin for user
        """
        try:
            # Enhance user data with metadata
            enhanced_user_data = {
                **user_data,
                'user_id': user_id,
                'created_timestamp': datetime.now(timezone.utc).isoformat(),
                'source': 'primary_service'
            }
            
            # Create in digital twin
            twin_result = self.ditto_service.create_thing(user_id, enhanced_user_data)
            
            if twin_result.get('success'):
                logger.info(f"✅ Digital twin created for user {user_id}")
                
                # Queue background database sync
                self._queue_sync_operation('twin_sync', user_id, enhanced_user_data)
                
                # Get created twin state
                twin_state = self.get_user_twin_state(user_id)
                
                return {
                    'success': True,
                    'message': 'Digital twin created successfully',
                    'user_id': user_id,
                    'thing_id': twin_result.get('thing_id'),
                    'twin_state': twin_state.get('data', {}),
                    'sync_queued': True
                }
            else:
                return twin_result
                
        except Exception as e:
            logger.error(f"❌ Failed to create twin for user {user_id}: {e}")
            return {'success': False, 'error': str(e)}
    
    def health_check(self) -> Dict[str, Any]:
        """Check health of primary service and dependencies"""
        try:
            ditto_healthy = self.ditto_service.health_check() if self.ditto_service else False
            mongodb_healthy = self.mongodb_service.health_check() if self.mongodb_service else False
            blockchain_healthy = self.blockchain_service.health_check() if self.blockchain_service else True  # Optional
            
            sync_status = {
                'running': self.sync_running,
                'queue_size': len(self.sync_queue) if hasattr(self, 'sync_queue') else 0
            }
            
            overall_healthy = ditto_healthy and mongodb_healthy
            
            return {
                'healthy': overall_healthy,
                'architecture': 'digital_twin_primary',
                'components': {
                    'digital_twin_service': ditto_healthy,
                    'mongodb_service': mongodb_healthy,
                    'blockchain_service': blockchain_healthy,
                    'background_sync': sync_status
                },
                'data_flow': 'digital_twin_first_with_background_sync'
            }
            
        except Exception as e:
            logger.error(f"Primary service health check failed: {e}")
            return {
                'healthy': False,
                'error': str(e)
            }
