"""Web GeeGuard (`g5/gd.js` `v1.2.5`) 环境指纹模型与生成器。

将 79 项采集点按**业务域与耦合关系**拆分为 6 个 dataclass，由默认桌面 Chrome 常量与
:class:`WebPreset` 共同驱动，避免手写跨表同步补丁导致的字段漂移。
"""

from __future__ import annotations

import base64
import copy
from dataclasses import dataclass, field
from random import Random, randint, uniform
from typing import Any, Final
from urllib.parse import urlparse

from wulu_geetest_bypass.fp.display import WebDisplay, pick_web_display
from wulu_geetest_bypass.fp.hardware import WebHardware, pick_web_hardware
from wulu_geetest_bypass.fp.identity import WebIdentity, pick_web_identity
from wulu_geetest_bypass.fp.locale import Locale

from .hashes import murmur3_x64_128
from .web_presets import (
    WEB_PRESETS,
    WebPreset,
    pick_web_preset,
    preset_for_renderer,
)

_WEB_ENV_KEYS_SPEC: Final[str] = (
    'r11 r19 g8 g9 g7 g1 g2 g3 g4 g5 g6 g10 g11 g12 g13 g14 g15 g16 g17 g19 '
    'g20 g21 g22 g23 g24 g25 g26 g27 g28 g29 g30 g31 g32 g33 g34 g35 g36 g37 g43 t38 '
    'g39 g40 g41 g42 r1 r2 r3 r4 r5 r6 r7 r8 r9 r10 r12 r13 r14 r15 r16 r17 '
    'r18 t11 t19 t1 t2 t3 t6 t7 t8 t9 t10 t12 t13 t14 t16 t17 t5 t4 g18'
)
_WEB_ENV_KEYS: Final[tuple[str, ...]] = tuple(_WEB_ENV_KEYS_SPEC.split())

_DU_SPEC: Final[str] = (
    'r11:2-8 r19:0-1 g6:0-2 g10:1-3 g14:70-180 g15:20-70 g16:8-25 g17:0-2 '
    'g19:120-240 g20:20-60 g21:20-60 g22:180-320 g23:5-18 g24:35-80 g34:0-2 '
    'g37:0-2 t38:1-5 g40:5-15 g41:3-12 r1:10-35 r2:0-1 r7:10-32 r8:10-32 '
    'r9:5-32 r10:160-260 r12:350-560 r13:0-1 r14:0-2 r15:0-4 t1:2-8 t2:0-2 '
    't3:2-8 t6:0-1 t7:5-15 t8:0-1 t9:4-14 t10:0-2 t12:340-540 t14:0-1 '
    't5:1-10 t4:15-48 g18:6-18'
)
_DU_NONZERO: Final[dict[str, tuple[int, int]]] = {
    k: (int(lo), int(hi))
    for item in _DU_SPEC.split()
    for k, _, span in [item.partition(':')]
    for lo, _, hi in [span.partition('-')]
}


@dataclass(slots=True)
class WebRender:
    """图形/WebGL/字体渲染簇"""

    canvas_2d: str
    webgl_params: str
    webgl_render: str
    fonts: list[str]
    font_bbox: str
    emoji_mathml: str
    mathml_rect: dict[str, Any]
    emoji_rect: dict[str, Any]

    @classmethod
    def from_preset(
        cls,
        preset: WebPreset,
        *,
        rng: Random | None = None,
    ) -> WebRender:
        def _resolve(val: str | None, default: str) -> str:
            if val is not None:
                return val
            return rng.randbytes(16).hex() if rng is not None else default

        return cls(
            canvas_2d=_resolve(preset.canvas_2d, '8846386dd6b567ed6a32352b357fcc00'),
            webgl_params=preset.webgl_params,
            webgl_render=_resolve(
                preset.webgl_render, '1b491f271fe94cb39f8c7f49e4b93b3a'
            ),
            fonts=list(preset.fonts),
            font_bbox=preset.font_bbox,
            emoji_mathml=preset.emoji_mathml,
            mathml_rect=dict(preset.mathml_rect),
            emoji_rect=dict(preset.emoji_rect),
        )


