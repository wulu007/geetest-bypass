import base64
import hashlib
import os
import time
from random import Random
from typing import Any
from urllib.parse import quote_plus
from uuid import UUID

from .crypto import encrypt_geetoken, sign_content, sign_gid
from .model import DeviceInfo, GeeToken, GidInfo, RiskInfo
from ..fp.presets import DevicePreset, pick_device_preset

_LAN_SUBNETS = ('192.168.1', '192.168.31', '192.168.0', '10.0.0')
_MIN_BOOT_CYCLE_MS = 3 * 86_400_000
_MAX_BOOT_CYCLE_MS = 14 * 86_400_000


def _random_uuid4(rand: Random) -> str:
    return str(UUID(int=rand.getrandbits(128), version=4))


def _random_lan_ip(rand: Random, host_rand: Random | None = None) -> dict[str, str]:
    subnet = rand.choice(_LAN_SUBNETS)
    host = (host_rand or rand).randint(2, 250)
    return {'wlan0': f'{subnet}.{host}'}


def _derive_boot_state(seed: str | int, now_ms: int) -> tuple[int, str, int]:
    """按时间切片联动派生开机周期、boot_id 与递增 boot_time (ms)"""
    boot_rand = Random(f'{seed}:boot')
    cycle_ms = boot_rand.randint(_MIN_BOOT_CYCLE_MS, _MAX_BOOT_CYCLE_MS)
    offset_ms = boot_rand.randint(0, cycle_ms - 1)
    boot_epoch, elapsed_ms = divmod(now_ms + offset_ms, cycle_ms)
    boot_id = _random_uuid4(Random(f'{seed}:boot:{boot_epoch}'))
    return boot_epoch, boot_id, max(elapsed_ms, 1_000)


def build_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    captcha_id: str,
    challenge: str,
    *,
    app_version: str = '1.0.0',
    build: str = '1',
    sdk_version: str = '1.8.13',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    extra_info: dict[str, Any] | None = None,
) -> GeeToken:
    """构造完整的 GeeToken 模型对象"""
    if not captcha_id or not challenge:
        raise ValueError('captcha_id and challenge must not be empty')
    seed = seed if seed is not None else os.urandom(16).hex()
    rand = Random(seed)
    device_preset = preset or pick_device_preset(rand)

    now_sec = time.time()
    now_ms = int(now_sec * 1000)
    gid_ts = str(int(now_sec))

    # 三级降级指纹: 32 位无横杠小写 UUID hex + 13 位毫秒级时间戳 -> SHA-256 -> G02 签名
    d_uuid = f'{UUID(int=rand.getrandbits(128), version=4).hex}{now_ms}'
    fp = hashlib.sha256(d_uuid.encode('utf-8')).hexdigest()
    gid_str, gid_sign = sign_gid(fp, gid_ts)
    boot_epoch, boot_id, boot_time = _derive_boot_state(seed, now_ms)
    content = f'{captcha_id}{challenge}{pkg_name}{sdk_version}'

    return GeeToken(
        dev=DeviceInfo(
            app=quote_plus(app),
            pkg_name=pkg_name,
            pkg_sign=pkg_sign,
            app_version=app_version,
            build=build,
            platform=device_preset.platform,
            model=device_preset.model,
            os_version=device_preset.os_version,
            width=device_preset.width,
            height=device_preset.height,
            boot_time=boot_time,
            ip=_random_lan_ip(rand, Random(f'{seed}:ip:{boot_epoch}')),
            gpa=device_preset.gpa,
        ),
        gid=GidInfo(
            model=device_preset.model,
            d_uuid=d_uuid,
            gid=gid_str,
            sign=gid_sign,
            fp=fp,
            fp_kind='3',
            ts=gid_ts,
            mid=base64.b64encode(rand.randbytes(32)).decode('ascii'),
            vmds=rand.randbytes(8).hex(),
        ),
        test=RiskInfo(boot_id=boot_id),
        sign=sign_content(content),
        ts=now_ms,
        et=rand.randint(15, 85),
        extra_info=dict(extra_info) if extra_info else {},
    )


def gen_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    captcha_id: str,
    challenge: str,
    *,
    app_version: str = '1.0.0',
    build: str = '1',
    sdk_version: str = '1.8.13',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    extra_info: dict[str, Any] | None = None,
) -> str:
    """生成并加密返回完整的 GeeToken 字符串"""
    token = build_geetoken(
        app,
        pkg_name,
        pkg_sign,
        captcha_id,
        challenge,
        app_version=app_version,
        build=build,
        sdk_version=sdk_version,
        preset=preset,
        seed=seed,
        extra_info=extra_info,
    )
    return encrypt_geetoken(token)
