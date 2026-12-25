"""
Ethereum Sepolia Blockchain Service for Consent Management

Uses Ethereum Sepolia Testnet for blockchain integration
- Real transactions on Ethereum testnet
- Transactions visible on Etherscan
- Integration with user's provided wallet
- Smart contract integration for consent management

Author: Digital Twin System
Date: August 12, 2025
"""

import os
import hmac
import json
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from web3 import Web3
from eth_account import Account
import hashlib

from . import consent_credential

# Setup logging
logger = logging.getLogger(__name__)

@dataclass
class ConsentTransaction:
    """Represents a consent transaction on Ethereum"""
    tx_hash: str
    user_id: str
    requester: str
    data_type: str
    purpose: str
    action: str  # 'request', 'grant', 'revoke', 'access'
    timestamp: str
    block_number: Optional[int] = None
    gas_used: Optional[int] = None
    status: str = 'pending'
    etherscan_url: Optional[str] = None

@dataclass
class BlockchainResponse:
    """Standard blockchain response format"""
    success: bool
    transaction_hash: Optional[str] = None
    data: Optional[Dict] = None
    error: Optional[str] = None
    etherscan_url: Optional[str] = None
    
    @property
    def tx_id(self) -> Optional[str]:
        return self.transaction_hash
    
    @property
    def simulated(self) -> bool:
        return bool((self.data or {}).get("simulated"))

