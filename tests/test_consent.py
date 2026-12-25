"""Tests for the consent safety rules. No database, network or model needed."""
import os
import sys
from pathlib import Path

os.environ.update(ETHEREUM_ADDRESS="", ETHEREUM_PRIVATE_KEY="", PSEUDONYM_KEY="test-key")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

from datetime import datetime, timedelta, timezone

import pytest
from eth_account import Account
from services.consent_service import ConsentManager
from services.ethereum_blockchain import EthereumBlockchainService
from services import consent_credential
from services.smart_consent_analyzer import SmartConsentAnalyzer


class FakeMongo:
    def __init__(self, emotion):
        self.emotion = emotion

    def get_twin(self, user_id):
        return {"metadata": {"login_count": 10}}

    def get_emotions(self, user_id, limit):
        return [{"emotion": self.emotion, "confidence": 0.95}] * 10


class FakeTwin:
    def get_thing(self, user_id):
        return {"thingId": user_id}


def decide(emotion, confidence, history="happiness"):
    analyzer = SmartConsentAnalyzer(FakeMongo(history), FakeTwin())
    return analyzer.analyze_consent_decision("user", {"emotion": emotion, "confidence": confidence})


def test_confident_positive_state_is_granted():
    result = decide("happiness", 0.95)
    assert result["success"] and result["decision"] == "grant"


@pytest.mark.parametrize("emotion", ["anger", "contempt", "disgust", "fear", "sadness"])
def test_negative_states_are_never_granted(emotion):
    assert decide(emotion, 1.0)["decision"] == "revoke"


def test_failed_detection_is_never_granted():
    assert decide("unknown", 0.0)["decision"] == "revoke"


def test_simulated_record_is_labelled_and_has_no_explorer_link():
    result = EthereumBlockchainService().log_consent_transaction("grant", "user")
    assert result.simulated and result.etherscan_url is None


def test_user_id_is_pseudonymised_and_key_is_required():
    service = EthereumBlockchainService()
    assert "alice" not in service.pseudonymise("alice")
    assert service.pseudonymise("alice") == service.pseudonymise("alice") != service.pseudonymise("bob")
    service.pseudonym_key = ""
    with pytest.raises(ValueError):
        service.pseudonymise("alice")


def test_consent_request_grant_verify_revoke():
    manager = ConsentManager()
    request = manager.request_consent("user", "clinic", "emotion_data", "care")
    granted = manager.grant_consent(request.request_id)
    assert granted["success"]
    assert manager.verify_consent("user", "emotion_data", "clinic")["valid"]
    assert manager.revoke_consent(granted["consent_id"])["success"]
    assert not manager.verify_consent("user", "emotion_data", "clinic")["valid"]


def test_confident_negative_emotion_revokes_as_high_risk():
    result = decide("fear", 0.7)
    assert result["decision"] == "revoke" and result["risk_level"] == "high"
    assert "high confidence" in result["recommendation"]


def test_stability_and_trend_follow_the_paper():
    analyzer = SmartConsentAnalyzer(FakeMongo("happiness"), FakeTwin())
    now = datetime.now(timezone.utc)
    steady = [(0.9, now)] * 5
    extremes = [(0.9, now), (0.0, now - timedelta(minutes=2))]
    assert analyzer._calculate_emotion_stability(steady) == 1.0
    assert analyzer._calculate_emotion_stability(extremes) == pytest.approx(0.0)
    assert analyzer._calculate_emotion_trend(steady) == 0.0
    assert analyzer._calculate_emotion_trend(extremes) == pytest.approx(0.45)  # +0.9 over 2 minutes


def test_falling_mood_scores_lower_than_steady_mood():
    steady = decide("neutral", 0.95, history="neutral")
    falling = decide("neutral", 0.95, history="happiness")
    assert falling["trend"] < 0 == steady["trend"]
    assert falling["confidence"] < steady["confidence"]


def test_credential_verifies_and_detects_changes_and_other_issuers():
    account, other = Account.create(), Account.create()
    credential = consent_credential.issue(account, "pseudonym", "revoke", 0.3, "fear")
    assert consent_credential.verify(credential, account.address)
    assert not consent_credential.verify(credential, other.address)
    credential["credentialSubject"]["decision"] = "grant"
    assert not consent_credential.verify(credential)


def test_no_credential_without_a_wallet():
    assert EthereumBlockchainService().issue_credential("user", "grant", 0.8, "happiness") is None
