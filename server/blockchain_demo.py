#!/usr/bin/env python3
"""
Quick Demo: Real Blockchain Consent Transactions

This script demonstrates real Ethereum Sepolia blockchain transactions
for consent management in the Digital Twin system.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.ethereum_blockchain import get_blockchain_service

def demo_real_blockchain():
    """Demo real blockchain consent transactions"""
    print("🚀 Digital Twin Blockchain Demo")
    print("=" * 40)
    
    # Get blockchain service
    blockchain = get_blockchain_service()
    
    # Check connection
    status = blockchain.get_status()
    print(f"🔗 Network: {status['network']}")
    print(f"💰 Balance: {status.get('balance_eth', 'Unknown')} ETH")
    print(f"🌐 Explorer: {status['explorer_url']}")
    
    if not status['available']:
        print("❌ Blockchain not available - running in simulation mode")
        return
    
    print("\n📝 Creating real blockchain transaction...")
    
    # Create a consent transaction
    result = blockchain.log_consent_transaction(
        action="grant",
        user_id="demo_user",
        requester="AI_System",
        data_type="emotion_data",
        purpose="digital_twin_analysis"
    )
    
    if result.success:
        print(f"✅ Transaction successful!")
        print(f"🔗 Hash: {result.transaction_hash}")
        print(f"🌐 View: {result.etherscan_url}")
        
        if result.data and 'block_number' in result.data:
            print(f"📦 Block: {result.data['block_number']}")
            print(f"⛽ Gas: {result.data['gas_used']}")
    else:
        print(f"❌ Transaction failed: {result.error}")

if __name__ == "__main__":
    demo_real_blockchain()
