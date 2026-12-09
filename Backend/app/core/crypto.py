"""Authenticated encryption for secrets stored in the database (AES-256-GCM).

Ciphertext format: "<key id>:<base64url(nonce || ciphertext || tag)>".
The key id lets old data be decrypted after the master key is rotated.
Callers pass associated data (AAD) that binds a ciphertext to its owner, so a
value copied into another row fails to decrypt instead of being accepted.
"""

import base64
import binascii
import os
from functools import lru_cache

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

_NONCE_BYTES = 12


class DecryptionError(Exception):
    pass


class SecretBox:
    def __init__(self, keys: dict[str, bytes], active_key_id: str):
        if active_key_id not in keys:
            raise ValueError("Active encryption key id is missing")
        self._keys = {kid: AESGCM(key) for kid, key in keys.items()}
        self.active_key_id = active_key_id

    def encrypt(self, plaintext: str, aad: bytes) -> str:
        nonce = os.urandom(_NONCE_BYTES)
        sealed = self._keys[self.active_key_id].encrypt(nonce, plaintext.encode(), aad)
        return f"{self.active_key_id}:{base64.urlsafe_b64encode(nonce + sealed).decode()}"

    def decrypt(self, token: str, aad: bytes) -> str:
        try:
            key_id, payload = token.split(":", 1)
            raw = base64.urlsafe_b64decode(payload)
            return self._keys[key_id].decrypt(raw[:_NONCE_BYTES], raw[_NONCE_BYTES:], aad).decode()
        except (ValueError, KeyError, binascii.Error, InvalidTag) as e:
            # Never include the token or plaintext in the error.
            raise DecryptionError("Could not decrypt secret") from e

    def key_id_of(self, token: str) -> str:
        return token.split(":", 1)[0]


def parse_keys(spec: str) -> tuple[dict[str, bytes], str]:
    keys: dict[str, bytes] = {}
    order: list[str] = []
    for entry in filter(None, (part.strip() for part in spec.split(","))):
        key_id, _, encoded = entry.partition(":")
        if not key_id or not encoded:
            raise ValueError("ENCRYPTION_KEYS entries must look like 'id:base64key'")
        try:
            key = base64.urlsafe_b64decode(encoded)
        except binascii.Error as e:
            raise ValueError(f"ENCRYPTION_KEYS entry '{key_id}' is not valid base64") from e
        if len(key) != 32:
            raise ValueError(f"ENCRYPTION_KEYS entry '{key_id}' must decode to 32 bytes")
        if key_id in keys:
            raise ValueError(f"Duplicate ENCRYPTION_KEYS id '{key_id}'")
        keys[key_id] = key
        order.append(key_id)
    if not order:
        raise ValueError("ENCRYPTION_KEYS is empty")
    return keys, order[0]


@lru_cache
def get_secret_box() -> SecretBox:
    return SecretBox(*parse_keys(settings.encryption_keys))
