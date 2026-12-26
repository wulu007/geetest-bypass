"""桌面 Web 浏览器硬件与图形渲染预设（驱动 `WebRender` 的强绑定指纹簇）。

Canvas / WebGL 渲染摘要在真实浏览器中高度绑定到具体的操作系统、显卡与驱动，
不能凭空独立随机单改其中一项；内置预设均采集自真实桌面 Chrome / Camouwolf 环境，用户也可通过
:func:`register_web_preset` 注入更多真实捕获的显卡渲染画像。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random
from typing import Any, Final

from wulu_geetest_bypass.fp.hardware import WEBGL_RENDERERS

_NVIDIA_WEBGL_PARAMS: Final[str] = 'b8ee005a5f117038fe2a7716d60f8c8a'
_DEFAULT_WEBGL_PARAMS: Final[str] = '1c47b59994238c07c1a3105e42356fdd'

_PRESET_SPECS: Final[tuple[tuple[str, str], ...]] = (
    ('win11_rtx4060', WEBGL_RENDERERS[0]),
    ('win11_rtx4060_laptop', WEBGL_RENDERERS[1]),
    ('win11_rtx3060', WEBGL_RENDERERS[2]),
    ('win11_rtx3060_laptop', WEBGL_RENDERERS[3]),
    ('win11_iris_xe_9a49', WEBGL_RENDERERS[4]),
    ('win11_iris_xe_a7a0', WEBGL_RENDERERS[5]),
    ('win11_uhd_770', WEBGL_RENDERERS[6]),
    ('win11_radeon_780m', WEBGL_RENDERERS[7]),
    ('win11_radeon_680m', WEBGL_RENDERERS[8]),
)


@dataclass(frozen=True, slots=True)
class WebPreset:
    """一组自洽的桌面端显卡与字体渲染指纹簇。"""

    name: str
    webgl_params: str  # g15
    webgl_renderer: str  # g17.v5 (UNMASKED_RENDERER_WEBGL)
    canvas_2d: str | None = None  # g14（None 时由 build_web_env 按 seed 派生）
    webgl_render: str | None = None  # g16（None 时由 build_web_env 按 seed 派生）
    fonts: list[str] = field(
        default_factory=lambda: [
            'Calibri',
            'Franklin Gothic',
            'MS UI Gothic',
            'MT Extra',
            'Marlett',
            'Segoe UI Light',
            'SimHei',
        ]
    )  # g19
    font_bbox: str = '031c2b5db1b44e58f845cadea95da359'  # g20
    emoji_mathml: str = 'b724a266a31b027feff0123d9f75859f'  # g24
    mathml_rect: dict[str, Any] = field(
        default_factory=lambda: {
            'x': 8,
            'y': 8,
            'left': 8,
            'right': 310.1953125,
            'bottom': 31,
            'height': 23,
            'top': 8,
            'width': 302.1953125,
            'font': '"Noto Sans SC"',
        }
    )  # g40
    emoji_rect: dict[str, Any] = field(
        default_factory=lambda: {
            'x': 8,
            'y': 8,
            'left': 8,
            'right': 1765.5,
            'bottom': 31,
            'height': 23,
            'top': 8,
            'width': 1757.5,
            'font': '"Noto Sans SC"',
        }
    )  # g41


WEB_PRESETS: dict[str, WebPreset] = {
    name: WebPreset(
        name=name,
        webgl_params=(
            _NVIDIA_WEBGL_PARAMS if 'NVIDIA' in renderer else _DEFAULT_WEBGL_PARAMS
        ),
        webgl_renderer=renderer,
    )
    for name, renderer in _PRESET_SPECS
}


def register_web_preset(preset: WebPreset) -> None:
    """注册或覆盖一套桌面端 `WebPreset`。"""
    WEB_PRESETS[preset.name] = preset


def preset_for_renderer(renderer: str) -> WebPreset | None:
    """按 `webgl_renderer` 查找匹配的 `WebPreset`。"""
    return next(
        (p for p in WEB_PRESETS.values() if p.webgl_renderer == renderer),
        None,
    )


def pick_web_preset(seed: Random | str | int | None = None) -> WebPreset:
    """按 `seed` 确定性抽取一套桌面端 `WebPreset`。"""
    rand = seed if isinstance(seed, Random) else Random(seed)
    return rand.choice(tuple(WEB_PRESETS.values()))
