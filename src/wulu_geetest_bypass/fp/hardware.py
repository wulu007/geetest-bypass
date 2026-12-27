"""桌面端基础硬件配置（CPU 核心数、内存容量、桌面 WebGL 渲染器列表）。"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Final

DESKTOP_CORES: Final[tuple[int, ...]] = (12, 16)
DESKTOP_MEMORY: Final[tuple[int, ...]] = (8, 16)

_UNIVERSAL_GPUS: Final[tuple[tuple[str, str, str], ...]] = (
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
_SUFFIX: Final[str] = ' Direct3D11 vs_5_0 ps_5_0, D3D11)'
WEBGL_RENDERERS: Final[tuple[str, ...]] = tuple(
    f'ANGLE ({vendor}, {name} ({device_id}){_SUFFIX}'
    for vendor, name, device_id in _UNIVERSAL_GPUS
)


@dataclass(frozen=True, slots=True)
class WebHardware:
    """桌面端 CPU、内存与 WebGL 显卡渲染器（`g1`、`g2`、`g17.v5`）。"""

    cores: int = 16
    memory_gb: int | float = 16
    webgl_renderer: str = 'ANGLE (AMD, AMD Radeon 780M Graphics (0x00001900) Direct3D11 vs_5_0 ps_5_0, D3D11)'


def pick_web_hardware(
    seed: Random | str | int | None = None,
    *,
    cores: int | None = None,
    memory_gb: int | float | None = None,
    webgl_renderer: str | None = None,
) -> WebHardware:
    """按 `seed` 确定性抽取桌面端硬件配置，并支持单项覆写。"""
    rand = seed if isinstance(seed, Random) else Random(seed)
    chosen_cores = rand.choice(DESKTOP_CORES)
    chosen_memory = rand.choice(DESKTOP_MEMORY)
    chosen_gpu = rand.choice(WEBGL_RENDERERS)
    return WebHardware(
        cores=cores if cores is not None else chosen_cores,
        memory_gb=memory_gb if memory_gb is not None else chosen_memory,
        webgl_renderer=(webgl_renderer if webgl_renderer is not None else chosen_gpu),
    )