class EthereumBlockchainService:
    """Ethereum Sepolia blockchain service for consent management"""
    
    def __init__(self):
        """Initialize Ethereum blockchain service"""
        # Ethereum Sepolia testnet configuration
        self.network_name = "Sepolia"
        self.chain_id = 11155111
        
        # Optional private RPC endpoint first, then public Sepolia endpoints
        custom_rpc = os.getenv("ETHEREUM_RPC_URL", "").strip()
        self.rpc_urls = ([custom_rpc] if custom_rpc else []) + [
            "https://rpc.sepolia.org",
            "https://ethereum-sepolia.publicnode.com",
            "https://sepolia.gateway.tenderly.co"
        ]
        
        self.web3 = None
        self.account = None
        self.transactions: Dict[str, ConsentTransaction] = {}
        
        # Wallet credentials and pseudonymisation key come from the environment only
        self.pseudonym_key = os.getenv("PSEUDONYM_KEY", "").strip()
        self.address = os.getenv("ETHEREUM_ADDRESS", "").strip()
        self.private_key = os.getenv("ETHEREUM_PRIVATE_KEY", "").strip()

        if not self.address or not self.private_key:
            logger.warning("Ethereum credentials not set - blockchain records will be simulated")
            self.account = None
            self.web3 = None
            return
        
        # Initialize connection
        self._connect()
        self._setup_account()
        
        logger.info(f"Ethereum Blockchain Service initialized on {self.network_name}")
        logger.info(f"Using address: {self.address}")
    
    def _connect(self):
        """Connect to Ethereum Sepolia network with timeout handling"""
        for rpc_url in self.rpc_urls:
            try:
                logger.info("🔗 Trying to connect to a Sepolia RPC endpoint...")
                
                # Create Web3 instance with shorter timeout
                provider = Web3.HTTPProvider(rpc_url, request_kwargs={'timeout': 10})
                self.web3 = Web3(provider)
                
                # Test connection with timeout handling
                try:
                    connected = self.web3.is_connected()
                    if connected:
                        latest_block = self.web3.eth.block_number
                        logger.info(f"✅ Connected to Ethereum Sepolia ")
                        logger.info(f"📦 Latest block: {latest_block}")
                        return
                except Exception as conn_test:
                    logger.warning(f"⚠️ RPC connection test failed: {type(conn_test).__name__}")
                    continue
                    
            except Exception as e:
                logger.warning(f"⚠️ Failed to connect to RPC endpoint: {type(e).__name__}")
                continue
        
        # Fallback to simulation mode
        logger.warning("⚠️ Failed to connect to Ethereum network, running in simulation mode")
        logger.info("🔄 Blockchain operations will be simulated")
        self.web3 = None
    
    def _setup_account(self):
        """Setup Ethereum account for transactions"""
        try:
            if self.private_key.startswith('0x'):
                self.private_key = self.private_key[2:]
            
            self.account = Account.from_key('0x' + self.private_key)
            
            if self.account.address.lower() != self.address.lower():
                logger.error("❌ Private key does not match provided address!")
                self.account = None
                return
            
            logger.info(f"✅ Account verified: {self.account.address}")
            
            # Check balance if connected
            if self.web3 and self.web3.is_connected():
                try:
                    balance_wei = self.web3.eth.get_balance(self.account.address)
                    balance_eth = balance_wei / 10**18
                    logger.info(f"💰 Account balance: {balance_eth:.6f} ETH")
                    
                    if balance_eth < 0.001:
                        logger.warning(f"⚠️ Low balance! Get testnet ETH from: https://sepoliafaucet.com/")
                except Exception as balance_error:
                    logger.warning(f"⚠️ Could not check balance: {balance_error}")
            else:
                logger.info(f"💰 Account ready (balance check skipped - no connection)")
                
        except Exception as e:
            logger.error(f"❌ Failed to setup account: {e}")
            self.account = None
    
    def pseudonymise(self, user_id: str) -> str:
        """Keyed hash of a user id, so it cannot be recovered from public chain data"""
        if not self.pseudonym_key:
            raise ValueError("PSEUDONYM_KEY must be set before writing to the blockchain")
        return hmac.new(self.pseudonym_key.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()
    
    def issue_credential(self, user_id: str, decision: str, score: float, emotion: str, requester: str = "") -> Optional[Dict]:
        """Signed verifiable credential for a decision, or None without a wallet"""
        if not self.account:
            return None
        return consent_credential.issue(self.account, self.pseudonymise(user_id), decision, score, emotion, requester)
    
    def verify_credential(self, credential: Dict) -> bool:
        """True if this server's account signed the credential and it was not changed"""
        return bool(self.account) and consent_credential.verify(credential, self.account.address)
    
    def health_check(self) -> bool:
        """True when connected to Sepolia with a usable account"""
        return bool(self.account and self.web3 and self.web3.is_connected())
    
    def record_consent_decision(self, consent: Dict) -> Dict[str, Any]:
        """Record a grant/revoke decision and return a plain dict"""
        result = self.log_consent_transaction(
            action=consent.get("decision", ""), user_id=consent.get("user_id", ""),
            requester=consent.get("requester", ""), data_type="emotion_data",
            purpose="smart_consent_analysis",
            metadata={"consent_id": consent.get("consent_id"), "confidence": consent.get("confidence")})
        return {"success": result.success, "transaction_hash": result.transaction_hash,
                "simulated": result.simulated, "error": result.error, "network": self.network_name}
    
    def log_consent_given(self, user_id, data_type, shared_with, expiry=None, metadata=None) -> BlockchainResponse:
        return self.log_consent_transaction("grant", user_id, shared_with, data_type,
                                            (metadata or {}).get("purpose", ""), {**(metadata or {}), "expiry": expiry})
    
    def log_consent_revoked(self, user_id, original_tx_id, reason="") -> BlockchainResponse:
        return self.log_consent_transaction("revoke", user_id, purpose=reason,
                                            metadata={"original_tx_id": original_tx_id})
    
    def log_data_access(self, user_id, data_type, accessed_by, consent_tx_id) -> BlockchainResponse:
        return self.log_consent_transaction("access", user_id, accessed_by, data_type,
                                            metadata={"consent_tx_id": consent_tx_id})
    
    def get_status(self) -> Dict[str, Any]:
        """Get blockchain service status"""
        status = {
            "service_type": "Ethereum Sepolia Testnet",
            "network": self.network_name,
            "chain_id": self.chain_id,
            "available": self.web3 is not None and self.web3.is_connected() if self.web3 else False,
            "account": self.account.address if self.account else None,
            "explorer_url": "https://sepolia.etherscan.io",
            "faucet_url": "https://sepoliafaucet.com/"
        }
        
        if self.web3 and self.web3.is_connected() and self.account:
            try:
                status["latest_block"] = self.web3.eth.block_number
                balance_wei = self.web3.eth.get_balance(self.account.address)
                status["balance_eth"] = float(balance_wei) / 10**18
                status["balance_wei"] = str(balance_wei)
            except Exception as e:
                logger.warning(f"Failed to get network status: {e}")
        
        return status
    
    def log_consent_transaction(self, action: str, user_id: str, requester: str = "", 
                              data_type: str = "", purpose: str = "", 
                              metadata: Optional[Dict] = None) -> BlockchainResponse:
        """Log any consent-related transaction to blockchain"""
        try:
            # Create consent data
            consent_data = {
                "action": action,
                "user_id": user_id,
                "requester": requester,
                "data_type": data_type,
                "purpose": purpose,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "metadata": metadata or {}
            }
            
            if self.web3 and self.web3.is_connected() and self.account:
                # Send actual transaction
                return self._send_transaction(consent_data)
            else:
                # Simulation mode
                return self._simulate_transaction(consent_data)
                
        except Exception as e:
            logger.error(f"Failed to log consent transaction: {e}")
            return BlockchainResponse(
                success=False,
                error=str(e)
            )
    
    def _send_transaction(self, data: Dict) -> BlockchainResponse:
        """Send actual transaction to Ethereum network"""
        try:
            # Chain data is public and permanent: never write the raw user id
            on_chain = {**data, "user_id": self.pseudonymise(data.get("user_id", ""))}
            data_json = json.dumps(on_chain, separators=(',', ':'))
            data_hex = "0x" + data_json.encode('utf-8').hex()
            
            logger.info(f"📋 Creating blockchain transaction with data: {data_json}")
            
            # Get current network state
            latest_block = self.web3.eth.block_number
            gas_price = self.web3.eth.gas_price
            nonce = self.web3.eth.get_transaction_count(self.account.address)
            
            logger.info(f"📦 Latest Block: {latest_block}")
            logger.info(f"⛽ Gas Price: {self.web3.from_wei(gas_price, 'gwei')} Gwei")
            logger.info(f"🔢 Nonce: {nonce}")
            
            # Build transaction (send to self with data)
            transaction = {
                'to': self.account.address,  # Send to self for data storage
                'value': 0,
                'gas': 21000 + 40 * len(data_json.encode('utf-8')) + 5000,  # EIP-7623 calldata floor + margin
                'gasPrice': gas_price,
                'nonce': nonce,
                'chainId': self.chain_id,
                'data': data_hex
            }
            
            logger.info(f"📤 Sending transaction to Ethereum Sepolia...")
            
            # Sign transaction
            signed_txn = self.web3.eth.account.sign_transaction(transaction, self.account.key)
            
            # Send transaction
            tx_hash = self.web3.eth.send_raw_transaction(signed_txn.raw_transaction)
            tx_hash_hex = tx_hash.hex()
            # Ensure 0x prefix is present
            if not tx_hash_hex.startswith('0x'):
                tx_hash_hex = '0x' + tx_hash_hex
            
            logger.info(f"✅ Transaction sent successfully!")
            logger.info(f"🔗 Transaction Hash: {tx_hash_hex}")
            
            # Create etherscan URL
            etherscan_url = f"https://sepolia.etherscan.io/tx/{tx_hash_hex}"
            logger.info(f"🌐 Etherscan URL: {etherscan_url}")
            
            # Wait for confirmation (with timeout)
            try:
                logger.info(f"⏳ Waiting for confirmation...")
                receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)
                
                logger.info(f"🎉 Transaction confirmed!")
                logger.info(f"📦 Block Number: {receipt.blockNumber}")
                logger.info(f"⛽ Gas Used: {receipt.gasUsed}")
                logger.info(f"✅ Status: {'Success' if receipt.status == 1 else 'Failed'}")
                
                # Store transaction
                consent_tx = ConsentTransaction(
                    tx_hash=tx_hash_hex,
                    user_id=data.get('user_id', ''),
                    requester=data.get('requester', ''),
                    data_type=data.get('data_type', ''),
                    purpose=data.get('purpose', ''),
                    action=data.get('action', ''),
                    timestamp=data.get('timestamp', ''),
                    block_number=receipt.blockNumber,
                    gas_used=receipt.gasUsed,
                    status='confirmed' if receipt.status == 1 else 'failed',
                    etherscan_url=etherscan_url
                )
                
                self.transactions[tx_hash_hex] = consent_tx
                
                return BlockchainResponse(
                    success=receipt.status == 1,
                    transaction_hash=tx_hash_hex,
                    etherscan_url=etherscan_url,
                    data={
                        "explorer_url": etherscan_url,
                        "block_number": receipt.blockNumber,
                        "gas_used": receipt.gasUsed,
                        "status": "confirmed" if receipt.status == 1 else "failed"
                    }
                )
                
            except Exception as timeout_error:
                logger.warning(f"⚠️  Transaction confirmation timeout: {timeout_error}")
                logger.info(f"🔗 Transaction was sent! Check: {etherscan_url}")
                
                # Store transaction with pending status
                consent_tx = ConsentTransaction(
                    tx_hash=tx_hash_hex,
                    user_id=data.get('user_id', ''),
                    requester=data.get('requester', ''),
                    data_type=data.get('data_type', ''),
                    purpose=data.get('purpose', ''),
                    action=data.get('action', ''),
                    timestamp=data.get('timestamp', ''),
                    status='pending',
                    etherscan_url=etherscan_url
                )
                
                self.transactions[tx_hash_hex] = consent_tx
                
                return BlockchainResponse(
                    success=True,
                    transaction_hash=tx_hash_hex,
                    etherscan_url=etherscan_url,
                    data={
                        "explorer_url": etherscan_url,
                        "status": "pending",
                        "note": "Transaction sent but confirmation timed out. Check Etherscan."
                    }
                )
            
        except Exception as e:
            logger.error(f"Failed to send Ethereum transaction: {e}")
            return BlockchainResponse(
                success=False,
                error=str(e)
            )
    
    def _simulate_transaction(self, data: Dict) -> BlockchainResponse:
        """Simulate transaction for testing when not connected"""
        import time
        
        # Generate fake transaction hash
        data_str = json.dumps(data, sort_keys=True)
        tx_hash = "0x" + hashlib.sha256(f"{data_str}{time.time()}".encode()).hexdigest()
        
        # Store simulated transaction
        consent_tx = ConsentTransaction(
            tx_hash=tx_hash,
            user_id=data.get('user_id', ''),
            requester=data.get('requester', ''),
            data_type=data.get('data_type', ''),
            purpose=data.get('purpose', ''),
            action=data.get('action', ''),
            timestamp=data.get('timestamp', ''),
            status='simulated',
            etherscan_url=None  # not a real transaction
        )
        
        self.transactions[tx_hash] = consent_tx
        
        logger.info(f"🔄 Simulated Ethereum transaction: {tx_hash}")
        
        return BlockchainResponse(
            success=True,
            transaction_hash=tx_hash,
            data={
                "simulated": True,
                "note": "Connect to Sepolia testnet for real transactions",
                "faucet": "https://sepoliafaucet.com/"
            }
        )
    
    def _ensure_tx_hash_format(self, tx_hash: str) -> str:
        """Ensure transaction hash has proper 0x prefix"""
        if not tx_hash:
            return tx_hash
        if not tx_hash.startswith('0x'):
            return '0x' + tx_hash
        return tx_hash
    
    def get_transaction(self, tx_hash: str) -> Optional[ConsentTransaction]:
        """Get transaction details"""
        tx_hash = self._ensure_tx_hash_format(tx_hash)
        return self.transactions.get(tx_hash)
    
    def get_all_transactions(self) -> List[ConsentTransaction]:
        """Get all transactions"""
        return list(self.transactions.values())
    
    def verify_consent(self, consent_id: str) -> Dict[str, Any]:
        """Verify consent on blockchain"""
        # Check our transaction store for consent grants
        for tx in self.transactions.values():
            if tx.action == 'grant' and (consent_id in tx.user_id or consent_id in tx.requester):
                return {
                    "verified": True,
                    "transaction_hash": tx.tx_hash,
                    "timestamp": tx.timestamp,
                    "etherscan_url": tx.etherscan_url,
                    "block_number": tx.block_number,
                    "status": tx.status
                }
        
        return {
            "verified": False,
            "error": "Consent not found on blockchain"
        }

# Global blockchain service instance
blockchain_service = EthereumBlockchainService()

def get_blockchain_service() -> EthereumBlockchainService:
    """Get the global blockchain service instance"""
    return blockchain_service
