from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    NotRequired,
    Required,
    TypedDict,
)

from wulu_geetest_bypass.fp.locale import Locale

Point = tuple[int, int]
""" (a, b)  网格/帧索引等无单位整数坐标"""
NormPoint = tuple[float, float]
""" (x, y) 归一化坐标, 取值 [0, 1]（相对于验证图片）"""
ClickPos = Sequence[NormPoint]
""" [(x, y), ...] 归一化位置   icon/word/phrase: 点击顺序坐标 (0~1)"""
GridIndices = Sequence[Point]
""" [[row, col], ...]   nine: 网格索引 """
CoordPair = Sequence[Point]
""" [[row1, col1], [row2, col2]]   match/winlinze: 交换对 """
TracePoints = Sequence[tuple[float, float, int]]
""" [(x, y, t), ...] 归一化坐标+毫秒   pencil: 绘制轨迹 """
SvgGridPos = tuple[int, Point]
""" (frame, (row, col))   svg/space: 帧+网格 """

if TYPE_CHECKING:
    from wreq.wreq import ClientConfig

    from .fp.presets import DevicePreset
    from .geeguard.web_presets import WebPreset
    from .parser.scene import ScenePacket
    from .solver.canvas import CanvasAction

RiskType = Literal[
    'ai',
    'canvas',
    'slide',
    'match',
    'icon',
    'word',
    'nine',
    'phrase',
    'space',
    'pencil',
    'voice',
    'svg_icon',
    'svg_seed',
    'winlinze',
]
ClientType = Literal['web', 'web_mobile', 'android', 'ios']
IconType = Literal['direction', 'similarity']
Lang = Literal[
    'ara',
    'deu',
    'eng',
    'fra',
    'ind',
    'jpn',
    'kor',
    'por',
    'rus',
    'spa',
    'zh',
    'zho',
    'zho-hk',
]


# class WPayload(TypedDict):
#     captcha_id: str
#     captcha_type: RiskType
#     lot_number: str
#     pow_detail: dict[str, Any]
#     guard: bool
#     pt: str
#     bg: NotRequired[bytes]
#     slice: NotRequired[bytes]
#     ypos: NotRequired[int]
#     ques: NotRequired[list[list[int]]]
#     question_path: NotRequired[str]
#     answer_path: NotRequired[str]


class BasePayload(TypedDict):
    captcha_id: str
    lot_number: str
    pow_detail: dict[str, Any]
    guard: bool
    captcha_mode: Literal['adaptive', 'risk_manage', 'headless']
    """Verification mode the ``captcha_id`` is configured with on the server side."""
    static_path: str
    """SDK build the site is serving, e.g. ``/v4/static/v1.9.7-fc2ddc``."""
    pt: int | str
    """
    Protocol type. Controls whether encryption is applied and which algorithm is used:
    - `0` → no encryption; the plaintext is directly returned via `urlsafe_encode`.
    - `1` → uses AES + RSA hybrid encryption.
    - `2` → uses SM4 + SM2 hybrid encryption.
    """
    language: NotRequired[str]


class AiPayload(BasePayload):
    captcha_type: Literal['ai']


class SlidePayload(BasePayload):
    captcha_type: Literal['slide']
    bg: bytes
    slice: bytes
    ypos: int


class SvgPayload(BasePayload):
    captcha_type: Literal['svg_seed', 'svg_icon']
    question_path: str
    answer_path: bytes


class MatchPayload(BasePayload):
    captcha_type: Literal['match', 'winlinze']
    ques: list[list[int]]


class WordPayload(BasePayload):
    captcha_type: Literal['word']
    imgs: bytes
    ques: list[bytes]


class IconPayload(BasePayload):
    captcha_type: Literal['icon']
    imgs: bytes
    ques: list[bytes]
    icon_type: NotRequired[IconType]


ClickPayload = IconPayload | WordPayload


class NinePayload(BasePayload):
    captcha_type: Literal['nine']
    imgs: bytes
    ques: list[bytes]
    nine_nums: int


class ImagePayload(BasePayload):
    captcha_type: Literal['phrase', 'space', 'pencil']
    imgs: bytes


class VoicePayload(BasePayload):
    captcha_type: Literal['voice']
    voice_path: str
    voice_audio: bytes


class CanvasPayload(BasePayload):
    captcha_type: Literal['canvas']
    question_path: str
    answer_path: dict[str, Any]


WPayload = (
    AiPayload
    | CanvasPayload
    | SlidePayload
    | SvgPayload
    | MatchPayload
    | ClickPayload
    | NinePayload
    | ImagePayload
    | VoicePayload
)


class Seccode(TypedDict):
    captcha_id: str
    lot_number: str
    pass_token: str
    gen_time: str
    captcha_output: str
    userInfo: NotRequired[str]


VerifyResult = Literal['success', 'fail', 'continue', 'forbidden']
"""``/verify`` ``result`` values recognised by the client SDK; anything else is an error."""


class _VerifyDataBase(TypedDict):
    lot_number: str
    fail_count: int
    score: str
    payload: str
    process_token: str
    payload_protocol: int


