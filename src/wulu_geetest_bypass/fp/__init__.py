from .ce import gen_ce
from .display import DESKTOP_RESOLUTIONS, WebDisplay, pick_web_display
from .emulation import pick_emulation
from .geeid import gen_geeid
from .presets import (
    DevicePreset,
    get_device_presets,
    pick_device_preset,
    register_device_preset,
)
from .ua import gen_android_sec_ch_ua, gen_dalvik_ua, gen_ua

__all__ = [
    'DESKTOP_RESOLUTIONS',
    'DevicePreset',
    'WebDisplay',
    'gen_android_sec_ch_ua',
    'gen_ce',
    'gen_dalvik_ua',
    'gen_geeid',
    'gen_ua',
    'get_device_presets',
    'pick_device_preset',
    'pick_emulation',
    'pick_web_display',
    'register_device_preset',
]
