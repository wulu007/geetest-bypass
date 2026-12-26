"""桌面 Web 浏览器身份、UA 与平台特征指纹模型。"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Any

CHROME_VERSIONS: tuple[int, ...] = tuple(range(140, 148))

CHROMIUM_BRANCHES: dict[int, int] = {
    140: 7339,
    141: 7390,
    142: 7444,
    143: 7499,
    144: 7559,
    145: 7615,
    146: 7670,
    147: 7725,
}

_GREASE_CHARS: tuple[str, ...] = (' ', '(', ':', '-', '.', '/', ')', ';', '=', '?', '_')
_GREASE_VERSIONS: tuple[str, ...] = ('8', '99', '24')
SEC_CH_UA_ORDERS: tuple[tuple[int, int, int], ...] = (
    (1, 2, 0),
    (2, 0, 1),
    (0, 1, 2),  # 158 % 6 == 2 -> [Chromium, GREASE, Brand]
    (2, 1, 0),  # 147 % 6 == 3 -> [Brand, GREASE, Chromium]
    (0, 2, 1),
    (1, 0, 2),
)


@dataclass(slots=True)
class WebIdentity:
    chrome_version: str = '145.0.7615.100'
    browser_name: str = 'Chrome'
    platform: str = 'Win32'
    os_name: str = 'Windows'
    os_version: str = '10'
    platform_version: str = '19.0.0'
    vendor: str = 'Google Inc.'
    product_sub: str = '20030107'
    oscpu: str | None = None
    cpu_class: str | None = None

    @property
    def major(self) -> str:
        return self.chrome_version.split('.', 1)[0]

    @property
    def reduced_version(self) -> str:
        return f'{self.major}.0.0.0'

    @property
    def ua(self) -> str:
        token = (
            f'Chrome/{self.reduced_version} Safari/537.36'
            if self.browser_name == 'Chrome'
            else f'Chrome/{self.reduced_version} Safari/537.36 Edg/{self.reduced_version}'
        )
        return (
            f'Mozilla/5.0 ({self.os_name} NT {self.os_version}.0; Win64; x64) '
            f'AppleWebKit/537.36 (KHTML, like Gecko) {token}'
        )

    @property
    def ua_parsed(self) -> dict[str, Any]:
        return {
            'browser': {
                'name': self.browser_name,
                'version': self.reduced_version,
                'major': self.major,
            },
            'device': {},
            'engine': {'name': 'Blink', 'version': self.reduced_version},
            'os': {'name': self.os_name, 'version': self.os_version},
        }

    @property
    def ua_data(self) -> dict[str, Any]:
        major_int = int(self.major)
        brand = 'Google Chrome' if self.browser_name == 'Chrome' else 'Microsoft Edge'
        grease_brand = f'Not{_GREASE_CHARS[major_int % 11]}A{_GREASE_CHARS[(major_int + 1) % 11]}Brand'
        grease_ver = _GREASE_VERSIONS[major_int % 3]
        order = SEC_CH_UA_ORDERS[major_int % 6]

        brands_pool = (
            {'brand': 'Chromium', 'version': self.major},
            {'brand': grease_brand, 'version': grease_ver},
            {'brand': brand, 'version': self.major},
        )
        full_pool = (
            {'brand': 'Chromium', 'version': self.chrome_version},
            {'brand': grease_brand, 'version': f'{grease_ver}.0.0.0'},
            {'brand': brand, 'version': self.chrome_version},
        )
        return {
            'st': 0,
            'brands': [brands_pool[i] for i in order],
            'mobile': False,
            'platform': self.os_name,
            'architecture': 'x86',
            'bitness': '64',
            'formFactors': ['Desktop'],
            'fullVersionList': [full_pool[i] for i in order],
            'model': '',
            'platformVersion': self.platform_version,
            'wow64': False,
        }


def pick_web_identity(
    seed: Random | str | int | None = None,
    *,
    chrome_version: str | int | None = None,
    browser_name: str | None = None,
) -> WebIdentity:
    """按 `seed` 确定性生成桌面端 `WebIdentity`。"""
    rand = seed if isinstance(seed, Random) else Random(seed)
    if isinstance(chrome_version, str) and '.' in chrome_version:
        ver = chrome_version
    else:
        major = (
            rand.choice(CHROME_VERSIONS)
            if chrome_version is None
            else int(chrome_version)
        )
        branch = CHROMIUM_BRANCHES.get(major, 7339 + (major - 140) * 55)
        ver = f'{major}.0.{branch}.{rand.randint(10, 220)}'
    browser = browser_name or rand.choice(('Chrome', 'Edge'))
    return WebIdentity(chrome_version=ver, browser_name=browser)
