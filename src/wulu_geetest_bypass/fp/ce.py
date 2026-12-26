# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

from random import Random

from .display import WebDisplay, pick_web_display
from .presets import DevicePreset, pick_device_preset

_UNIVERSAL_GPUS = (
    ('NVIDIA', 'NVIDIA GeForce RTX 4060', '0x00002882'),
    ('NVIDIA', 'NVIDIA GeForce RTX 4060 Laptop GPU', '0x000028E0'),
    ('NVIDIA', 'NVIDIA GeForce RTX 3060', '0x00002504'),
    ('NVIDIA', 'NVIDIA GeForce RTX 3060 Laptop GPU', '0x00002520'),
    ('Intel', 'Intel(R) Iris(R) Xe Graphics', '0x00009A49'),
    ('Intel', 'Intel(R) Iris(R) Xe Graphics', '0x0000A7A0'),
    ('Intel', 'Intel(R) UHD Graphics 770', '0x00004680'),
    ('AMD', 'AMD Radeon 780M Graphics', '0x00001900'),
    ('AMD', 'AMD Radeon 680M Graphics', '0x00001681'),
)
_SUFFIX = ' Direct3D11 vs_5_0 ps_5_0, D3D11)'
WEBGL_RENDERERS = tuple(
    f'ANGLE ({vendor}, {name} ({device_id}){_SUFFIX}'
    for vendor, name, device_id in _UNIVERSAL_GPUS
)

_CORES = (12, 16)
_MEMORY = (8, 16)
FP_VERSION = 1


def _web_webgl_renderer(seed: Random | str | int | None = None) -> str:
    """Return an ANGLE D3D11 WebGL renderer string."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    return rand.choice(WEBGL_RENDERERS)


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
    return {
        'v': version,
        'g1': rand.choice(_CORES),  # navigator.hardwareConcurrency
        'g2': rand.choice(_MEMORY),  # navigator.deviceMemory
        'g3': tuple(resolved_display.screen_pair),  # [max, min] of screen width/height
        'g8': 'Win32',  # navigator.platform, consistent with D3D11 renderers above
        'g17': {'v5': _web_webgl_renderer(rand)},  # UNMASKED_RENDERER_WEBGL
        's': state,
    }
