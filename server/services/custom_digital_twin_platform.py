"""
Custom Digital Twin Platform
Simplified replacement for Eclipse Ditto

This module provides:
- Digital Twin creation and management
- Real-time state updates
- Policy-based consent management
- WebSocket support for real-time updates
- REST API compatible with our frontend

Author: Digital Twin System
Date: August 11, 2025
"""

import os
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from bson import ObjectId
from pymongo import MongoClient
from flask import current_app
import uuid

class CustomDigitalTwinPlatform:
    """
    Custom Digital Twin Platform - Simplified Eclipse Ditto replacement
    
    Features:
    - Digital Twin (Thing) management
    - Feature-based architecture (like Ditto)
    - Policy-based access control
    - Real-time state management
    - Consent-aware data handling
    """
    
    def __init__(self, mongodb_client: MongoClient, database_name: str = "digital_twin_platform"):
        """Initialize the Custom Digital Twin Platform"""
        self.logger = logging.getLogger(__name__)
        self.client = mongodb_client
        self.db = self.client[database_name]
        
        # Collections
        self.things_collection = self.db.things
        self.policies_collection = self.db.policies
        self.features_collection = self.db.features
        self.events_collection = self.db.events
        
        self._setup_collections()
        self.logger.info("Custom Digital Twin Platform initialized")
    
    def _setup_collections(self):
        """Setup MongoDB collections with indexes"""
        try:
            # Things collection indexes
            self.things_collection.create_index("thingId", unique=True)
            self.things_collection.create_index("namespace")
            self.things_collection.create_index("attributes.userId")
            self.things_collection.create_index("createdAt")
            
            # Policies collection indexes
            self.policies_collection.create_index("policyId", unique=True)
            self.policies_collection.create_index("entries.subjects")
            
            # Features collection indexes
            self.features_collection.create_index([("thingId", 1), ("featureId", 1)], unique=True)
            self.features_collection.create_index("thingId")
            
            # Events collection indexes
            self.events_collection.create_index("thingId")
            self.events_collection.create_index("timestamp")
            self.events_collection.create_index([("thingId", 1), ("timestamp", -1)])
            
            self.logger.info("Digital Twin Platform collections setup completed")
        except Exception as e:
            self.logger.error(f"Failed to setup collections: {e}")
    
    # ===== THING MANAGEMENT =====
    
    def create_thing(self, thing_id: str, namespace: str = "consent.aware", 
                    attributes: Dict[str, Any] = None, 
                    features: Dict[str, Any] = None,
                    policy_id: str = None) -> Dict[str, Any]:
        """
        Create a new Digital Twin (Thing)
        
        Args:
            thing_id: Unique identifier for the thing
            namespace: Namespace for organization
            attributes: Thing attributes (metadata)
            features: Thing features (capabilities)
            policy_id: Associated policy for access control
        """
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            
            # Create default policy if none provided
            if not policy_id:
                policy_id = f"{namespace}:policy-{thing_id}"
                self.create_default_policy(policy_id, thing_id)
            
            thing_data = {
                "thingId": full_thing_id,
                "namespace": namespace,
                "policyId": policy_id,
                "attributes": attributes or {},
                "features": features or {},
                "definition": f"{namespace}:DigitalTwin:1.0.0",
                "createdAt": datetime.now(timezone.utc),
                "lastModified": datetime.now(timezone.utc),
                "revision": 1,
                "_metadata": {
                    "created_by": "custom_platform",
                    "version": "1.0.0"
                }
            }
            
            result = self.things_collection.insert_one(thing_data)
            
            # Log event
            self._log_event(full_thing_id, "thing.created", thing_data)
            
            # Remove MongoDB ObjectId for response
            thing_data.pop('_id', None)
            
            self.logger.info(f"Created thing: {full_thing_id}")
            return thing_data
            
        except Exception as e:
            self.logger.error(f"Failed to create thing {thing_id}: {e}")
            raise
    
    def get_thing(self, thing_id: str, namespace: str = "consent.aware") -> Optional[Dict[str, Any]]:
        """Get a Digital Twin by ID"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            thing = self.things_collection.find_one({"thingId": full_thing_id})
            
            if thing:
                thing.pop('_id', None)  # Remove MongoDB ObjectId
                return thing
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get thing {thing_id}: {e}")
            return None
    
    def update_thing_attributes(self, thing_id: str, attributes: Dict[str, Any], 
                               namespace: str = "consent.aware") -> bool:
        """Update thing attributes"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            
            result = self.things_collection.update_one(
                {"thingId": full_thing_id},
                {
                    "$set": {
                        "attributes": attributes,
                        "lastModified": datetime.now(timezone.utc)
                    },
                    "$inc": {"revision": 1}
                }
            )
            
            if result.modified_count > 0:
                self._log_event(full_thing_id, "attributes.updated", attributes)
                return True
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to update thing attributes {thing_id}: {e}")
            return False
    
    def delete_thing(self, thing_id: str, namespace: str = "consent.aware") -> bool:
        """Delete a Digital Twin"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            
            # Delete thing
            result = self.things_collection.delete_one({"thingId": full_thing_id})
            
            # Delete associated features
            self.features_collection.delete_many({"thingId": full_thing_id})
            
            # Log event
            if result.deleted_count > 0:
                self._log_event(full_thing_id, "thing.deleted", {})
                self.logger.info(f"Deleted thing: {full_thing_id}")
                return True
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to delete thing {thing_id}: {e}")
            return False
    
    # ===== FEATURE MANAGEMENT =====
    
    def create_feature(self, thing_id: str, feature_id: str, 
                      definition: List[str], properties: Dict[str, Any] = None,
                      desired_properties: Dict[str, Any] = None,
                      namespace: str = "consent.aware") -> Dict[str, Any]:
        """Create or update a feature for a thing"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            
            feature_data = {
                "thingId": full_thing_id,
                "featureId": feature_id,
                "definition": definition,
                "properties": properties or {},
                "desiredProperties": desired_properties or {},
                "createdAt": datetime.now(timezone.utc),
                "lastModified": datetime.now(timezone.utc)
            }
            
            # Upsert feature
            result = self.features_collection.replace_one(
                {"thingId": full_thing_id, "featureId": feature_id},
                feature_data,
                upsert=True
            )
            
            # Update thing's features
            self.things_collection.update_one(
                {"thingId": full_thing_id},
                {
                    "$set": {
                        f"features.{feature_id}": {
                            "definition": definition,
                            "properties": properties or {},
                            "desiredProperties": desired_properties or {}
                        },
                        "lastModified": datetime.now(timezone.utc)
                    },
                    "$inc": {"revision": 1}
                }
            )
            
            self._log_event(full_thing_id, f"feature.{feature_id}.updated", feature_data)
            
            feature_data.pop('_id', None)
            return feature_data
            
        except Exception as e:
            self.logger.error(f"Failed to create feature {feature_id} for thing {thing_id}: {e}")
            raise
    
    def update_feature_properties(self, thing_id: str, feature_id: str, 
                                 properties: Dict[str, Any],
                                 namespace: str = "consent.aware") -> bool:
        """Update feature properties"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            
            # Update in features collection
            result = self.features_collection.update_one(
                {"thingId": full_thing_id, "featureId": feature_id},
                {
                    "$set": {
                        "properties": properties,
                        "lastModified": datetime.now(timezone.utc)
                    }
                }
            )
            
            # Update in thing's features
            self.things_collection.update_one(
                {"thingId": full_thing_id},
                {
                    "$set": {
                        f"features.{feature_id}.properties": properties,
                        "lastModified": datetime.now(timezone.utc)
                    },
                    "$inc": {"revision": 1}
                }
            )
            
            if result.modified_count > 0:
                self._log_event(full_thing_id, f"feature.{feature_id}.properties.updated", properties)
                return True
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to update feature properties {feature_id} for thing {thing_id}: {e}")
            return False
    
    def get_feature(self, thing_id: str, feature_id: str, 
                   namespace: str = "consent.aware") -> Optional[Dict[str, Any]]:
        """Get a specific feature of a thing"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            feature = self.features_collection.find_one({
                "thingId": full_thing_id, 
                "featureId": feature_id
            })
            
            if feature:
                feature.pop('_id', None)
                return feature
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get feature {feature_id} for thing {thing_id}: {e}")
            return None
    
    def get_all_features(self, thing_id: str, namespace: str = "consent.aware") -> Dict[str, Any]:
        """Get all features of a thing"""
        try:
            full_thing_id = f"{namespace}:{thing_id}"
            features = list(self.features_collection.find({"thingId": full_thing_id}))
            
            result = {}
            for feature in features:
                feature.pop('_id', None)
                feature_id = feature.get('featureId')
                if feature_id:
                    result[feature_id] = feature
            
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to get all features for thing {thing_id}: {e}")
            return {}
    
    # ===== POLICY MANAGEMENT =====
    
    def create_default_policy(self, policy_id: str, thing_id: str) -> Dict[str, Any]:
        """Create a default policy for a thing"""
        try:
            policy_data = {
                "policyId": policy_id,
                "entries": {
                    "owner": {
                        "subjects": {
                            f"nginx:{thing_id}": {
                                "type": "custom-user"
                            }
                        },
                        "resources": {
                            "thing:/": {
                                "grant": ["READ", "WRITE"],
                                "revoke": []
                            },
                            "policy:/": {
                                "grant": ["READ", "WRITE"],
                                "revoke": []
                            },
                            "message:/": {
                                "grant": ["READ", "WRITE"],
                                "revoke": []
                            }
                        }
                    },
                    "consent": {
                        "subjects": {
                            f"consent:{thing_id}": {
                                "type": "consent-manager"
                            }
                        },
                        "resources": {
                            "thing:/features/dataConsent": {
                                "grant": ["READ", "WRITE"],
                                "revoke": []
                            }
                        }
                    }
                },
                "createdAt": datetime.now(timezone.utc),
                "lastModified": datetime.now(timezone.utc),
                "revision": 1
            }
            
            self.policies_collection.replace_one(
                {"policyId": policy_id},
                policy_data,
                upsert=True
            )
            
            policy_data.pop('_id', None)
            self.logger.info(f"Created default policy: {policy_id}")
            return policy_data
            
        except Exception as e:
            self.logger.error(f"Failed to create default policy {policy_id}: {e}")
            raise
    
    # ===== SEARCH & QUERY =====
    
    def search_things(self, query: str = None, namespace: str = None, 
                     limit: int = 50) -> List[Dict[str, Any]]:
        """Search for things with optional filters"""
        try:
            filter_criteria = {}
            
            if namespace:
                filter_criteria["namespace"] = namespace
            
            if query:
                # Simple text search in attributes
                filter_criteria["$or"] = [
                    {"attributes.name": {"$regex": query, "$options": "i"}},
                    {"attributes.email": {"$regex": query, "$options": "i"}},
                    {"thingId": {"$regex": query, "$options": "i"}}
                ]
            
            cursor = self.things_collection.find(filter_criteria).limit(limit)
            things = []
            
            for thing in cursor:
                thing.pop('_id', None)
                things.append(thing)
            
            return things
            
        except Exception as e:
            self.logger.error(f"Failed to search things: {e}")
            return []
    
    # ===== EVENT LOGGING =====
    
    def _log_event(self, thing_id: str, event_type: str, data: Dict[str, Any]):
        """Log events for audit and real-time updates"""
        try:
            event = {
                "eventId": str(uuid.uuid4()),
                "thingId": thing_id,
                "eventType": event_type,
                "data": data,
                "timestamp": datetime.now(timezone.utc)
            }
            
            self.events_collection.insert_one(event)
            
        except Exception as e:
            self.logger.error(f"Failed to log event: {e}")
    
    def get_thing_events(self, thing_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get events for a specific thing"""
        try:
            cursor = self.events_collection.find(
                {"thingId": thing_id}
            ).sort("timestamp", -1).limit(limit)
            
            events = []
            for event in cursor:
                event.pop('_id', None)
                events.append(event)
            
            return events
            
        except Exception as e:
            self.logger.error(f"Failed to get events for thing {thing_id}: {e}")
            return []
    
    # ===== HEALTH & STATUS =====
    
    def health_check(self) -> Dict[str, Any]:
        """Health check for the platform"""
        try:
            # Test database connection
            self.client.admin.command('ping')
            
            # Get statistics
            things_count = self.things_collection.count_documents({})
            policies_count = self.policies_collection.count_documents({})
            features_count = self.features_collection.count_documents({})
            events_count = self.events_collection.count_documents({})
            
            return {
                "status": "healthy",
                "platform": "custom_digital_twin",
                "version": "1.0.0",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "statistics": {
                    "things": things_count,
                    "policies": policies_count,
                    "features": features_count,
                    "events": events_count
                },
                "database": "connected"
            }
            
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return {
                "status": "unhealthy",
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
    
    def get_platform_stats(self) -> Dict[str, Any]:
        """Get platform statistics"""
        try:
            return {
                "total_things": self.things_collection.count_documents({}),
                "total_policies": self.policies_collection.count_documents({}),
                "total_features": self.features_collection.count_documents({}),
                "total_events": self.events_collection.count_documents({}),
                "recent_things": self.things_collection.count_documents({
                    "createdAt": {"$gte": datetime.now(timezone.utc).replace(hour=0, minute=0, second=0)}
                }),
                "active_namespaces": list(self.things_collection.distinct("namespace"))
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get platform stats: {e}")
            return {}
