"""桌面 Web 屏幕、窗口几何与媒体偏好指纹模型。"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Any

DESKTOP_RESOLUTIONS: tuple[tuple[int, int], ...] = (
    (1920, 1080),
    (1920, 1200),
    (2560, 1440),
    (2560, 1600),
)


@dataclass(slots=True)
class WebDisplay:
    """屏幕、窗口几何与媒体查询组件的指纹模型。"""

    width: int = 1920
    height: int = 1080
    margins: tuple[int, int, int, int] = (0, 0, 48, 0)
    chrome_dx: int = 0
    chrome_dy: int = 87
    dpr: int | float = 2
    color_depth: int = 24
    dynamic_range_high: bool = False
    color_gamut: str = 'srgb'
    prefers_contrast: int = 0
    forced_colors: bool = False
    inverted_colors: bool | None = None
    monochrome: int = 0
    prefers_reduced_motion: bool = False
    touch: tuple[int, bool, bool] = (0, False, False)

    @property
    def screen_pair(self) -> list[int]:
        return sorted((self.width, self.height), key=str, reverse=True)

    @property
    def window_bounds(self) -> dict[str, int]:
        ow = self.width - self.margins[1] - self.margins[3]
        oh = self.height - self.margins[0] - self.margins[2]
        return {
            'ow': ow,
            'oh': oh,
            'iw': max(0, ow - self.chrome_dx),
            'ih': max(0, oh - self.chrome_dy),
        }

    @property
    def dp(self) -> list[Any]:
        return [0, self.dpr, True]

    @property
    def touch_dict(self) -> dict[str, Any]:
        mtp, te, ts = self.touch
        return {'mtp': mtp, 'te': te, 'ts': ts}


def pick_web_display(
    seed: Random | str | int | None = None,
    *,
    screen: tuple[int, int] | None = None,
    margins: tuple[int, int, int, int] = (0, 0, 48, 0),
    chrome_dx: int = 0,
    chrome_dy: int = 87,
    dpr: int | float = 2,
    touch: tuple[int, bool, bool] = (0, False, False),
) -> WebDisplay:
    """按 `seed` 确定性生成桌面端 `WebDisplay`。"""
    if screen is not None:
        w, h = screen
    else:
        rand = seed if isinstance(seed, Random) else Random(seed)
        w, h = rand.choice(DESKTOP_RESOLUTIONS)
    return WebDisplay(
        width=w,
        height=h,
        margins=margins,
        chrome_dx=chrome_dx,
        chrome_dy=chrome_dy,
        dpr=dpr,
        touch=touch,
    )
