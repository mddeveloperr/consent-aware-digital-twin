"""
Script to inspect and match emotion_history with consent_decisions
"""

import os
from pymongo import MongoClient
from dotenv import load_dotenv
from datetime import datetime, timedelta

load_dotenv()

mongo_uri = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
client = MongoClient(mongo_uri)
db = client['Digital_Twin']

print("\n" + "="*70)
print("EMOTION HISTORY vs CONSENT DECISIONS ANALYSIS")
print("="*70 + "\n")

# Get emotion_history
emotion_history = list(db.emotion_history.find({}))
print(f"📊 Total emotion_history records: {len(emotion_history)}")

if emotion_history:
    print("\n🔍 Sample emotion_history record:")
    sample = emotion_history[0]
    for key, value in sample.items():
        if key != '_id':
            print(f"  {key}: {value}")

# Get consent_decisions
consent_decisions = list(db.consent_decisions.find({}))
print(f"\n📊 Total consent_decisions records: {len(consent_decisions)}")

if consent_decisions:
    print("\n🔍 Sample consent_decision record:")
    sample = consent_decisions[0]
    for key, value in sample.items():
        if key != '_id':
            print(f"  {key}: {value}")

# Check timestamps
print("\n📅 Timestamp Analysis:")
print("\nEmotion History:")
if emotion_history:
    emotion_dates = []
    for e in emotion_history:
        if 'timestamp' in e:
            emotion_dates.append(e['timestamp'])
        elif 'detected_at' in e:
            emotion_dates.append(e['detected_at'])
    
    if emotion_dates:
        emotion_dates.sort()
        print(f"  Earliest: {emotion_dates[0]}")
        print(f"  Latest: {emotion_dates[-1]}")

print("\nConsent Decisions:")
if consent_decisions:
    decision_dates = [d['timestamp'] for d in consent_decisions if 'timestamp' in d]
    if decision_dates:
        decision_dates.sort()
        print(f"  Earliest: {decision_dates[0]}")
        print(f"  Latest: {decision_dates[-1]}")

# Find recent decisions (matching timeframe)
print("\n🔍 Finding decisions from recent testing...")
if emotion_dates:
    # Get decisions from last 7 days or after earliest emotion
    earliest_emotion = min(emotion_dates)
    recent_decisions = [d for d in consent_decisions if d.get('timestamp', datetime(2000,1,1)) >= earliest_emotion]
    print(f"  Decisions matching emotion timeframe: {len(recent_decisions)}")
    
    # Show emotion breakdown for recent decisions
    if recent_decisions:
        emotion_counts = {}
        for d in recent_decisions:
            emotion = d.get('emotional_context', 'unknown')
            emotion_counts[emotion] = emotion_counts.get(emotion, 0) + 1
        
        print("\n  Recent decisions by emotion:")
        for emotion, count in sorted(emotion_counts.items(), key=lambda x: x[1], reverse=True):
            print(f"    {emotion}: {count}")

print("\n" + "="*70)
print("\n💡 RECOMMENDATION:")
print("  Use only the most recent 52 decisions that match your emotion testing")
print("="*70)
