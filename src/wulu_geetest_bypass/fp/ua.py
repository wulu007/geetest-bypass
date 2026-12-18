# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

from random import Random

from .presets import DevicePreset, pick_device_preset

CHROME_VERSIONS: tuple[int, ...] = tuple(range(140, 148))

_CHROMIUM_BRANCHES: dict[int, int] = {
    140: 7339,
    141: 7390,
    142: 7444,
    143: 7499,
    144: 7559,
    145: 7615,
    146: 7670,
    147: 7725,
}

_ANDROID_BUILDS: dict[str, dict[str, tuple[str, ...]]] = {
    'qcom': {
        '12': ('SKQ1.211006.001', 'SKQ1.211230.001'),
        '13': ('TKQ1.221114.001', 'TKQ1.220829.002'),
        '14': ('UKQ1.230917.001', 'UKQ1.231003.002', 'UKQ1.240624.001'),
        '15': ('AQ3A.240829.003', 'AQ3A.240912.001', 'AQ3A.241006.001'),
        '16': ('BQ2A.250605.031',),
    },
    'mtk': {
        '12': ('SP1A.210812.016',),
        '13': ('TP1A.220624.014', 'TP1A.220905.001'),
        '14': ('UP1A.231005.007', 'UP1A.231105.003'),
        '15': ('AP3A.240617.008', 'AP3A.240905.015'),
        '16': ('BP2A.250605.031',),
    },
    'google': {
        '13': ('TQ3A.230901.001', 'TP1A.221005.002'),
        '14': ('AP1A.240505.004', 'AP2A.240905.003', 'UD1A.231105.004'),
        '15': ('AP3A.241005.015', 'AP4A.241205.013', 'BP1A.250305.019'),
        '16': ('BP2A.250605.031',),
    },
}


def _pick_android_build(rand: Random, device: DevicePreset) -> str:
    if device.platform.lower() == 'google':
        pool = _ANDROID_BUILDS['google']
    elif 'Adreno' in device.gpu:
        pool = _ANDROID_BUILDS['qcom']
    else:
        pool = _ANDROID_BUILDS['mtk']
    builds = pool.get(device.os_version) or _ANDROID_BUILDS['mtk'].get(
        device.os_version, ('UP1A.231005.007',)
    )
    return rand.choice(builds)


_SEC_CH_UA_ORDERS: tuple[tuple[int, int, int], ...] = (
    (1, 2, 0),
    (2, 0, 1),
    (0, 1, 2),  # 158 % 6 == 2 -> [Chromium, GREASE, Brand]
    (2, 1, 0),  # 147 % 6 == 3 -> [Brand, GREASE, Chromium]
    (0, 2, 1),
    (1, 0, 2),
)


def _format_chrome_version(
    rand: Random,
    chrome_version: int | str | None,
    *,
    reduced: bool = True,
) -> str:
    if isinstance(chrome_version, str):
        return chrome_version
    major = rand.choice(CHROME_VERSIONS) if chrome_version is None else chrome_version
    if reduced:
        return f'{major}.0.0.0'
    branch = _CHROMIUM_BRANCHES.get(major, 7339 + (major - 140) * 55)
    patch = rand.randint(10, 220)
    return f'{major}.0.{branch}.{patch}'


def gen_android_sec_ch_ua(major: int) -> str:
    """Return an Android WebView ``Sec-Ch-Ua`` header matching Chromium ``major``."""
    grease_ver = '24' if major >= 150 else '8'
    items = (
        f'"Chromium";v="{major}"',
        f'"Not.A/Brand";v="{grease_ver}"',
        f'"Android WebView";v="{major}"',
    )
    order = _SEC_CH_UA_ORDERS[major % 6]
    return ', '.join(items[i] for i in order)


def gen_desktop_ua(
    seed: Random | str | int | None = None,
    *,
    chrome_version: int | str | None = None,
) -> str:
    """Return a Windows desktop Chrome User-Agent string."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    ver = _format_chrome_version(rand, chrome_version)
    return (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        f'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver} Safari/537.36'
    )


def gen_android_chrome_ua(
    seed: Random | str | int | None = None,
    *,
    chrome_version: int | str | None = None,
) -> str:
    """Return a UA-reduced Android Chrome User-Agent string."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    ver = _format_chrome_version(rand, chrome_version)
    return (
        'Mozilla/5.0 (Linux; Android 10; K) '
        f'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver} Mobile Safari/537.36'
    )


def gen_android_webview_ua(
    seed: Random | str | int | None = None,
    *,
    preset: DevicePreset | None = None,
    chrome_version: int | str | None = None,
    build: str | None = None,
) -> str:
    """Return an Android System WebView User-Agent string."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    device = preset or pick_device_preset(rand)
    ver = _format_chrome_version(rand, chrome_version, reduced=False)
    build_id = build or _pick_android_build(rand, device)
    return (
        f'Mozilla/5.0 (Linux; Android {device.os_version}; {device.model} Build/{build_id}; wv) '
        f'AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/{ver} Mobile Safari/537.36'
    )


def gen_ua(
    client_type: str = 'web',
    seed: Random | str | int | None = None,
    *,
    preset: DevicePreset | None = None,
    chrome_version: int | str | None = None,
) -> str:
    """Return a User-Agent string matching ``client_type``."""
    if preset is not None or client_type == 'android':
        return gen_android_webview_ua(
            seed, preset=preset, chrome_version=chrome_version
        )
    if client_type in ('web_mobile', 'h5'):
        return gen_android_chrome_ua(seed, chrome_version=chrome_version)
    return gen_desktop_ua(seed, chrome_version=chrome_version)


def gen_dalvik_ua(
    seed: Random | str | int | None = None,
    *,
    preset: DevicePreset | None = None,
) -> str:
    """Return a Dalvik/2.1.0 User-Agent for native Android HTTP clients."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    device = preset or pick_device_preset(rand)
    build_id = device.build_id or _pick_android_build(rand, device)
    return (
        f'Dalvik/2.1.0 (Linux; U; Android {device.os_version}; '
        f'{device.model} Build/{build_id})'
    )