class VerifyDataSuccess(_VerifyDataBase):
    result: Literal['success']
    seccode: Seccode


class VerifyDataFail(_VerifyDataBase):
    result: Literal['fail', 'forbidden', 'continue']


VerifyData = VerifyDataSuccess | VerifyDataFail


class VerifyResponse(TypedDict):
    status: str
    data: VerifyData


class Encryption(Enum):
    NONE = 0
    AES_RSA = 1
    SM4_SM2 = 2


class TimezoneConfig(TypedDict):
    """Timezone payload."""

    name: str
    """IANA timezone name, e.g. ``"Asia/Shanghai"``."""
    offset: int
    """Minutes east of UTC (``480`` for ``"Asia/Shanghai"``). Not inferred from ``name``."""


DEFAULT_TZ: TimezoneConfig = {'name': 'Asia/Shanghai', 'offset': 480}


@dataclass(frozen=True, slots=True)
class AndroidConfig:
    """Android host app info required when ``client_type='android'``."""

    app: str
    pkg_name: str
    pkg_sign: str
    app_version: str
    build: str
    sdk_version: str = '1.8.13'
    extra_info: dict[str, Any] | None = None
    preset: DevicePreset | None = None


@dataclass(frozen=True, slots=True)
class WebConfig:
    """Web GeeGuard options; all fields have sensible defaults."""

    page_url: str | None = None
    locale: Locale = Locale.ZH_CN
    preset: WebPreset | None = None
    local_id: str | None = None
    uid: str | None = None


class GeetestOptions(TypedDict, total=False):
    captcha_id: Required[str]
    risk_type: RiskType | str
    """Risk type or signed string (``'<type>|<ts>|<nonce>|<hmac>'``), default ``'ai'``."""
    client_type: ClientType
    challenge: str
    lang: Lang
    """ Language, default ``"zh"`` """
    locale: Locale
    """Client locale (timezone + languages); defaults to ``Locale.ZH_CN``."""
    tz: TimezoneConfig
    """Deprecated: use ``locale`` instead."""
    user_info: str
    track_enable: bool
    """
    Whether to enable tracking.

    When enabled, Geetest will collect and submit interaction/tracking data
    (e.g., mouse movement, click, and timing traces) during the verification
    process.

    Implementation note:
    - In Geetest 1.9.7, additional parameters for tracking were observed.
    - The latest production version has been reverted to 1.9.6, so those
      additional parameters are not used in the current implementation.
    - When omitted, the value recorded for the build the site serves is used
      (see ``data/*-config.json``).
    """

    voice: bool
    """ Whether to use voice verification """
    seed: NotRequired[str | int]
    """ Seed for deterministic device preset, UA, emulation, ``ce``, and ``GeeToken`` """
    android: AndroidConfig
    """ Android host app info; required when ``client_type='android'`` """
    client_options: ClientConfig
    """ wreq.Client config dict """
    pt: Encryption | None
    """
    Encryption mode.

    - If `None` (default): the encryption mode is **automatically determined by the internal logic**
    - If set to a specific `Encryption` value (`NONE`, `AES_RSA`, or `SM4_SM2`): forces that mode,
    overriding the internal decision.

    Note:
    - `Encryption.NONE` means no encryption (direct `urlsafe_encode`).
    - `Encryption.AES_RSA` and `Encryption.SM4_SM2` enable hybrid encryption.
    """
    api_url: str
    """ Geetest API base URL, default ``Geetest.BASE_URL`` """
    static_url: str
    """ Geetest static resource base URL, default ``Geetest.IMG_BASE`` """


AiSolver = Callable[[], None]
"""ai: no-op placeholder, never invoked."""
SlideSolver = Callable[[bytes, bytes, int], int]
"""slide: (bg, slice, ypos) -> setLeft px"""
SvgSolver = Callable[[str, str | bytes], SvgGridPos]
"""svg_seed/svg_icon: (question_path, answer_path) -> (frame, (row, col))"""
MatchSolver = Callable[[list[list[int]]], CoordPair | None]
"""match/winlinze: (ques) -> swap pairs"""
ClickSolver = Callable[[bytes, list[bytes]], ClickPos]
"""word: (imgs, ques) -> normalized click coords (0~1, relative to image)"""
IconSolver = (
    Callable[[bytes, list[bytes]], ClickPos]
    | Callable[[bytes, list[bytes], IconType], ClickPos]
)
"""icon: (imgs, ques[, icon_type]) -> normalized click coords (0~1, relative to image)"""
NineSolver = Callable[[bytes, list[bytes], int], GridIndices]
"""nine: (imgs, ques, nine_nums) -> grid indices, 1-based"""
DrawSolver = Callable[[bytes], ClickPos | TracePoints]
"""phrase/space/pencil: (imgs) -> normalized click coords or trace points"""
VoiceSolver = Callable[[bytes, str, str], str]
"""voice: (voice_audio, lang, version) -> digit sequence"""
CanvasSolver = Callable[['ScenePacket | str'], 'CanvasAction']
"""canvas: (scene_packet | question_path) -> CanvasAction"""
