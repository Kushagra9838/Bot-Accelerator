import base64
import os

import pytest

from app.core.crypto import DecryptionError, SecretBox, parse_keys


def key() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()


def box(spec: str) -> SecretBox:
    return SecretBox(*parse_keys(spec))


def test_roundtrip_and_nonce_randomness():
    b = box(f"v1:{key()}")
    a, c = b.encrypt("sk-secret", b"aad"), b.encrypt("sk-secret", b"aad")
    assert a != c  # fresh nonce every time
    assert "sk-secret" not in a
    assert b.decrypt(a, b"aad") == "sk-secret"


def test_wrong_aad_fails():
    b = box(f"v1:{key()}")
    token = b.encrypt("sk-secret", b"tenant-a:openai")
    with pytest.raises(DecryptionError):
        b.decrypt(token, b"tenant-b:openai")


def test_tampered_ciphertext_fails():
    b = box(f"v1:{key()}")
    kid, payload = b.encrypt("sk-secret", b"aad").split(":", 1)
    raw = bytearray(base64.urlsafe_b64decode(payload))
    raw[-1] ^= 1
    with pytest.raises(DecryptionError):
        b.decrypt(f"{kid}:{base64.urlsafe_b64encode(bytes(raw)).decode()}", b"aad")


def test_rotation_keeps_old_data_readable():
    old, new = key(), key()
    token = box(f"v1:{old}").encrypt("sk-secret", b"aad")
    rotated = box(f"v2:{new},v1:{old}")
    assert rotated.active_key_id == "v2"
    assert rotated.decrypt(token, b"aad") == "sk-secret"
    assert rotated.key_id_of(rotated.encrypt("x", b"aad")) == "v2"
    with pytest.raises(DecryptionError):
        box(f"v2:{new}").decrypt(token, b"aad")  # old key removed too early


@pytest.mark.parametrize(
    "spec", ["", "nokey", "v1:not-base64!!", f"v1:{base64.urlsafe_b64encode(b'short').decode()}"]
)
def test_invalid_key_specs(spec):
    with pytest.raises(ValueError):
        parse_keys(spec)
