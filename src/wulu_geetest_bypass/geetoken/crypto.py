import base64
import hashlib
import json
import os
import struct
from typing import Any

from Crypto.Cipher import AES
from Crypto.Util import Padding

from .model import GeeToken

GEETOKEN_HEADER = b'GEE'
GEETOKEN_VERSION = b'\x00\x05'
GEETOKEN_KEY = b'WS1nbWQfMJ1merhqY5RsFZIxrJ/54JE='


def sign_gid(fp: str, ts: str) -> tuple[str, str]:
    digest = hashlib.sha256(f'G02{fp}{ts}'.encode()).digest()
    tail_b64 = base64.b64encode(digest[-6:]).decode('ascii')
    return f'G02-{ts}-{fp}-{tail_b64}', digest.hex()[-16:]


def _sha256_str(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign_content(content: str) -> str:
    if not content:
        return ''
    return _sha256_str(content.encode('utf-8'))


def encrypt_geetoken(
    payload: GeeToken | dict[str, Any] | str | bytes,
    *,
    iv: bytes | None = None,
) -> str:
    """将 GeeToken 载荷加密封包并编码为 Base64 字符串（对应 `sub_53DD4`）"""
    if isinstance(payload, GeeToken):
        payload = payload.to_dict()
    if isinstance(payload, dict):
        payload = json.dumps(payload, separators=(',', ':'), ensure_ascii=False)
    if isinstance(payload, str):
        payload = payload.encode('utf-8')
    if not isinstance(payload, bytes):
        raise TypeError(
            f'payload must be GeeToken, dict, str, or bytes, got {type(payload).__name__}'
        )

    if iv is None:
        # 8 random hex chars + first 4 bytes (8 hex chars) of SHA-256(payload), matching sub_53DD4
        iv = f'{os.urandom(4).hex()}{_sha256_str(payload)[:8]}'.encode('ascii')
    elif len(iv) != 16:
        raise ValueError(f'iv must be 16 bytes, got {len(iv)}')

    padded = Padding.pad(payload, AES.block_size, style='pkcs7')
    ct = AES.new(GEETOKEN_KEY, AES.MODE_CBC, iv).encrypt(padded)
    packet = GEETOKEN_HEADER + GEETOKEN_VERSION + iv + struct.pack('>I', len(ct)) + ct
    return base64.b64encode(packet).decode('ascii')


def decrypt_geetoken(token: str) -> dict[str, Any]:
    """解密 Base64 编码的 GeeToken 字符串并解析为字典"""
    packet = base64.b64decode(token)
    if len(packet) < 25:
        raise ValueError(f'invalid GeeToken packet length: {len(packet)}')
    if packet[:3] != GEETOKEN_HEADER:
        raise ValueError(f'invalid GeeToken header: {packet[:3]!r}')

    iv = packet[5:21]
    ct_len = struct.unpack('>I', packet[21:25])[0]
    ct = packet[25:]
    if len(ct) != ct_len:
        raise ValueError(
            f'ciphertext length mismatch: expected {ct_len}, got {len(ct)}'
        )

    plaintext = Padding.unpad(
        AES.new(GEETOKEN_KEY, AES.MODE_CBC, iv).decrypt(ct),
        AES.block_size,
        style='pkcs7',
    )
    return json.loads(plaintext.decode('utf-8'))
