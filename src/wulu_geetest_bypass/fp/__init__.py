from .ce import gen_ce
from .display import DESKTOP_RESOLUTIONS, WebDisplay, pick_web_display
from .emulation import emulation_for_identity, pick_emulation
from .geeid import gen_geeid
from .hardware import (
    DESKTOP_CORES,
    DESKTOP_MEMORY,
    WEBGL_RENDERERS,
    WebHardware,
    pick_web_hardware,
)
from .identity import WebIdentity, pick_web_identity
from .locale import Locale, resolve_timezone
from .presets import (
    DevicePreset,
    get_device_presets,
    pick_device_preset,
    register_device_preset,
)
from .ua import gen_android_sec_ch_ua, gen_dalvik_ua, gen_ua

__all__ = [
    'DESKTOP_CORES',
    'DESKTOP_MEMORY',
    'DESKTOP_RESOLUTIONS',
    'DevicePreset',
    'Locale',
    'WEBGL_RENDERERS',
    'WebDisplay',
    'WebHardware',
    'WebIdentity',
    'emulation_for_identity',
    'gen_android_sec_ch_ua',
    'gen_ce',
    'gen_dalvik_ua',
    'gen_geeid',
    'gen_ua',
    'get_device_presets',
    'pick_device_preset',
    'pick_emulation',
    'pick_web_display',
    'pick_web_hardware',
    'pick_web_identity',
    'register_device_preset',
    'resolve_timezone',
]
