"""客户端区域与语言指纹（timezone、languages、Accept-Language）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, Final
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_FALLBACK_TZ_OFFSETS: Final[dict[str, int]] = {
    'UTC': 0,
    'Etc/UTC': 0,
    'Asia/Shanghai': 480,
    'Asia/Hong_Kong': 480,
    'Asia/Taipei': 480,
    'Asia/Tokyo': 540,
    'Asia/Seoul': 540,
    'Asia/Singapore': 480,
    'Europe/London': 0,
    'Europe/Berlin': 60,
    'Europe/Paris': 60,
    'America/New_York': -300,
    'America/Chicago': -360,
    'America/Denver': -420,
    'America/Los_Angeles': -480,
}


def resolve_timezone(timezone: str, offset: int | None = None) -> tuple[str, int]:
    """解析 IANA 时区名为 `(name, offset_minutes)`；显式提供 `offset` 时直接采用。"""
    if offset is not None:
        return timezone, offset

    try:
        delta = ZoneInfo(timezone).utcoffset(datetime.now())
        if delta is not None:
            return timezone, int(delta.total_seconds() // 60)
    except ZoneInfoNotFoundError:
        pass
    return timezone, _FALLBACK_TZ_OFFSETS.get(timezone, 480)


@dataclass(frozen=True, slots=True)
class Locale:
    """客户端时区与语言偏好模型。"""

    timezone: str = 'Asia/Shanghai'
    languages: tuple[str, ...] = ('zh-CN', 'zh', 'en')
    offset: int | None = None

    ZH_CN: ClassVar[Locale]
    ZH_HK: ClassVar[Locale]
    ZH_TW: ClassVar[Locale]
    EN_US: ClassVar[Locale]
    EN_GB: ClassVar[Locale]
    EN_SG: ClassVar[Locale]
    JA_JP: ClassVar[Locale]
    KO_KR: ClassVar[Locale]
    DE_DE: ClassVar[Locale]
    FR_FR: ClassVar[Locale]
    ZH: ClassVar[Locale]
    EN: ClassVar[Locale]
    JA: ClassVar[Locale]
    KO: ClassVar[Locale]
    DE: ClassVar[Locale]
    FR: ClassVar[Locale]

    @property
    def tz_info(self) -> tuple[str, int]:
        return resolve_timezone(self.timezone, self.offset)

    @property
    def tz_dict(self) -> dict[str, Any]:
        name, offset = self.tz_info
        return {'name': name, 'offset': offset}

    @property
    def lang_primary(self) -> str:
        return self.languages[0] if self.languages else 'zh-CN'

    @property
    def accept_language(self) -> str:
        langs = self.languages or ('zh-CN', 'zh', 'en')
        parts = [langs[0]]
        for idx, lang in enumerate(langs[1:], start=1):
            q = max(0.1, round(1.0 - idx * 0.1, 1))
            parts.append(f'{lang};q={q:.1f}')
        return ','.join(parts)


Locale.ZH_CN = Locale('Asia/Shanghai', ('zh-CN', 'zh', 'en'))
Locale.ZH_HK = Locale('Asia/Hong_Kong', ('zh-HK', 'zh-TW', 'zh', 'en'))
Locale.ZH_TW = Locale('Asia/Taipei', ('zh-TW', 'zh', 'en'))
Locale.EN_US = Locale('America/New_York', ('en-US', 'en'))
Locale.EN_GB = Locale('Europe/London', ('en-GB', 'en'))
Locale.EN_SG = Locale('Asia/Singapore', ('en-SG', 'en'))
Locale.JA_JP = Locale('Asia/Tokyo', ('ja-JP', 'ja', 'en'))
Locale.KO_KR = Locale('Asia/Seoul', ('ko-KR', 'ko', 'en'))
Locale.DE_DE = Locale('Europe/Berlin', ('de-DE', 'de', 'en'))
Locale.FR_FR = Locale('Europe/Paris', ('fr-FR', 'fr', 'en'))

Locale.ZH = Locale.ZH_CN
Locale.EN = Locale.EN_US
Locale.JA = Locale.JA_JP
Locale.KO = Locale.KO_KR
Locale.DE = Locale.DE_DE
Locale.FR = Locale.FR_FR
