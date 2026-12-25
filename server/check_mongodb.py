"""
Quick script to check MongoDB database and collections
"""

import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

mongo_uri = os.getenv('MONGODB_URI', 'mongodb://localhost:27017/')
client = MongoClient(mongo_uri)

print("\n" + "="*70)
print("MONGODB DATABASE INSPECTION")
print("="*70 + "\n")

# List all databases
print("📚 Available Databases:")
for db_name in client.list_database_names():
    print(f"  - {db_name}")

print("\n")

# Check common database names
for db_name in ['digital_twin_db', 'Digital_Twin', 'digitaltwin', 'test']:
    try:
        db = client[db_name]
        collections = db.list_collection_names()
        if collections:
            print(f"📁 Database: '{db_name}'")
            print(f"   Collections: {collections}")
            
            # Check for consent-related collections
            for collection_name in collections:
                if 'consent' in collection_name.lower():
                    count = db[collection_name].count_documents({})
                    print(f"   ✅ {collection_name}: {count} documents")
                    
                    # Show sample document
                    if count > 0:
                        sample = db[collection_name].find_one()
                        print(f"      Sample fields: {list(sample.keys())}")
            print()
    except Exception as e:
        print(f"Error accessing {db_name}: {e}")

print("="*70)
