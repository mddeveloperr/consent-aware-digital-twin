"""Consent decisions as W3C Verifiable Credentials.

The credential follows the W3C VC data model. The issuer is a did:pkh identifier
for the server's Ethereum account, and the proof is an EIP-191 signature by it.
The subject is the pseudonymised user id, never the real one.
"""
import hashlib
import json
from datetime import datetime, timezone

from eth_account import Account
from eth_account.messages import encode_defunct

CHAIN_ID = 11155111  # Ethereum Sepolia
PROOF_TYPE = "EthereumEip191Signature"


def did(address):
    return f"did:pkh:eip155:{CHAIN_ID}:{address}"


def _canonical(credential):
    unsigned = {k: v for k, v in credential.items() if k != "proof"}
    return json.dumps(unsigned, sort_keys=True, separators=(",", ":"))


def credential_hash(credential):
    """SHA-256 of the credential without its proof. This is what goes on-chain."""
    return "0x" + hashlib.sha256(_canonical(credential).encode()).hexdigest()


def issue(account, subject, decision, score, emotion, requester="", now=None):
    """Create a signed credential for a grant or revoke decision."""
    issued = (now or datetime.now(timezone.utc)).isoformat()
    credential = {
        "@context": ["https://www.w3.org/ns/credentials/v2"],
        "type": ["VerifiableCredential", "ConsentDecisionCredential"],
        "issuer": did(account.address),
        "validFrom": issued,
        "credentialSubject": {
            "id": f"urn:consent-subject:{subject}",
            "decision": decision,
            "score": score,
            "emotion": emotion,
            "requester": requester,
        },
    }
    signature = account.sign_message(encode_defunct(text=_canonical(credential))).signature
    credential["proof"] = {
        "type": PROOF_TYPE,
        "created": issued,
        "verificationMethod": f"{did(account.address)}#blockchainAccountId",
        "proofPurpose": "assertionMethod",
        "proofValue": "0x" + bytes(signature).hex(),
    }
    return credential


def verify(credential, trusted_issuer=None):
    """True if the issuer signed exactly this content (and is the trusted one, if given)."""
    try:
        signer = Account.recover_message(
            encode_defunct(text=_canonical(credential)), signature=credential["proof"]["proofValue"])
        return credential["issuer"] == did(signer) and trusted_issuer in (None, signer)
    except Exception:
        return False
