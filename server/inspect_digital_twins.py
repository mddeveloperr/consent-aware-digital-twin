"""
Script to inspect digital_twins structure for consent data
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
print("DIGITAL TWINS STRUCTURE INSPECTION")
print("="*70 + "\n")

# Get digital_twins
digital_twins = list(db.digital_twins.find({}))
print(f"📊 Total digital_twins records: {len(digital_twins)}")

if digital_twins:
    print("\n🔍 Sample digital_twin structure:")
    sample = digital_twins[0]
    for key, value in sample.items():
        if key != '_id':
            if isinstance(value, (list, dict)):
                print(f"  {key}: {type(value).__name__} (length: {len(value) if isinstance(value, list) else 'N/A'})")
            else:
                print(f"  {key}: {value}")
    
    # Check if there's consent data in digital_twins
    print("\n🔍 Checking for consent/emotion data in digital_twins...")
    
    for i, twin in enumerate(digital_twins):
        print(f"\n  Twin {i+1} (user: {twin.get('user_id', 'unknown')}):")
        
        # Look for emotion or consent related fields
        for key in twin.keys():
            if any(word in key.lower() for word in ['emotion', 'consent', 'decision', 'state']):
                value = twin[key]
                if isinstance(value, list):
                    print(f"    {key}: list with {len(value)} items")
                    if value and len(value) > 0:
                        print(f"      Sample item: {value[0]}")
                elif isinstance(value, dict):
                    print(f"    {key}: dict with keys: {list(value.keys())}")
                else:
                    print(f"    {key}: {value}")

print("\n" + "="*70)
