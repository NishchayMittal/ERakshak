import base64
import json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

from app import crypto


def test_sign_payload_dict_verifies_with_ecdsa_public_key(tmp_path, monkeypatch):
    monkeypatch.setattr(crypto, "KEY_FILE", str(tmp_path / "test_key.pem"))
    monkeypatch.delenv("AUDIT_PRIVATE_KEY", raising=False)

    payload = {"case_id": "c-1", "action": "export", "count": 3}
    sig_b64 = crypto.sign_payload(payload)
    sig_bytes = base64.b64decode(sig_b64)

    pub_key = crypto.get_or_create_private_key().public_key()
    canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    pub_key.verify(sig_bytes, canonical, ec.ECDSA(hashes.SHA256()))


def test_sign_payload_string_verifies(tmp_path, monkeypatch):
    monkeypatch.setattr(crypto, "KEY_FILE", str(tmp_path / "test_key_str.pem"))
    monkeypatch.delenv("AUDIT_PRIVATE_KEY", raising=False)

    sig_b64 = crypto.sign_payload("audit-entry-123")
    sig_bytes = base64.b64decode(sig_b64)

    pub_key = crypto.get_or_create_private_key().public_key()
    pub_key.verify(sig_bytes, b"audit-entry-123", ec.ECDSA(hashes.SHA256()))


def test_get_or_create_private_key_persists_to_disk(tmp_path, monkeypatch):
    key_path = tmp_path / "persisted.pem"
    monkeypatch.setattr(crypto, "KEY_FILE", str(key_path))
    monkeypatch.delenv("AUDIT_PRIVATE_KEY", raising=False)

    k1 = crypto.get_or_create_private_key()
    assert key_path.exists()
    k2 = crypto.get_or_create_private_key()
    assert k1.private_numbers().private_value == k2.private_numbers().private_value
