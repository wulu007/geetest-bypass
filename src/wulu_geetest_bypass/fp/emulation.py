# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

from random import Random

from wreq import Emulation, Platform, Profile

from .ua import CHROME_VERSIONS

_CHROME_PROFILE_ITEMS: tuple[tuple[Profile, int, str], ...] = tuple(
    (p, ver, browser)
    for browser in ('Chrome', 'Edge')
    for ver in CHROME_VERSIONS
    if (p := getattr(Profile, f'{browser}{ver}', None)) is not None
)
CHROME_PROFILES: tuple[Profile, ...] = tuple(p for p, _, _ in _CHROME_PROFILE_ITEMS)


def pick_emulation(
    platform: Platform = Platform.Windows,
    seed: Random | str | int | None = None,
    *,
    chrome_only: bool = False,
) -> tuple[Emulation, int]:
    """Pick an emulation profile paired with ``platform`` and return ``(emulation, chrome_major)``."""
    rand = seed if isinstance(seed, Random) else Random(seed)
    pool = (
        tuple(item for item in _CHROME_PROFILE_ITEMS if item[2] == 'Chrome')
        if chrome_only
        else _CHROME_PROFILE_ITEMS
    )
    profile, ver, _ = rand.choice(pool)
    return Emulation(profile, platform), ver


def random_emulation(
    platform: Platform = Platform.Windows,
    seed: Random | str | int | None = None,
) -> Emulation:
    """Pick a random modern Chrome/Edge profile paired with ``platform``."""
    return pick_emulation(platform, seed)[0]
