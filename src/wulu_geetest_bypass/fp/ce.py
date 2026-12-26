# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

from random import Random

from .display import WebDisplay, pick_web_display
from .hardware import WebHardware, pick_web_hardware
from .presets import DevicePreset, pick_device_preset

FP_VERSION = 1


def _android_webgl_renderer(gpu: str) -> str:
    if not gpu:
        return 'ANGLE (Qualcomm, Adreno (TM) 750, OpenGL ES 3.2)'
    if gpu.startswith('ANGLE ('):
        return gpu
    vendor = 'Qualcomm' if 'Adreno' in gpu else 'ARM' if 'Mali' in gpu else 'Unknown'
    return f'ANGLE ({vendor}, {gpu}, OpenGL ES 3.2)'


def gen_ce(
    version: int = FP_VERSION,
    *,
    client_type: str = 'web',
    seed: Random | str | int | None = None,
    preset: DevicePreset | None = None,
    display: WebDisplay | None = None,
    hardware: WebHardware | None = None,
) -> dict:
    """Build a ``ce`` (CloudEnvironment) snapshot payload for desktop or Android."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    state = {'g1': 0, 'g2': 0, 'g3': 0, 'g8': 0, 'g17': 0}  # status: 0 = OK
    if preset is not None or client_type in ('android', 'web_mobile'):
        device = preset or pick_device_preset(rand)
        long_dp = round(max(device.width, device.height) / device.dpr)
        short_dp = round(min(device.width, device.height) / device.dpr)
        return {
            'v': version,
            'g1': device.cores,
            'g2': 8,  # Chromium buckets Android navigator.deviceMemory to 1, 2, 4, 8
            'g3': (long_dp, short_dp),
            'g8': 'Linux aarch64',
            'g17': {'v5': _android_webgl_renderer(device.gpu)},
            's': state,
        }

    resolved_display = display or pick_web_display(seed)
    resolved_hardware = hardware or pick_web_hardware(seed)
    return {
        'v': version,
        'g1': resolved_hardware.cores,  # navigator.hardwareConcurrency
        'g2': resolved_hardware.memory_gb,  # navigator.deviceMemory
        'g3': tuple(resolved_display.screen_pair),  # [max, min] of screen width/height
        'g8': 'Win32',  # navigator.platform, consistent with D3D11 renderers above
        'g17': {'v5': resolved_hardware.webgl_renderer},  # UNMASKED_RENDERER_WEBGL
        's': state,
    }
