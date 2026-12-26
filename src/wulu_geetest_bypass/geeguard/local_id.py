"""The ``gt_local_id`` value: 3DES-ECB/PKCS7 over the plaintext, base64."""

import base64
import time

from Crypto.Cipher import DES3
from Crypto.Util import Padding

from . import web_token
from .hashes import murmur3_x64_128

LOCAL_ID_KEY = 'gt_local_id'


def _des_key(key: str) -> bytes:
    return key[:24].ljust(24, '0').encode()


def encrypt_local_id(plain: str, key: str = LOCAL_ID_KEY) -> str:
    cipher = DES3.new(_des_key(key), DES3.MODE_ECB)
    return base64.b64encode(
        cipher.encrypt(Padding.pad(plain.encode(), DES3.block_size, style='pkcs7'))
    ).decode()


def decrypt_local_id(ciphertext: str, key: str = LOCAL_ID_KEY) -> str:
    cipher = DES3.new(_des_key(key), DES3.MODE_ECB)
    return Padding.unpad(
        cipher.decrypt(base64.b64decode(ciphertext)), DES3.block_size, style='pkcs7'
    ).decode()


def new_local_id() -> str:
    return murmur3_x64_128(f'{web_token.random_key()}{int(time.time() * 1000)}')
