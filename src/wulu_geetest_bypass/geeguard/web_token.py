"""Sealing a Web GeeGuard payload into the ``gee_token`` frame.

    b'GEE\\x00\\x03' | AES-256-CBC(payload, iv=b'0000000000000000') | RSA-1024(aes key)

The AES key is 32 random alphabet chars, its ASCII bytes are the plaintext of the
PKCS#1 v1.5 RSA block, and the whole frame is urlsafe-base64 encoded.
"""

from __future__ import annotations

import base64
import hashlib
import json
import random
import secrets
import time
from typing import Any

from ..crypto import encrypt_cbc_rsa

TOKEN_MAGIC = b'GEE\x00\x03'
KEY_ALPHABET = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxy'
KEY_LEN = 32


def random_key(length: int = KEY_LEN) -> str:
    return ''.join(secrets.choice(KEY_ALPHABET) for _ in range(length))


def build_web_gee_token(payload: dict[str, Any]) -> str:
    """Seal Web GeeGuard ``payload`` into a ``GEE\\x00\\x03`` token."""
    body = json.dumps(payload, separators=(',', ':'), ensure_ascii=False).encode()
    cipher, sealed_key = encrypt_cbc_rsa(body, random_key())
    return base64.urlsafe_b64encode(TOKEN_MAGIC + cipher + sealed_key).decode()


def sign(custom_info: str) -> str:
    return hashlib.sha256(custom_info.encode()).hexdigest()


def _default_et(durations: dict[str, Any]) -> int:
    max_du = max(
        (v[0] for v in durations.values() if isinstance(v, list) and v),
        default=0,
    )
    return max_du + random.randint(50, 130) if max_du else random.randint(450, 650)


def build_web_payload(
    *,
    env: dict[str, Any],
    durations: dict[str, Any],
    local_id: str,
    app_id: str,
    g_token: str = '',
    gct_val: str = '',
    gct_key: str = '',
    uid: str | None = None,
    custom_info: str = '',
    static_time: int | None = None,
    load_time: int | None = None,
    kt: int | None = None,
    et: int | None = None,
    ts: int | None = None,
) -> dict[str, Any]:
    """Assemble Web GeeGuard payload preserving SDK key order."""
    return {
        'v': 2,
        **({'uid': uid} if uid else {}),
        'appId': app_id,
        'local_id': local_id,
        'env': env,
        'ct': '3',
        'gToken': g_token,
        'ts': ts if ts is not None else int(time.time() * 1000),
        'sign': sign(custom_info) if custom_info else '',
        'tu': {
            'et': _default_et(durations) if et is None else et,
            'st': random.randint(25, 85) if static_time is None else static_time,
            'lt': 0 if load_time is None else load_time,
            'kt': random.randint(1, 5) if kt is None else kt,
        },
        'du': durations,
        **({gct_key: gct_val[:10]} if gct_key else {}),
    }