@dataclass(slots=True)
class WebRuntime:
    """浏览器引擎特性、插件与存储常量组"""

    plugins: list[str] = field(
        default_factory=lambda: [
            'PDF Viewer',
            'Chrome PDF Viewer',
            'Chromium PDF Viewer',
            'Microsoft Edge PDF Viewer',
            'WebKit built-in PDF',
        ]
    )
    plugins_t4: list[Any] = field(
        default_factory=lambda: [0, [5, 5, 5], [10, 10, 10, 10, 10, 1, 1], [2, 2, 2, 1]]
    )
    browser_globals: list[str] = field(default_factory=lambda: ['chrome'])
    local_storage: bool = True
    session_storage: bool = True
    indexed_db: bool = True
    open_database: bool = False
    apple_pay: int = -1
    cookie_strict: bool = True
    nan_byte: int = 255
    math_hash: str = 'daa4ce2f6e1f8efef73c4ed74c8be697'
    calc_sin: str = 'calc(-0.34202px)'
    perf_gap: list[float] = field(
        default_factory=lambda: sorted(
            (0.1 + uniform(-5e-8, 5e-8) for _ in range(2)),
            reverse=True,
        )
    )
    audio: float = 124.04347776696522
    audio_t4: list[Any] = field(
        default_factory=lambda: [
            0,
            64,
            'cdf90c77793ef4e8af73c6a509a8c645',
            'cdf90c77793ef4e8af73c6a509a8c645',
        ]
    )
    webgl_caps: dict[str, Any] = field(
        default_factory=lambda: {
            'wa': True,
            'w1': True,
            'w2': True,
            'mts': 16384,
            'dri': True,
        }
    )
    voices: str | None = None
    js_heap_limit: int | None = None
    css_colors: str = '6d01cadcdc80579d228fd03b08f76324'
    dom_rect_t4: list[Any] = field(
        default_factory=lambda: [
            0,
            [11.25, 13.5, 123.5, 37.25, 13.5, 134.75, 50.75, 11.25],
            [11.25, 13.5, 123.5, 37.25, 13.5, 134.75, 50.75, 11.25],
        ]
    )


_T5_BASE: Final[int] = 23  # M114-M139 固定支持的 23 项
_T5_VERSION_DELTAS: Final[dict[int, int]] = {
    140: 6,
    141: 3,
    142: 3,
    143: 1,
    144: 5,
    145: 8,
    146: 2,
    147: 4,
    148: 3,
    149: 2,
    150: 5,
    151: 8,
}


def gen_feature_bitmap(major: int) -> dict[str, Any]:
    """按 Chromium `major` 版本生成 `t5`（`73-v1`）特性位图。"""
    n_true = _T5_BASE + sum(
        cnt for ver, cnt in _T5_VERSION_DELTAS.items() if major >= ver
    )
    raw = ((1 << n_true) - 1).to_bytes(10, 'little')
    pr = base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')
    return {
        'cb': '73-v1',
        'st': 0,
        'pr': pr,
        'ck': '____________AQ',
        'er': 'AAAAAAAAAAAAAA',
    }


def gen_canvas_px(seeds: tuple[int, int, int, int] | None = None) -> list[Any]:
    """生成 `t7.px` 的 `4x4` xoshiro128** 随机像素校验探针。"""
    resolved = (
        list(seeds)
        if seeds is not None
        else [randint(-0x80000000, 0x7FFFFFFF) for _ in range(4)]
    )

    m = 0xFFFFFFFF
    s0, s1, s2, s3 = (x & m for x in resolved)
    buf = bytearray([255] * 64)
    for i in range(64):
        if i & 3 == 3:
            continue
        r = (s0 * 5) & m
        r = (((r << 7) | (r >> 25)) & m) * 9 & m
        t = (s1 << 9) & m
        s3 ^= s1
        s1 ^= s2 ^ s0
        s0 ^= s3
        s2 ^= t
        s3 = ((s3 << 11) | (s3 >> 21)) & m
        buf[i] = r >> 24

    encoded = base64.urlsafe_b64encode(buf).rstrip(b'=').decode('ascii')
    return [0, 4, resolved, encoded]


@dataclass(slots=True)
class WebRiskProbes:
    """反自动化与防篡改探针组"""

    r1: list[str] = field(default_factory=list)
    r2: list[str] = field(default_factory=list)
    r3: bool = False
    r4: bool = False
    r5: bool = False
    r6: list[str] = field(default_factory=list)
    r7: list[str] = field(default_factory=list)
    r8: list[Any] = field(
        default_factory=lambda: ['1', '1', 'border-box border-box', 1]
    )
    r10: bool = False
    r12: bool = False
    r15: list[str] = field(default_factory=list)
    r18: int = 33
    t1: list[int] = field(default_factory=lambda: [0])
    t2: dict[str, list[Any]] = field(
        default_factory=lambda: {
            'wi': [0, False, True],
            'dm': [0, True, True, 7],
            'np': [0, True, True],
            'da': [0, 'undefined', randint(500, 1500), True],
            'v2': [0, False],
            'js': [0, '1', '1', 'border-box border-box', 1],
        }
    )
    t3: list[int] = field(default_factory=lambda: [0])
    sh_t4: list[int] = field(default_factory=lambda: [0, 0, 0])
    t5: dict[str, Any] | None = None
    t6: list[int] | None = None
    t7: dict[str, list[Any]] = field(
        default_factory=lambda: {
            'rd': [
                0,
                1,
                '485a5dbb1f23f193531833694ec0c63f',
                '89a555f1261e237dea5007e824d049cd',
            ],
            'px': gen_canvas_px(),
        }
    )
    t8: list[int] = field(default_factory=lambda: [0, randint(200, 900), 0, 0])
    t10: list[int] = field(default_factory=lambda: [0, 0, 0, 0])
    t12: bool = False


