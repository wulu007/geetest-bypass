# Copyright (c) 2026 wulu007
# SPDX-License-Identifier: MIT

from random import Random

from wreq import Emulation, Platform, Profile

from .identity import WebIdentity, pick_web_identity


def emulation_for_identity(
    identity: WebIdentity,
    platform: Platform = Platform.Windows,
) -> Emulation:
    """Return the ``wreq.Emulation`` profile matching ``identity``."""
    profile = getattr(Profile, f'{identity.browser_name}{identity.major}', None)
    if profile is None:
        raise ValueError(
            f'Unsupported wreq profile for {identity.browser_name} {identity.major}'
        )
    return Emulation(profile, platform)


def pick_emulation(
    platform: Platform = Platform.Windows,
    seed: Random | str | int | None = None,
    *,
    chrome_only: bool = False,
) -> tuple[Emulation, int]:
    """Pick an emulation profile paired with ``platform`` and return ``(emulation, chrome_major)``."""
    identity = pick_web_identity(
        seed,
        browser_name='Chrome' if chrome_only else None,
    )
    return emulation_for_identity(identity, platform), int(identity.major)


def random_emulation(
    platform: Platform = Platform.Windows,
    seed: Random | str | int | None = None,
) -> Emulation:
    """Pick a random modern Chrome/Edge profile paired with ``platform``."""
    return pick_emulation(platform, seed)[0]
