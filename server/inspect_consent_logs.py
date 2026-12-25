"""
Quick script to inspect consent_logs structure
"""

import os
from pymongo import MongoClient
from dotenv import load_dotenv
import json

load_dotenv()

mongo_uri = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
client = MongoClient(mongo_uri)
db = client['Digital_Twin']

print("\n" + "="*70)
print("CONSENT LOGS INSPECTION")
print("="*70 + "\n")

consent_logs = list(db.consent_logs.find({}))
print(f"📊 Total consent logs: {len(consent_logs)}")

if consent_logs:
    print("\n🔍 Sample consent log structure:")
    sample = consent_logs[0]
    for key, value in sample.items():
        if key != '_id':
            print(f"  {key}: {value} (type: {type(value).__name__})")
    
    print("\n📋 All unique values for key fields:")
    
    # Check status values
    statuses = set()
    emotions = set()
    confidences = []
    
    for log in consent_logs:
        status = log.get('status', 'N/A')
        statuses.add(status)
        
        emotion = log.get('emotional_context', 'N/A')
        emotions.add(emotion)
        
        conf = log.get('decision_confidence', 0)
        confidences.append(conf)
    
    print(f"\n  Status values: {statuses}")
    print(f"  Emotions: {sorted(emotions)}")
    print(f"  Confidence range: {min(confidences):.3f} - {max(confidences):.3f}")
    
    # Show breakdown
    print("\n📊 Status breakdown:")
    status_count = {}
    for log in consent_logs:
        status = log.get('status', 'unknown')
        status_count[status] = status_count.get(status, 0) + 1
    
    for status, count in status_count.items():
        print(f"  {status}: {count}")
    
    print("\n📊 Emotion breakdown:")
    emotion_count = {}
    for log in consent_logs:
        emotion = log.get('emotional_context', 'unknown')
        emotion_count[emotion] = emotion_count.get(emotion, 0) + 1
    
    for emotion, count in sorted(emotion_count.items(), key=lambda x: x[1], reverse=True):
        print(f"  {emotion}: {count}")

print("\n" + "="*70)