def _build_webgl_info(renderer: str) -> dict[str, str]:
    vendor = 'Google Inc.'
    if renderer.startswith('ANGLE ('):
        head = renderer[7:].split(',', 1)[0].strip()
        if head:
            vendor = f'Google Inc. ({head})'
    return {
        'v1': 'WebGL 1.0 (OpenGL ES 2.0 Chromium)',
        'v2': 'WebKit',
        'v3': vendor,
        'v4': 'WebKit WebGL',
        'v5': renderer,
        'v6': 'WebGL GLSL ES 1.0 (OpenGL ES GLSL ES 1.0 Chromium)',
    }


@dataclass(slots=True)
class WebEnv:
    """完整 Web GeeGuard `env` 聚合模型。"""

    identity: WebIdentity = field(default_factory=WebIdentity)
    locale: Locale = field(default_factory=lambda: Locale.ZH_CN)
    display: WebDisplay = field(default_factory=WebDisplay)
    hardware: WebHardware = field(default_factory=WebHardware)
    render: WebRender = field(
        default_factory=lambda: WebRender.from_preset(WEB_PRESETS['win11_radeon_780m'])
    )
    runtime: WebRuntime = field(default_factory=WebRuntime)
    risk: WebRiskProbes = field(default_factory=WebRiskProbes)
    page_url: str | None = None

    @property
    def host_path(self) -> str:
        raw = (self.page_url or '').strip()
        if not raw:
            return ''
        if '://' not in raw:
            raw = f'https://{raw}'
        parsed = urlparse(raw)
        return f'{parsed.netloc}{parsed.path or "/"}'

    def to_dict(self) -> dict[str, Any]:
        """按 `v1.2.5` 真实输出顺序序列化为字典，自动省略 `None` 键并保持耦合字段一致。"""
        ua = self.identity.ua
        ua_parsed = self.identity.ua_parsed
        platform_meta = {
            'ps': self.identity.product_sub,
            'pf': self.identity.platform,
            'hp': bool(self.runtime.plugins),
        }
        tz_name, tz_offset = self.locale.tz_info
        lang_primary = self.locale.lang_primary
        host_path = self.host_path
        bounds = self.display.window_bounds
        major = int(self.identity.major)
        webgl_info = _build_webgl_info(self.hardware.webgl_renderer)
        wg_pair = [
            murmur3_x64_128(webgl_info['v3']),
            murmur3_x64_128(webgl_info['v5']),
        ]

        raw: dict[str, Any] = {
            'r11': ua,
            'r19': ua_parsed,
            'g8': self.identity.platform,
            'g9': self.identity.vendor,
            'g7': self.display.touch_dict,
            'g1': self.hardware.cores,
            'g2': self.hardware.memory_gb,
            'g3': self.display.screen_pair,
            'g4': self.display.color_depth,
            'g5': self.display.dynamic_range_high,
            'g6': list(self.display.margins),
            'g10': list(self.runtime.plugins),
            'g11': self.identity.oscpu,
            'g12': self.identity.cpu_class,
            'g13': self.runtime.nan_byte,
            'g14': self.render.canvas_2d,
            'g15': self.render.webgl_params,
            'g16': self.render.webgl_render,
            'g17': webgl_info,
            'g19': list(self.render.fonts),
            'g20': self.render.font_bbox,
            'g21': self.runtime.css_colors,
            'g22': (
                self.runtime.voices
                if self.runtime.voices is not None
                else (
                    '7d3ced2e250e0a37875e53086a27ec3c'
                    if self.identity.browser_name == 'Edge'
                    else '181777a962a343405444726d0137ed8d'
                )
            ),
            'g23': tz_name,
            'g24': self.render.emoji_mathml,
            'g25': self.display.color_gamut,
            'g26': self.display.prefers_contrast,
            'g27': self.display.forced_colors,
            'g28': self.display.inverted_colors,
            'g29': self.display.monochrome,
            'g30': self.display.prefers_reduced_motion,
            'g31': list(self.runtime.browser_globals),
            'g32': self.runtime.local_storage,
            'g33': self.runtime.session_storage,
            'g34': self.runtime.indexed_db,
            'g35': self.runtime.open_database,
            'g36': self.runtime.apple_pay,
            'g37': self.runtime.math_hash,
            'g43': [[lang_primary]],
            't38': list(self.runtime.perf_gap),
            'g39': (
                self.runtime.js_heap_limit
                if self.runtime.js_heap_limit is not None
                else (4395630592 if self.hardware.memory_gb >= 16 else 2172649472)
            ),
            'g40': dict(self.render.mathml_rect),
            'g41': dict(self.render.emoji_rect),
            'g42': self.runtime.calc_sin,
            'r1': list(self.risk.r1),
            'r2': list(self.risk.r2),
            'r3': self.risk.r3,
            'r4': self.risk.r4,
            'r5': self.risk.r5,
            'r6': list(self.risk.r6),
            'r7': list(self.risk.r7),
            'r8': list(self.risk.r8),
            'r9': dict(self.runtime.webgl_caps),
            'r10': self.risk.r10,
            'r12': self.risk.r12,
            'r13': host_path,
            'r14': self.runtime.cookie_strict,
            'r15': list(self.risk.r15),
            'r16': bounds,
            'r17': platform_meta,
            'r18': self.risk.r18,
            't11': ua,
            't19': copy.deepcopy(ua_parsed),
            't1': list(self.risk.t1),
            't2': copy.deepcopy(self.risk.t2),
            't3': list(self.risk.t3),
            't6': (
                list(self.risk.t6)
                if self.risk.t6 is not None
                else (
                    [0, 72, 24, 25, 30]
                    if self.identity.browser_name == 'Edge'
                    else [0, 81, 21, 22, 27]
                )
            ),
            't7': copy.deepcopy(self.risk.t7),
            't8': list(self.risk.t8),
            't9': self.identity.ua_data,
            't10': list(self.risk.t10),
            't12': self.risk.t12,
            't13': host_path,
            't14': self.runtime.cookie_strict,
            't16': dict(bounds),
            't17': dict(platform_meta),
            't5': (
                dict(self.risk.t5)
                if self.risk.t5 is not None
                else gen_feature_bitmap(major)
            ),
            't4': {
                'ab': copy.deepcopy(self.runtime.audio_t4),
                'dr': copy.deepcopy(self.runtime.dom_rect_t4),
                'pg': copy.deepcopy(self.runtime.plugins_t4),
                'dp': self.display.dp,
                'tz': [0, tz_offset, tz_offset],
                'sh': list(self.risk.sh_t4),
                'uc': [0, major, 1, major, 1, self.identity.chrome_version, major],
                'wg': [0, list(wg_pair), list(wg_pair)],
                'lc': [0, lang_primary, list(self.locale.languages)],
            },
            'g18': self.runtime.audio,
        }
        return {k: v for k, v in raw.items() if v is not None}


