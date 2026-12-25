#!/usr/bin/env python3
"""
Enhanced Twin Data Synchronizer
==============================

Advanced synchronizer that compares twin database vs actual database with:
- Field-level mismatch detection (emotion, confidence, user_id, timestamp)
- Detailed mismatch highlighting
- Selective synchronization APIs
- Important field prioritization

Author: Digital Twin System
Date: August 14, 2025
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
import hashlib
import json
from bson import ObjectId

logger = logging.getLogger(__name__)

class MismatchSeverity(Enum):
    """Severity levels for mismatches"""
    CRITICAL = "critical"    # Core data missing/wrong
    HIGH = "high"           # Important fields differ
    MEDIUM = "medium"       # Secondary fields differ
    LOW = "low"            # Minor differences

class MismatchType(Enum):
    """Types of field mismatches"""
    MISSING_RECORD = "missing_record"
    EXTRA_RECORD = "extra_record"
    FIELD_MISMATCH = "field_mismatch"
    COUNT_MISMATCH = "count_mismatch"
    TIMESTAMP_DRIFT = "timestamp_drift"

@dataclass
class FieldMismatch:
    """Represents a specific field mismatch"""
    field_name: str
    actual_value: Any
    twin_value: Any
    severity: MismatchSeverity
    description: str

@dataclass
class RecordMismatch:
    """Represents a record-level mismatch"""
    record_id: str
    record_type: str  # 'emotion', 'user', 'consent'
    mismatch_type: MismatchType
    severity: MismatchSeverity
    field_mismatches: List[FieldMismatch]
    actual_record: Optional[Dict]
    twin_record: Optional[Dict]
    detected_at: str
    description: str

@dataclass
class SyncReport:
    """Comprehensive synchronization report"""
    user_id: str
    scan_timestamp: str
    total_actual_records: int
    total_twin_records: int
    emotions_compared: int
    mismatches_found: List[RecordMismatch]
    summary: Dict[str, Any]
    recommendations: List[str]

class EnhancedTwinSynchronizer:
    """
    Enhanced synchronizer for detailed twin vs actual database comparison
    """
    
    def __init__(self, mongodb_service, unified_db_manager=None):
        """Initialize enhanced synchronizer"""
        self.mongodb_service = mongodb_service
        self.unified_db_manager = unified_db_manager
        self.logger = logging.getLogger(__name__)
        
        # Important fields to compare (prioritized)
        self.critical_fields = ['user_id', 'emotion', 'confidence']
        self.important_fields = ['timestamp', 'detection_method', 'source']
        self.secondary_fields = ['session_id', 'processing_time', 'faces_detected', 'context']
        
        self.logger.info("Enhanced Twin Synchronizer initialized")
    
    def compare_user_data(self, user_id: str, limit: int = 50) -> SyncReport:
        """
        Comprehensive comparison of user data between actual and twin databases
        """
        try:
            scan_timestamp = datetime.now(timezone.utc).isoformat()
            
            # Get data from both databases
            actual_emotions = self.mongodb_service.get_emotions(user_id, limit) if self.mongodb_service else []
            twin_emotions = self.mongodb_service.get_twin_emotions(user_id, limit) if self.mongodb_service else []
            
            # Convert to comparable format
            actual_records = self._normalize_emotion_records(actual_emotions, 'actual')
            twin_records = self._normalize_emotion_records(twin_emotions, 'twin')
            
            # Perform detailed comparison
            mismatches = self._compare_emotion_records(user_id, actual_records, twin_records)
            
            # Generate summary
            summary = self._generate_summary(actual_records, twin_records, mismatches)
            recommendations = self._generate_recommendations(summary, mismatches)
            
            # Create comprehensive report
            report = SyncReport(
                user_id=user_id,
                scan_timestamp=scan_timestamp,
                total_actual_records=len(actual_records),
                total_twin_records=len(twin_records),
                emotions_compared=min(len(actual_records), len(twin_records)),
                mismatches_found=mismatches,
                summary=summary,
                recommendations=recommendations
            )
            
            self.logger.info(f"✅ Completed detailed comparison for user {user_id}: {len(mismatches)} mismatches found")
            return report
            
        except Exception as e:
            self.logger.error(f"❌ Failed to compare user data for {user_id}: {e}")
            raise
    
    def _normalize_emotion_records(self, records: List[Dict], source: str) -> List[Dict]:
        """Normalize emotion records for comparison"""
        normalized = []
        
        for record in records:
            # Create a normalized record with consistent fields
            normalized_record = {
                'id': str(record.get('_id', '')),
                'user_id': record.get('user_id', ''),
                'emotion': record.get('emotion', ''),
                'confidence': float(record.get('confidence', 0.0)),
                'timestamp': record.get('timestamp', ''),
                'detection_method': record.get('detection_method', ''),
                'source': record.get('source', ''),
                'session_id': record.get('session_id', ''),
                'processing_time': record.get('processing_time'),
                'faces_detected': record.get('faces_detected'),
                'raw_record': record,
                'record_source': source
            }
            normalized.append(normalized_record)
        
        return normalized
    
    def _compare_emotion_records(self, user_id: str, actual_records: List[Dict], twin_records: List[Dict]) -> List[RecordMismatch]:
        """Compare emotion records and detect mismatches"""
        mismatches = []
        
        # Create lookup dictionaries for faster comparison
        actual_by_emotion_time = {self._create_record_key(r): r for r in actual_records}
        twin_by_emotion_time = {self._create_record_key(r): r for r in twin_records}
        
        all_keys = set(actual_by_emotion_time.keys()) | set(twin_by_emotion_time.keys())
        
        for key in all_keys:
            actual_record = actual_by_emotion_time.get(key)
            twin_record = twin_by_emotion_time.get(key)
            
            if actual_record and not twin_record:
                # Missing from twin database
                mismatch = RecordMismatch(
                    record_id=key,
                    record_type='emotion',
                    mismatch_type=MismatchType.MISSING_RECORD,
                    severity=MismatchSeverity.HIGH,
                    field_mismatches=[],
                    actual_record=actual_record,
                    twin_record=None,
                    detected_at=datetime.now(timezone.utc).isoformat(),
                    description=f"Emotion record missing from twin database: {actual_record.get('emotion')} ({actual_record.get('confidence')})"
                )
                mismatches.append(mismatch)
                
            elif twin_record and not actual_record:
                # Extra in twin database
                mismatch = RecordMismatch(
                    record_id=key,
                    record_type='emotion',
                    mismatch_type=MismatchType.EXTRA_RECORD,
                    severity=MismatchSeverity.MEDIUM,
                    field_mismatches=[],
                    actual_record=None,
                    twin_record=twin_record,
                    detected_at=datetime.now(timezone.utc).isoformat(),
                    description=f"Extra emotion record in twin database: {twin_record.get('emotion')} ({twin_record.get('confidence')})"
                )
                mismatches.append(mismatch)
                
            elif actual_record and twin_record:
                # Compare field by field
                field_mismatches = self._compare_record_fields(actual_record, twin_record)
                
                if field_mismatches:
                    severity = self._calculate_mismatch_severity(field_mismatches)
                    
                    mismatch = RecordMismatch(
                        record_id=key,
                        record_type='emotion',
                        mismatch_type=MismatchType.FIELD_MISMATCH,
                        severity=severity,
                        field_mismatches=field_mismatches,
                        actual_record=actual_record,
                        twin_record=twin_record,
                        detected_at=datetime.now(timezone.utc).isoformat(),
                        description=f"Field differences in emotion record: {len(field_mismatches)} fields differ"
                    )
                    mismatches.append(mismatch)
        
        return mismatches
    
    def _create_record_key(self, record: Dict) -> str:
        """Create a unique key for record matching"""
        # Use emotion + rounded timestamp for matching
        emotion = record.get('emotion', '')
        timestamp = record.get('timestamp', '')
        confidence = record.get('confidence', 0.0)
        
        # Round confidence to 2 decimal places for comparison
        confidence_rounded = round(float(confidence), 2)
        
        # Handle datetime objects properly
        if timestamp:
            if isinstance(timestamp, datetime):
                timestamp_str = timestamp.isoformat()[:19]  # Convert datetime to string and trim
            else:
                timestamp_str = str(timestamp)[:19]  # Convert to string and trim microseconds
        else:
            timestamp_str = ''
        
        return f"{emotion}_{confidence_rounded}_{timestamp_str}"
    
    def _compare_record_fields(self, actual: Dict, twin: Dict) -> List[FieldMismatch]:
        """Compare individual fields between records"""
        field_mismatches = []
        
        # Check critical fields first
        for field in self.critical_fields:
            actual_val = actual.get(field)
            twin_val = twin.get(field)
            
            if self._values_differ(actual_val, twin_val, field):
                mismatch = FieldMismatch(
                    field_name=field,
                    actual_value=actual_val,
                    twin_value=twin_val,
                    severity=MismatchSeverity.CRITICAL,
                    description=f"Critical field '{field}' differs: actual='{actual_val}' vs twin='{twin_val}'"
                )
                field_mismatches.append(mismatch)
        
        # Check important fields
        for field in self.important_fields:
            actual_val = actual.get(field)
            twin_val = twin.get(field)
            
            if self._values_differ(actual_val, twin_val, field):
                mismatch = FieldMismatch(
                    field_name=field,
                    actual_value=actual_val,
                    twin_value=twin_val,
                    severity=MismatchSeverity.HIGH,
                    description=f"Important field '{field}' differs: actual='{actual_val}' vs twin='{twin_val}'"
                )
                field_mismatches.append(mismatch)
        
        # Check secondary fields
        for field in self.secondary_fields:
            actual_val = actual.get(field)
            twin_val = twin.get(field)
            
            if self._values_differ(actual_val, twin_val, field):
                mismatch = FieldMismatch(
                    field_name=field,
                    actual_value=actual_val,
                    twin_value=twin_val,
                    severity=MismatchSeverity.LOW,
                    description=f"Secondary field '{field}' differs: actual='{actual_val}' vs twin='{twin_val}'"
                )
                field_mismatches.append(mismatch)
        
        return field_mismatches
    
    def _values_differ(self, val1: Any, val2: Any, field: str) -> bool:
        """Check if two values differ, with field-specific logic"""
        if field == 'confidence':
            # For confidence, check if difference is > 0.01
            try:
                return abs(float(val1 or 0) - float(val2 or 0)) > 0.01
            except (ValueError, TypeError):
                return str(val1) != str(val2)
        elif field == 'timestamp':
            # For timestamps, ignore microsecond differences
            if val1 and val2:
                try:
                    # Handle datetime objects
                    if isinstance(val1, datetime):
                        ts1 = val1.isoformat()[:19]
                    else:
                        ts1 = str(val1)[:19]
                    
                    if isinstance(val2, datetime):
                        ts2 = val2.isoformat()[:19]
                    else:
                        ts2 = str(val2)[:19]
                    
                    return ts1 != ts2
                except:
                    return str(val1) != str(val2)
            return val1 != val2
        else:
            # Standard comparison
            return val1 != val2
    
    def _calculate_mismatch_severity(self, field_mismatches: List[FieldMismatch]) -> MismatchSeverity:
        """Calculate overall severity based on field mismatches"""
        if any(fm.severity == MismatchSeverity.CRITICAL for fm in field_mismatches):
            return MismatchSeverity.CRITICAL
        elif any(fm.severity == MismatchSeverity.HIGH for fm in field_mismatches):
            return MismatchSeverity.HIGH
        elif any(fm.severity == MismatchSeverity.MEDIUM for fm in field_mismatches):
            return MismatchSeverity.MEDIUM
        else:
            return MismatchSeverity.LOW
    
    def _generate_summary(self, actual_records: List[Dict], twin_records: List[Dict], mismatches: List[RecordMismatch]) -> Dict[str, Any]:
        """Generate summary statistics"""
        critical_mismatches = [m for m in mismatches if m.severity == MismatchSeverity.CRITICAL]
        high_mismatches = [m for m in mismatches if m.severity == MismatchSeverity.HIGH]
        
        return {
            'total_actual_records': len(actual_records),
            'total_twin_records': len(twin_records),
            'total_mismatches': len(mismatches),
            'critical_mismatches': len(critical_mismatches),
            'high_mismatches': len(high_mismatches),
            'records_match': len(mismatches) == 0,
            'count_difference': len(actual_records) - len(twin_records),
            'sync_needed': len(mismatches) > 0,
            'data_integrity_score': max(0, 100 - (len(mismatches) * 10))  # Simple scoring
        }
    
    def _generate_recommendations(self, summary: Dict, mismatches: List[RecordMismatch]) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        if summary['records_match']:
            recommendations.append("✅ All records are synchronized. No action needed.")
        else:
            if summary['critical_mismatches'] > 0:
                recommendations.append(f"🚨 URGENT: {summary['critical_mismatches']} critical mismatches found. Immediate sync required.")
            
            if summary['count_difference'] > 0:
                recommendations.append(f"📊 {summary['count_difference']} more records in actual database. Sync twin database.")
            elif summary['count_difference'] < 0:
                recommendations.append(f"📊 {abs(summary['count_difference'])} more records in twin database. Review for extra data.")
            
            if summary['high_mismatches'] > 0:
                recommendations.append(f"⚠️ {summary['high_mismatches']} high-priority field mismatches. Update twin database fields.")
            
            recommendations.append("🔄 Use sync API to resolve mismatches automatically.")
        
        return recommendations
    
    def sync_twin_to_actual(self, user_id: str, mismatch_types: List[str] = None) -> Dict[str, Any]:
        """
        Sync twin database to match actual database
        
        IMPORTANT: This syncs TWIN → ACTUAL direction (twin becomes copy of actual)
        - Only modifies TWIN database
        - Never modifies ACTUAL database
        - Actual database is the source of truth
        """
        try:
            # Get current comparison
            report = self.compare_user_data(user_id)
            
            sync_results = {
                'user_id': user_id,
                'sync_timestamp': datetime.now(timezone.utc).isoformat(),
                'records_synced': 0,
                'records_updated': 0,
                'records_deleted': 0,
                'errors': [],
                'success': False
            }
            
            # Filter mismatches to sync
            mismatches_to_sync = report.mismatches_found
            if mismatch_types:
                mismatches_to_sync = [m for m in mismatches_to_sync if m.mismatch_type.value in mismatch_types]
            
            for mismatch in mismatches_to_sync:
                try:
                    if mismatch.mismatch_type == MismatchType.MISSING_RECORD:
                        # Add missing record to twin database
                        if mismatch.actual_record:
                            success = self._add_record_to_twin(user_id, mismatch.actual_record)
                            if success:
                                sync_results['records_synced'] += 1
                            else:
                                sync_results['errors'].append(f"Failed to add record: {mismatch.record_id}")
                    
                    elif mismatch.mismatch_type == MismatchType.FIELD_MISMATCH:
                        # Update fields in twin database
                        success = self._update_twin_record_fields(user_id, mismatch)
                        if success:
                            sync_results['records_updated'] += 1
                        else:
                            sync_results['errors'].append(f"Failed to update record: {mismatch.record_id}")
                    
                    elif mismatch.mismatch_type == MismatchType.EXTRA_RECORD:
                        # Remove extra record from twin database - now included by default
                        # Only skip if explicitly excluded
                        should_remove = True
                        if mismatch_types and 'extra_record' not in mismatch_types:
                            should_remove = False
                        
                        if should_remove:
                            success = self._remove_record_from_twin(user_id, mismatch.twin_record)
                            if success:
                                sync_results['records_deleted'] += 1
                                self.logger.info(f"✅ Removed extra twin record: {mismatch.record_id}")
                            else:
                                sync_results['errors'].append(f"Failed to remove record: {mismatch.record_id}")
                                
                except Exception as e:
                    sync_results['errors'].append(f"Error syncing {mismatch.record_id}: {str(e)}")
            
            sync_results['success'] = len(sync_results['errors']) == 0
            
            self.logger.info(f"✅ Sync completed for user {user_id}: {sync_results['records_synced']} synced, {sync_results['records_updated']} updated")
            return sync_results
            
        except Exception as e:
            self.logger.error(f"❌ Failed to sync twin to actual for {user_id}: {e}")
            raise
    
    def _add_record_to_twin(self, user_id: str, actual_record: Dict) -> bool:
        """Add a record to twin database"""
        try:
            # Extract emotion data from actual record - preserve ALL original values
            emotion_data = {
                'emotion': actual_record.get('emotion'),
                'confidence': actual_record.get('confidence'),
                'timestamp': actual_record.get('timestamp'),
                'detection_method': actual_record.get('detection_method'),
                'source': actual_record.get('source'),  # Preserve original source value
                'session_id': actual_record.get('session_id'),
                'processing_time': actual_record.get('processing_time'),
                'faces_detected': actual_record.get('faces_detected'),
                'context': actual_record.get('context')  # Also preserve context
            }
            
            # Add ONLY to twin database (not actual database to avoid duplicates)
            # We're syncing twin to match actual, so we shouldn't modify actual database
            if self.mongodb_service:
                return self.mongodb_service.add_twin_emotion(user_id, emotion_data)
            else:
                self.logger.error("MongoDB service not available for twin-only addition")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to add record to twin: {e}")
            return False
    
    def _update_twin_record_fields(self, user_id: str, mismatch: RecordMismatch) -> bool:
        """Update twin record by: 1) Add corrected record, 2) Remove old record"""
        try:
            if not mismatch.actual_record or not mismatch.twin_record:
                return False
            
            self.logger.info(f"🔄 Updating twin record: {mismatch.record_id}")
            self.logger.info(f"   From: {mismatch.twin_record.get('emotion')} → To: {mismatch.actual_record.get('emotion')}")
            
            # Step 1: Add the corrected record from actual database FIRST
            success_add = self._add_record_to_twin(user_id, mismatch.actual_record)
            
            if not success_add:
                self.logger.error(f"❌ Failed to add corrected record: {mismatch.record_id}")
                return False
            
            self.logger.info(f"✅ Added corrected record to twin database")
            
            # Step 2: Remove the old twin record AFTER successful addition
            success_delete = self._remove_twin_record_by_id(user_id, mismatch.twin_record)
            
            if success_delete:
                self.logger.info(f"✅ Successfully updated twin record: {mismatch.record_id}")
                return True
            else:
                self.logger.error(f"❌ Added new record but failed to remove old record: {mismatch.record_id}")
                self.logger.error(f"❌ This may create temporary duplicates - manual cleanup may be needed")
                return False  # Return false because we have duplicates
                
        except Exception as e:
            self.logger.error(f"Failed to update twin record: {e}")
            return False
    
    def _remove_record_from_twin(self, user_id: str, twin_record: Dict) -> bool:
        """Remove a record from twin database"""
        return self._remove_twin_record_by_id(user_id, twin_record)
    
    def _remove_twin_record_by_id(self, user_id: str, twin_record: Dict) -> bool:
        """Remove a specific twin record by matching key fields (not _id)"""
        try:
            if not twin_record or not self.mongodb_service:
                return False
            
            # Use MongoDB service to delete from twin emotions collection
            collection = self.mongodb_service.twin_emotions_collection
            
            # Always use query-based deletion for reliable matching
            timestamp = twin_record.get('timestamp')
            emotion = twin_record.get('emotion')
            confidence = twin_record.get('confidence')
            
            if not timestamp or not emotion:
                self.logger.warning(f"Missing timestamp or emotion for deletion")
                return False
            
            # Build precise query to match the exact record
            # Use ALL available fields to ensure exact match
            query = {
                "user_id": user_id,
                "emotion": emotion,
                "timestamp": timestamp
            }
            
            # Add confidence for extra precision
            if confidence is not None:
                query["confidence"] = confidence
            
            # Add more fields to ensure we delete the EXACT record
            twin_id = twin_record.get('twin_id')
            if twin_id:
                query["twin_id"] = twin_id
                
            # Add detection method for more precision
            detection_method = twin_record.get('detection_method')
            if detection_method:
                query["detection_method"] = detection_method
            
            self.logger.info(f"🗑️ Attempting to delete twin record: {emotion} at {timestamp}")
            result = collection.delete_one(query)
            
            if result.deleted_count > 0:
                self.logger.info(f"✅ Successfully removed twin record: {emotion} at {timestamp}")
                return True
            else:
                self.logger.warning(f"❌ Twin record not found for deletion: {emotion} at {timestamp}")
                
                # Debug: Show what records exist
                existing = list(collection.find({"user_id": user_id}, {"emotion": 1, "timestamp": 1, "confidence": 1}))
                self.logger.warning(f"Existing twin records: {existing}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to remove twin record: {e}")
            return False
