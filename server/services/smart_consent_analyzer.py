"""
Smart Consent Analyzer for Digital Twin System

This service analyzes user data patterns and makes intelligent consent decisions:
- Compares new emotion data with historical patterns
- Analyzes Digital Twin state vs database records
- Makes smart consent recommendations based on emotional context
- Integrates with existing Digital Twin infrastructure

Author: Digital Twin System
Date: August 12, 2025
"""

import logging
import statistics
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum

logger = logging.getLogger(__name__)

class ConsentDecision(Enum):
    """Simplified consent decision options - only Grant or Revoke"""
    GRANT = "grant"
    REVOKE = "revoke"

class ConsentRiskLevel(Enum):
    """Risk levels for consent decisions"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

class SmartConsentAnalyzer:
    """
    Intelligent consent analyzer that makes decisions based on:
    - Current emotional state
    - Historical emotion patterns
    - Digital Twin state consistency
    - Database comparison analysis
    """
    
    # A negative emotion at or above this confidence revokes consent whatever the score
    NEGATIVE_CONFIDENCE = 0.7
    # Number of recent readings used for emotional stability
    WINDOW = 10

    def __init__(self, mongodb_service, ditto_service):
        """Initialize the Smart Consent Analyzer"""
        self.mongodb_service = mongodb_service
        self.ditto_service = ditto_service
        self.logger = logging.getLogger(__name__)
        
        # Emotion weights for consent decisions (simplified for grant/revoke only)
        # The model reports six classes; contempt and disgust remain for older records
        self.emotion_weights = {
            'anger': 0.1,       # Very low trust - revoke
            'contempt': 0.2,    # Low trust - revoke
            'disgust': 0.2,     # Low trust - revoke
            'fear': 0.2,        # Low trust - revoke
            'happiness': 0.9,   # High trust - grant consent ✓
            'neutral': 0.7,     # Medium trust - generally grant
            'sadness': 0.3,     # Low trust - revoke
            'surprise': 0.6     # Uncertain but okay - grant
        }
        
        self.logger.info("Smart Consent Analyzer initialized")
    
    def analyze_consent_decision(self, user_id: str, new_emotion_data: Dict[str, Any], 
                               requester: str = "system") -> Dict[str, Any]:
        """
        Main analysis function that makes smart consent decisions
        
        Args:
            user_id: User identifier
            new_emotion_data: Latest emotion detection data
            requester: Who is requesting the consent decision
            
        Returns:
            Dict with consent decision, reasoning, and confidence
        """
        try:
            self.logger.info(f"🤖 Analyzing consent decision for user {user_id}")
            
            # Step 1: Get Digital Twin current state
            twin_state = self._get_twin_state(user_id)
            
            # Step 2: Get historical emotion patterns
            emotion_history = self._get_emotion_history(user_id)
            
            # Step 3: Compare Twin vs Database consistency
            consistency_score = self._check_data_consistency(user_id, twin_state, emotion_history)
            
            # Step 4: Analyze current emotional context
            emotional_analysis = self._analyze_emotional_context(new_emotion_data, emotion_history)
            
            # Step 5: Make consent decision
            decision_result = self._make_consent_decision(
                user_id, emotional_analysis, consistency_score, twin_state
            )
            
            # Step 6: Log decision reasoning
            self._log_decision_reasoning(user_id, decision_result, requester)
            
            return decision_result
            
        except Exception as e:
            self.logger.error(f"❌ Consent analysis failed for user {user_id}: {e}")
            return {
                'success': False,
                'decision': ConsentDecision.REVOKE.value,  # Default to REVOKE for safety
                'confidence': 0.0,
                'reasoning': f"Analysis failed: {str(e)}",
                'risk_level': ConsentRiskLevel.HIGH.value,
                'recommendation': 'Revoked due to analysis error for user protection'
            }
    
    def _get_twin_state(self, user_id: str) -> Dict[str, Any]:
        """Get current Digital Twin state"""
        try:
            # Get from MongoDB
            twin_data = self.mongodb_service.get_twin(user_id)
            
            # Get from Ditto platform
            ditto_thing = None
            if self.ditto_service:
                ditto_thing = self.ditto_service.get_thing(user_id)
            
            return {
                'mongodb_twin': twin_data,
                'ditto_thing': ditto_thing,
                'has_twin': twin_data is not None,
                'has_ditto': ditto_thing is not None
            }
        except Exception as e:
            self.logger.error(f"Failed to get twin state: {e}")
            return {'mongodb_twin': None, 'ditto_thing': None, 'has_twin': False, 'has_ditto': False}
    
    def _get_emotion_history(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Get recent emotion history for pattern analysis"""
        try:
            emotions = self.mongodb_service.get_emotions(user_id, limit)
            self.logger.info(f"📊 Retrieved {len(emotions)} emotion records for analysis")
            return emotions
        except Exception as e:
            self.logger.error(f"Failed to get emotion history: {e}")
            return []
    
    def _check_data_consistency(self, user_id: str, twin_state: Dict, emotion_history: List) -> float:
        """
        Compare Digital Twin state with database records for consistency
        Returns consistency score (0.0 - 1.0)
        """
        try:
            score = 1.0
            issues = []
            
            # Check if twin exists in both places
            if twin_state['has_twin'] != twin_state['has_ditto']:
                score -= 0.3
                issues.append("Twin state mismatch between MongoDB and Ditto")
            
            # Check emotion count consistency
            mongodb_twin = twin_state.get('mongodb_twin')
            if mongodb_twin:
                db_emotion_count = len(emotion_history)
                twin_login_count = mongodb_twin.get('metadata', {}).get('login_count')
                
                # Expect at least some emotions if user has logged in
                if twin_login_count is None:
                    pass  # logins are not tracked for this twin
                elif twin_login_count > 0 and db_emotion_count == 0:
                    score -= 0.4
                    issues.append("No emotions found despite login history")
                elif db_emotion_count > twin_login_count * 10:  # Unrealistic emotion count
                    score -= 0.2
                    issues.append("Unusually high emotion detection rate")
            
            # Check recent activity consistency
            if emotion_history:
                latest_emotion = emotion_history[0]
                emotion_time = self._parse_time(latest_emotion.get('timestamp'))
                if emotion_time:
                    time_diff = datetime.now(timezone.utc) - emotion_time
                    
                    # If last emotion is very old but user is active, something's wrong
                    if time_diff.total_seconds() > 3600:  # 1 hour
                        score -= 0.1
                        issues.append("Emotion data appears stale")
            
            if issues:
                self.logger.warning(f"⚠️ Data consistency issues for {user_id}: {issues}")
            else:
                self.logger.info(f"✅ Data consistency check passed for {user_id}")
            
            return max(0.0, score)
            
        except Exception as e:
            self.logger.error(f"Data consistency check failed: {e}")
            return 0.5  # Neutral score on error
    
    def _analyze_emotional_context(self, new_emotion: Dict, history: List) -> Dict[str, Any]:
        """Analyze emotional context for consent decision"""
        try:
            current_emotion = new_emotion.get('emotion', '').lower()
            current_confidence = float(new_emotion.get('confidence', 0.0))
            
            # Stability and trend of the numeric emotion signal
            signal = self._emotion_signal(new_emotion, history)
            emotion_trend = self._calculate_emotion_trend(signal)
            stability_score = self._calculate_emotion_stability(signal)
            
            # Calculate trust score based on current emotion
            trust_score = self.emotion_weights.get(current_emotion, 0.5) * current_confidence
            
            analysis = {
                'current_emotion': current_emotion,
                'confidence': current_confidence,
                'trust_score': trust_score,
                'emotion_trend': emotion_trend,
                'stability_score': stability_score,
                'is_positive_state': current_emotion in ['happiness', 'neutral', 'surprise'],
                'is_negative_state': current_emotion in ['anger', 'sadness', 'fear', 'disgust', 'contempt'],
                'historical_pattern': self._get_emotion_pattern(history)
            }
            
            self.logger.info(f"😊 Emotional analysis: {current_emotion} (trust: {trust_score:.2f})")
            return analysis
            
        except Exception as e:
            self.logger.error(f"Emotional analysis failed: {e}")
            return {
                'current_emotion': 'unknown',
                'confidence': 0.0,
                'trust_score': 0.5,
                'emotion_trend': 0.0,
                'stability_score': 0.5,
                'is_positive_state': False,
                'is_negative_state': False
            }
    
    def _emotion_signal(self, new_emotion: Dict, history: List) -> List[Tuple[float, datetime]]:
        """Numeric emotion signal E, newest first: trust weight of the emotion x confidence"""
        records = [new_emotion] + list(history)
        # The current reading is usually already stored as the newest history record
        if history and all(history[0].get(k) == new_emotion.get(k) for k in ('emotion', 'confidence')):
            records = list(history)
        now = datetime.now(timezone.utc)
        return [(self.emotion_weights.get(str(r.get('emotion', '')).lower(), 0.0) * float(r.get('confidence') or 0.0),
                 self._parse_time(r.get('timestamp')) or now) for r in records[:self.WINDOW]]
    
    @staticmethod
    def _parse_time(value) -> Optional[datetime]:
        """Timezone-aware datetime from a datetime or ISO string"""
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                return None
        if not isinstance(value, datetime):
            return None
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    
    def _calculate_emotion_stability(self, signal: List) -> float:
        """Paper: S = 1 - sigma(E) / sigma_max over the recent window (1.0 = very stable)"""
        if len(signal) < 2:
            return 0.5  # one reading says nothing about stability
        sigma_max = max(self.emotion_weights.values()) / 2  # largest deviation on [0, max weight]
        return max(0.0, 1.0 - statistics.pstdev(value for value, _ in signal) / sigma_max)
    
    def _calculate_emotion_trend(self, signal: List) -> float:
        """Paper: T = (E_t - E_{t-1}) / dt, per minute. Readings under a minute apart count as one minute"""
        if len(signal) < 2:
            return 0.0
        (current, current_time), (previous, previous_time) = signal[:2]
        minutes = max(1.0, (current_time - previous_time).total_seconds() / 60)
        return (current - previous) / minutes
    
    def _get_emotion_pattern(self, history: List) -> Dict[str, float]:
        """Get emotional pattern distribution"""
        if not history:
            return {}
        
        try:
            emotions = [e.get('emotion', '').lower() for e in history]
            pattern = {}
            for emotion in emotions:
                pattern[emotion] = pattern.get(emotion, 0) + 1
            
            # Convert to percentages
            total = len(emotions)
            for emotion in pattern:
                pattern[emotion] = pattern[emotion] / total
            
            return pattern
        except:
            return {}
    
    def _make_consent_decision(self, user_id: str, emotional_analysis: Dict, 
                             consistency_score: float, twin_state: Dict) -> Dict[str, Any]:
        """Make the final consent decision based on all analysis"""
        try:
            trust_score = emotional_analysis.get('trust_score', 0.5)
            is_positive = emotional_analysis.get('is_positive_state', False)
            is_negative = emotional_analysis.get('is_negative_state', False)
            stability = emotional_analysis.get('stability_score', 0.5)
            trend = emotional_analysis.get('emotion_trend', 0.0)
            
            # Base decision logic
            decision_confidence = 0.0
            reasoning_parts = []
            
            # Factor 1: Data consistency (30% weight)
            consistency_weight = consistency_score * 0.3
            reasoning_parts.append(f"Data consistency: {consistency_score:.2f}")
            
            # Factor 2: Current emotional state (40% weight)
            emotion_weight = trust_score * 0.4
            reasoning_parts.append(f"Current emotion trust: {trust_score:.2f}")
            
            # Factor 3: Emotional stability (20% weight)
            stability_weight = stability * 0.2
            reasoning_parts.append(f"Emotional stability: {stability:.2f}")
            
            # Factor 4: Trend analysis (10% weight)
            trend_score = min(1.0, max(0.0, (1 + trend) / 2))  # 0.5 = no change
            trend_weight = trend_score * 0.1
            reasoning_parts.append(f"Emotion trend: {trend:+.2f}/min")
            
            # Calculate overall confidence
            decision_confidence = consistency_weight + emotion_weight + stability_weight + trend_weight
            
            # Make decision based on score thresholds (simplified: only grant or revoke)
            if is_negative and emotional_analysis.get('confidence', 0.0) >= self.NEGATIVE_CONFIDENCE:
                decision = ConsentDecision.REVOKE.value
                risk_level = ConsentRiskLevel.HIGH.value
                recommendation = f"❌ REVOKE consent - Negative emotion detected with high confidence (score: {decision_confidence:.2f})"
            elif decision_confidence >= 0.6 and is_positive:
                decision = ConsentDecision.GRANT.value
                risk_level = ConsentRiskLevel.LOW.value
                recommendation = f"✅ GRANT consent - User in positive emotional state (score: {decision_confidence:.2f})"
            else:
                decision = ConsentDecision.REVOKE.value
                risk_level = ConsentRiskLevel.HIGH.value if is_negative else ConsentRiskLevel.MEDIUM.value
                recommendation = f"❌ REVOKE consent - User protection mode activated (score: {decision_confidence:.2f})"
            
            result = {
                'success': True,
                'decision': decision,
                'confidence': round(decision_confidence, 3),
                'risk_level': risk_level,
                'recommendation': recommendation,
                'reasoning': '; '.join(reasoning_parts),
                'emotional_context': emotional_analysis.get('current_emotion'),
                'trust_score': round(trust_score, 3),
                'consistency_score': round(consistency_score, 3),
                'stability_score': round(stability, 3),
                'trend': round(trend, 3),
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
            
            self.logger.info(f"🎯 Consent decision for {user_id}: {decision} (confidence: {decision_confidence:.3f})")
            return result
            
        except Exception as e:
            self.logger.error(f"Decision making failed: {e}")
            return {
                'success': False,
                'decision': ConsentDecision.REVOKE.value,  # Default to REVOKE for safety
                'confidence': 0.0,
                'reasoning': f"Decision logic error: {str(e)}",
                'risk_level': ConsentRiskLevel.HIGH.value,
                'recommendation': 'Revoked due to decision logic error for user protection'
            }
    
    def _log_decision_reasoning(self, user_id: str, decision_result: Dict, requester: str):
        """Log the consent decision reasoning for audit purposes"""
        try:
            log_entry = {
                'user_id': user_id,
                'requester': requester,
                'decision': decision_result.get('decision'),
                'confidence': decision_result.get('confidence'),
                'reasoning': decision_result.get('reasoning'),
                'emotional_context': decision_result.get('emotional_context'),
                'risk_level': decision_result.get('risk_level'),
                'trust_score': decision_result.get('trust_score'),
                'consistency_score': decision_result.get('consistency_score'),
                'stability_score': decision_result.get('stability_score'),
                'trend': decision_result.get('trend'),
                'recommendation': decision_result.get('recommendation'),
                'timestamp': datetime.now(timezone.utc),
                'analyzer_version': '1.0.0',
                # Additional analytics fields for research
                'analysis_metadata': {
                    'decision_factors': {
                        'data_consistency_weight': 0.3,
                        'emotional_state_weight': 0.4,
                        'emotional_stability_weight': 0.2,
                        'emotion_trend_weight': 0.1
                    },
                    'decision_threshold': 0.6,
                    'emotion_weights': self.emotion_weights,
                    'processing_timestamp': datetime.now(timezone.utc).isoformat()
                }
            }
            
            # Store in MongoDB for audit trail
            if self.mongodb_service and hasattr(self.mongodb_service, 'db'):
                consent_decisions = self.mongodb_service.db.consent_decisions
                consent_decisions.insert_one(log_entry)
                self.logger.info(f"📝 Logged consent decision for {user_id}")
                
                # Also update analytics counters
                self._update_analytics_counters(decision_result)
            
        except Exception as e:
            self.logger.error(f"Failed to log decision reasoning: {e}")
    
    def _update_analytics_counters(self, decision_result: Dict):
        """Update analytics counters for performance tracking"""
        try:
            if not (self.mongodb_service and hasattr(self.mongodb_service, 'db')):
                return
            
            analytics_collection = self.mongodb_service.db.consent_analyzer_analytics
            
            # Increment daily counters
            today = datetime.now(timezone.utc).strftime('%Y-%m-%d')
            decision_type = decision_result.get('decision', 'unknown')
            emotional_context = decision_result.get('emotional_context', 'unknown')
            risk_level = decision_result.get('risk_level', 'unknown')
            confidence = decision_result.get('confidence', 0)
            
            # Update or create daily analytics
            analytics_collection.update_one(
                {'date': today},
                {
                    '$inc': {
                        'total_decisions': 1,
                        f'decisions.{decision_type}': 1,
                        f'emotions.{emotional_context}': 1,
                        f'risk_levels.{risk_level}': 1
                    },
                    '$push': {
                        'confidence_scores': confidence
                    },
                    '$set': {
                        'last_updated': datetime.now(timezone.utc)
                    }
                },
                upsert=True
            )
            
        except Exception as e:
            self.logger.error(f"Failed to update analytics counters: {e}")
    
    def get_user_consent_pattern(self, user_id: str) -> Dict[str, Any]:
        """Get user's historical consent decision patterns"""
        try:
            if not (self.mongodb_service and hasattr(self.mongodb_service, 'db')):
                return {}
            
            consent_decisions = self.mongodb_service.db.consent_decisions
            decisions = list(consent_decisions.find({'user_id': user_id}).sort('timestamp', -1).limit(20))
            
            if not decisions:
                return {'total_decisions': 0, 'patterns': {}}
            
            patterns = {}
            for decision in decisions:
                dec_type = decision.get('decision', 'unknown')
                patterns[dec_type] = patterns.get(dec_type, 0) + 1
            
            return {
                'total_decisions': len(decisions),
                'patterns': patterns,
                'latest_decision': decisions[0] if decisions else None,
                'decision_trend': self._analyze_decision_trend(decisions)
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get consent patterns: {e}")
            return {}
    
    def _analyze_decision_trend(self, decisions: List) -> str:
        """Analyze trend in consent decisions"""
        if len(decisions) < 3:
            return 'insufficient_data'
        
        recent = decisions[:5]
        grant_count = sum(1 for d in recent if d.get('decision') == 'grant')
        revoke_count = sum(1 for d in recent if d.get('decision') == 'revoke')
        
        if grant_count > revoke_count * 1.5:
            return 'increasingly_permissive'
        elif revoke_count > grant_count * 1.5:
            return 'increasingly_restrictive'
        else:
            return 'stable'
