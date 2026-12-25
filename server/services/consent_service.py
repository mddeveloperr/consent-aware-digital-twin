"""
Consent Management Service for Digital Twin

This service handles:
- Consent requests and approvals
- Integration with blockchain logging
- Consent verification and validation
- GDPR compliance features

Author: Digital Twin System
Date: August 12, 2025
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

from .ethereum_blockchain import get_blockchain_service, ConsentTransaction, BlockchainResponse

# Setup logging
logger = logging.getLogger(__name__)

class ConsentStatus(Enum):
    """Consent status enumeration"""
    PENDING = "pending"
    GRANTED = "granted"
    DENIED = "denied"
    REVOKED = "revoked"
    EXPIRED = "expired"

class DataType(Enum):
    """Types of data that can be shared"""
    EMOTION_DATA = "emotion_data"
    LOGIN_DATA = "login_data"
    PROFILE_DATA = "profile_data"
    BIOMETRIC_DATA = "biometric_data"
    BEHAVIORAL_DATA = "behavioral_data"
    LOCATION_DATA = "location_data"

@dataclass
class ConsentRequest:
    """Represents a consent request"""
    request_id: str
    user_id: str
    requester: str  # Service/app requesting access
    data_type: str
    purpose: str
    duration: str  # e.g., "24h", "7d", "30d", "permanent"
    timestamp: str
    status: str = ConsentStatus.PENDING.value
    metadata: Optional[Dict] = None

@dataclass
class ConsentRecord:
    """Represents an active consent record"""
    consent_id: str
    user_id: str
    data_type: str
    granted_to: str
    granted_at: str
    expires_at: Optional[str]
    blockchain_tx_id: str
    status: str = ConsentStatus.GRANTED.value
    access_count: int = 0
    last_accessed: Optional[str] = None

class ConsentManager:
    """Manages consent requests, approvals, and blockchain logging"""
    
    def __init__(self):
        """Initialize consent manager"""
        self.blockchain_service = get_blockchain_service()
        self.active_consents: Dict[str, ConsentRecord] = {}
        self.consent_requests: Dict[str, ConsentRequest] = {}
        logger.info("Consent Manager initialized")
    
    def request_consent(self, user_id: str, requester: str, data_type: str, 
                       purpose: str, duration: str = "24h", 
                       metadata: Optional[Dict] = None) -> ConsentRequest:
        """Create a new consent request"""
        import uuid
        
        request_id = f"consent_req_{uuid.uuid4().hex[:12]}"
        
        consent_request = ConsentRequest(
            request_id=request_id,
            user_id=user_id,
            requester=requester,
            data_type=data_type,
            purpose=purpose,
            duration=duration,
            timestamp=datetime.now(timezone.utc).isoformat(),
            metadata=metadata or {}
        )
        
        self.consent_requests[request_id] = consent_request
        
        logger.info(f"Created consent request {request_id} for user {user_id}")
        return consent_request
    
    def grant_consent(self, request_id: str, user_decision: bool = True) -> Dict[str, Any]:
        """Grant or deny consent request"""
        if request_id not in self.consent_requests:
            return {
                'success': False,
                'error': 'Consent request not found'
            }
        
        request = self.consent_requests[request_id]
        
        if not user_decision:
            # User denied consent
            request.status = ConsentStatus.DENIED.value
            logger.info(f"Consent request {request_id} denied by user")
            return {
                'success': True,
                'status': 'denied',
                'message': 'Consent denied by user'
            }
        
        # User granted consent - log to blockchain
        expiry_time = self._calculate_expiry(request.duration)
        
        blockchain_response = self.blockchain_service.log_consent_given(
            user_id=request.user_id,
            data_type=request.data_type,
            shared_with=request.requester,
            expiry=expiry_time,
            metadata={
                'purpose': request.purpose,
                'request_id': request_id,
                'duration': request.duration
            }
        )
        
        if blockchain_response.success:
            # Create active consent record
            import uuid
            consent_id = f"consent_{uuid.uuid4().hex[:12]}"
            
            consent_record = ConsentRecord(
                consent_id=consent_id,
                user_id=request.user_id,
                data_type=request.data_type,
                granted_to=request.requester,
                granted_at=datetime.now(timezone.utc).isoformat(),
                expires_at=expiry_time,
                blockchain_tx_id=blockchain_response.tx_id,
                status=ConsentStatus.GRANTED.value
            )
            
            self.active_consents[consent_id] = consent_record
            request.status = ConsentStatus.GRANTED.value
            
            logger.info(f"Consent granted: {consent_id} (Blockchain TX: {blockchain_response.tx_id})")
            
            return {
                'success': True,
                'status': 'granted',
                'consent_id': consent_id,
                'blockchain_tx_id': blockchain_response.tx_id,
                'expires_at': expiry_time,
                'simulated': blockchain_response.simulated,
                'message': 'Consent granted'
            }
        else:
            logger.error(f"Failed to log consent to blockchain: {blockchain_response.error}")
            return {
                'success': False,
                'error': 'Failed to log consent to blockchain',
                'details': blockchain_response.error
            }
    
    def revoke_consent(self, consent_id: str, reason: str = "user_requested") -> Dict[str, Any]:
        """Revoke previously granted consent"""
        if consent_id not in self.active_consents:
            return {
                'success': False,
                'error': 'Consent record not found'
            }
        
        consent_record = self.active_consents[consent_id]
        
        # Log revocation to blockchain
        blockchain_response = self.blockchain_service.log_consent_revoked(
            user_id=consent_record.user_id,
            original_tx_id=consent_record.blockchain_tx_id,
            reason=reason
        )
        
        if blockchain_response.success:
            # Update consent status
            consent_record.status = ConsentStatus.REVOKED.value
            
            logger.info(f"Consent revoked: {consent_id} (Blockchain TX: {blockchain_response.tx_id})")
            
            return {
                'success': True,
                'status': 'revoked',
                'revocation_tx_id': blockchain_response.tx_id,
                'simulated': blockchain_response.simulated,
                'message': 'Consent revoked'
            }
        else:
            logger.error(f"Failed to log consent revocation: {blockchain_response.error}")
            return {
                'success': False,
                'error': 'Failed to log consent revocation',
                'details': blockchain_response.error
            }
    
    def verify_consent(self, user_id: str, data_type: str, requester: str) -> Dict[str, Any]:
        """Verify if valid consent exists for data access"""
        # Find active consent for this combination
        valid_consent = None
        
        for consent in self.active_consents.values():
            if (consent.user_id == user_id and 
                consent.data_type == data_type and 
                consent.granted_to == requester and 
                consent.status == ConsentStatus.GRANTED.value):
                
                # Check if not expired
                if consent.expires_at:
                    expiry = datetime.fromisoformat(consent.expires_at.replace('Z', '+00:00'))
                    if datetime.now(timezone.utc) > expiry:
                        consent.status = ConsentStatus.EXPIRED.value
                        continue
                
                valid_consent = consent
                break
        
        if valid_consent:
            # Log data access to blockchain
            blockchain_response = self.blockchain_service.log_data_access(
                user_id=user_id,
                data_type=data_type,
                accessed_by=requester,
                consent_tx_id=valid_consent.blockchain_tx_id
            )
            
            # Update access tracking
            valid_consent.access_count += 1
            valid_consent.last_accessed = datetime.now(timezone.utc).isoformat()
            
            return {
                'valid': True,
                'consent_id': valid_consent.consent_id,
                'granted_at': valid_consent.granted_at,
                'expires_at': valid_consent.expires_at,
                'access_count': valid_consent.access_count,
                'access_tx_id': blockchain_response.tx_id if blockchain_response.success else None
            }
        else:
            return {
                'valid': False,
                'reason': 'No valid consent found'
            }
    
    def get_user_consents(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all consent records for a user"""
        user_consents = []
        
        for consent in self.active_consents.values():
            if consent.user_id == user_id:
                consent_dict = asdict(consent)
                
                # Check expiry status
                if consent.expires_at:
                    expiry = datetime.fromisoformat(consent.expires_at.replace('Z', '+00:00'))
                    if datetime.now(timezone.utc) > expiry and consent.status == ConsentStatus.GRANTED.value:
                        consent.status = ConsentStatus.EXPIRED.value
                        consent_dict['status'] = ConsentStatus.EXPIRED.value
                
                user_consents.append(consent_dict)
        
        return user_consents
    
    def _calculate_expiry(self, duration: str) -> Optional[str]:
        """Calculate expiry time based on duration string"""
        if duration.lower() == 'permanent':
            return None
        
        now = datetime.now(timezone.utc)
        
        if duration.endswith('h'):
            hours = int(duration[:-1])
            expiry = now + timedelta(hours=hours)
        elif duration.endswith('d'):
            days = int(duration[:-1])
            expiry = now + timedelta(days=days)
        elif duration.endswith('m'):
            # Assuming 'm' means months (30 days)
            months = int(duration[:-1])
            expiry = now + timedelta(days=months * 30)
        else:
            # Default to 24 hours
            expiry = now + timedelta(hours=24)
        
        return expiry.isoformat()
    
    def cleanup_expired_consents(self):
        """Clean up expired consent records"""
        now = datetime.now(timezone.utc)
        expired_count = 0
        
        for consent in self.active_consents.values():
            if (consent.expires_at and 
                consent.status == ConsentStatus.GRANTED.value):
                
                expiry = datetime.fromisoformat(consent.expires_at.replace('Z', '+00:00'))
                if now > expiry:
                    consent.status = ConsentStatus.EXPIRED.value
                    expired_count += 1
        
        if expired_count > 0:
            logger.info(f"Marked {expired_count} consents as expired")

# Global consent manager instance
consent_manager = ConsentManager()

def get_consent_manager() -> ConsentManager:
    """Get the global consent manager instance"""
    return consent_manager