def build_web_env(
    *,
    seed: str | int | None = None,
    preset: WebPreset | None = None,
    display: WebDisplay | None = None,
    hardware: WebHardware | None = None,
    identity: WebIdentity | None = None,
    locale: Locale | None = None,
    chrome_version: str | int | None = None,
    page_url: str | None = None,
    screen: tuple[int, int] | None = None,
    cores: int | None = None,
    memory_gb: int | float | None = None,
) -> WebEnv:
    """基于 `seed` 与 `WebPreset` 构造自洽的 `WebEnv`。"""
    rng = Random(seed)
    chosen = (
        preset
        or (preset_for_renderer(hardware.webgl_renderer) if hardware else None)
        or pick_web_preset(rng)
    )
    resolved_hardware = hardware or pick_web_hardware(
        seed,
        cores=cores,
        memory_gb=memory_gb,
        webgl_renderer=chosen.webgl_renderer,
    )

    resolved_identity = identity or pick_web_identity(
        seed,
        chrome_version=chrome_version,
    )
    resolved_locale = locale or Locale.ZH_CN
    resolved_display = display or pick_web_display(seed, screen=screen)

    return WebEnv(
        identity=resolved_identity,
        locale=resolved_locale,
        display=resolved_display,
        hardware=resolved_hardware,
        render=WebRender.from_preset(chosen, rng=rng),
        runtime=WebRuntime(),
        risk=WebRiskProbes(
            t7={
                'rd': [0, 1, rng.randbytes(16).hex(), rng.randbytes(16).hex()],
                'px': gen_canvas_px(),
            },
        ),
        page_url=page_url,
    )


def gen_web_durations(seed: str | int | None = None) -> dict[str, list[int]]:
    """生成 `v1.2.5` 全部 79 项 `[elapsed_ms, 0]` 采集耗时表。"""
    rng = Random(seed)
    return {
        key: [rng.randint(*bounds) if (bounds := _DU_NONZERO.get(key)) else 0, 0]
        for key in _WEB_ENV_KEYS
    }
