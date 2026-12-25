"""
Background Consent Analyzer
Automatically triggers Smart Consent Analysis when emotions are detected
Does NOT modify existing AI or sync systems - works as a separate background process
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime, timezone
import threading
import time
from queue import Queue

logger = logging.getLogger(__name__)

class BackgroundConsentAnalyzer:
    """
    Background service that automatically triggers consent analysis
    when emotions are detected, without modifying existing systems
    """
    
    def __init__(self, primary_service, socketio_instance=None):
        """Initialize background consent analyzer"""
        self.primary_service = primary_service
        self.socketio = socketio_instance
        self.logger = logging.getLogger(__name__)
        
        # Queue for processing consent analysis requests
        self.analysis_queue = Queue()
        self.processing_thread = None
        self.is_running = False
        
        # Store recent consent decisions to avoid duplicates
        self.recent_decisions = {}
        self.decision_cache_timeout = 300  # 5 minutes
        
        self.logger.info("Background Consent Analyzer initialized")
    
    def start(self):
        """Start the background consent analysis processing"""
        if self.is_running:
            self.logger.warning("Background Consent Analyzer already running")
            return
        
        self.is_running = True
        self.processing_thread = threading.Thread(target=self._process_analysis_queue, daemon=True)
        self.processing_thread.start()
        self.logger.info("🤖 Background Consent Analyzer started")
    
    def stop(self):
        """Stop the background consent analysis processing"""
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join(timeout=5)
        self.logger.info("Background Consent Analyzer stopped")
    
    def queue_emotion_analysis(self, user_id: str, emotion_data: Dict[str, Any]):
        """
        Queue an emotion for consent analysis
        Called when new emotions are detected
        """
        try:
            # Check if we recently analyzed this user's emotions
            cache_key = f"{user_id}_{emotion_data.get('emotion')}_{emotion_data.get('timestamp', '')[:16]}"  # Minutes precision
            
            if self._is_recent_analysis(cache_key):
                self.logger.debug(f"Skipping recent emotion analysis for user {user_id}")
                return
            
            analysis_request = {
                'user_id': user_id,
                'emotion_data': emotion_data,
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'cache_key': cache_key
            }
            
            self.analysis_queue.put(analysis_request)
            self.logger.info(f"📥 Queued consent analysis for user {user_id} - emotion: {emotion_data.get('emotion')}")
            
        except Exception as e:
            self.logger.error(f"Failed to queue emotion analysis: {e}")
    
    def _process_analysis_queue(self):
        """Background thread that processes consent analysis requests"""
        self.logger.info("🔄 Consent analysis processing thread started")
        
        while self.is_running:
            try:
                # Get analysis request from queue (with timeout)
                if not self.analysis_queue.empty():
                    analysis_request = self.analysis_queue.get(timeout=1)
                    self._perform_consent_analysis(analysis_request)
                    self.analysis_queue.task_done()
                else:
                    time.sleep(0.1)  # Small delay when queue is empty
                    
            except Exception as e:
                if self.is_running:  # Only log if we're supposed to be running
                    self.logger.error(f"Error in consent analysis processing: {e}")
                time.sleep(1)  # Prevent tight error loops
    
    def _perform_consent_analysis(self, analysis_request: Dict[str, Any]):
        """Perform the actual consent analysis"""
        try:
            user_id = analysis_request['user_id']
            emotion_data = analysis_request['emotion_data']
            cache_key = analysis_request['cache_key']
            
            self.logger.info(f"🤖 Processing consent analysis for user {user_id}")
            
            # Use existing Primary Service for consent analysis
            context = {
                'requester': 'background_consent_analyzer',
                'source': 'automatic_emotion_detection',
                'trigger': 'background_analysis',
                'original_timestamp': emotion_data.get('timestamp')
            }
            
            # Perform consent analysis using existing system
            analysis_result = self.primary_service.analyze_consent_with_context(
                user_id=user_id,
                emotion_data=emotion_data,
                context=context
            )
            
            # Cache this analysis to prevent duplicates
            self.recent_decisions[cache_key] = {
                'timestamp': datetime.now(timezone.utc),
                'decision': analysis_result.get('decision') if analysis_result.get('success') else 'failed'
            }
            
            # Emit real-time update to frontend
            if self.socketio and analysis_result.get('success'):
                analysis_data = analysis_result
                
                self.socketio.emit('consent_analysis_complete', {
                    'user_id': user_id,
                    'analysis_result': {
                        'decision': analysis_data.get('decision'),
                        'confidence': analysis_data.get('confidence'),
                        'risk_level': analysis_data.get('risk_level'),
                        'recommendation': analysis_data.get('recommendation'),
                        'emotional_context': analysis_data.get('emotional_context'),
                        'trust_score': analysis_data.get('trust_score'),
                        'reasoning': analysis_data.get('reasoning')
                    },
                    'emotion_data': {
                        'emotion': emotion_data.get('emotion'),
                        'confidence': emotion_data.get('confidence'),
                        'timestamp': emotion_data.get('timestamp')
                    },
                    'analysis_timestamp': datetime.now(timezone.utc).isoformat(),
                    'source': 'background_analyzer'
                }, room=f'user_{user_id}')
                
                self.logger.info(f"🎯 Consent analysis completed for user {user_id}: {analysis_data.get('decision')} (confidence: {analysis_data.get('confidence')})")
            
            elif not analysis_result.get('success'):
                self.logger.warning(f"⚠️ Consent analysis failed for user {user_id}: {analysis_result.get('error')}")
            
        except Exception as e:
            self.logger.error(f"Failed to perform consent analysis: {e}")
    
    def _is_recent_analysis(self, cache_key: str) -> bool:
        """Check if we recently analyzed this emotion to prevent duplicates"""
        try:
            if cache_key not in self.recent_decisions:
                return False
            
            decision_time = self.recent_decisions[cache_key]['timestamp']
            time_diff = (datetime.now(timezone.utc) - decision_time).total_seconds()
            
            if time_diff > self.decision_cache_timeout:
                # Remove old cache entry
                del self.recent_decisions[cache_key]
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error checking recent analysis cache: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get status of the background consent analyzer"""
        return {
            'is_running': self.is_running,
            'queue_size': self.analysis_queue.qsize(),
            'recent_decisions_count': len(self.recent_decisions),
            'primary_service_available': self.primary_service is not None,
            'socketio_available': self.socketio is not None
        }
    
    def get_recent_decisions(self, user_id: str = None) -> Dict[str, Any]:
        """Get recent consent decisions, optionally filtered by user"""
        try:
            if user_id:
                # Filter by user_id
                user_decisions = {}
                for cache_key, decision_data in self.recent_decisions.items():
                    if cache_key.startswith(f"{user_id}_"):
                        user_decisions[cache_key] = decision_data
                return user_decisions
            else:
                return self.recent_decisions
                
        except Exception as e:
            self.logger.error(f"Error getting recent decisions: {e}")
            return {}

# Global instance
background_consent_analyzer = None

def get_background_consent_analyzer():
    """Get the global background consent analyzer instance"""
    return background_consent_analyzer

def initialize_background_consent_analyzer(primary_service, socketio_instance=None):
    """Initialize the global background consent analyzer"""
    global background_consent_analyzer
    
    if background_consent_analyzer is None:
        background_consent_analyzer = BackgroundConsentAnalyzer(primary_service, socketio_instance)
        background_consent_analyzer.start()
        logger.info("✅ Global Background Consent Analyzer initialized and started")
    
    return background_consent_analyzer
