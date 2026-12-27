# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

import hashlib
import os
import time
from random import Random
from uuid import UUID

_MIN_MI_CYCLE_MS = 90 * 86_400_000
_MAX_MI_CYCLE_MS = 150 * 86_400_000


def gen_geeid(
    seed: str | int | None = None,
    now_ms: int | None = None,
) -> dict[str, str]:
    """生成 Android SDK ``mi.geeid`` 字典（对应 ``com.geetest.captcha.t.a``，按 3–5 个月窗口轮换）。"""
    cur_ms = int(time.time() * 1000) if now_ms is None else now_ms
    seed_key = seed if seed is not None else os.urandom(16).hex()
    mi_rand = Random(f'{seed_key}:mi')
    cycle_ms = mi_rand.randint(_MIN_MI_CYCLE_MS, _MAX_MI_CYCLE_MS)
    offset_ms = mi_rand.randint(0, cycle_ms - 1)
    mi_epoch, _ = divmod(cur_ms + offset_ms, cycle_ms)
    install_ts_ms = mi_epoch * cycle_ms - offset_ms

    epoch_rand = Random(f'{seed_key}:mi:{mi_epoch}')
    raw_uuid = str(UUID(int=epoch_rand.getrandbits(128), version=4))
    fp = hashlib.sha256(raw_uuid.encode('utf-8')).hexdigest()
    return {
        'bd': '$unknown',
        'd': '$unknown',
        'e': '$unknown',
        'fp': fp,
        'ts': str(install_ts_ms),
        'ver': '1.0.0',
        'client_type': 'android',
    }
