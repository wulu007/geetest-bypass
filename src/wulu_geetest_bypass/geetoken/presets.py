from dataclasses import dataclass
from random import Random


@dataclass(frozen=True, slots=True)
class DevicePreset:
    """真实 Android 机型画像预设"""

    platform: str  # ro.product.brand
    model: str  # ro.product.model
    os_version: str  # ro.build.version.release
    width: int  # 屏幕宽度 (px)
    height: int  # 屏幕高度 (px)
    gpa: int = 0  # Google Play 服务可用性


DEVICE_PRESETS: tuple[DevicePreset, ...] = (
    # 小米 / Redmi (国行)
    DevicePreset('Xiaomi', '23127PN0CC', '14', 1200, 2670, 0),  # Xiaomi 14
    DevicePreset('Xiaomi', '24129PN74C', '15', 1200, 2670, 0),  # Xiaomi 15
    DevicePreset('Xiaomi', '2211133C', '14', 1080, 2400, 0),  # Xiaomi 13
    DevicePreset('Redmi', '23049RAD8C', '14', 1080, 2400, 0),  # Redmi Note 12 Turbo
    DevicePreset('Redmi', '23113RKC6C', '14', 1440, 3200, 0),  # Redmi K70
    DevicePreset('Redmi', '24122RKC7C', '15', 1440, 3200, 0),  # Redmi K80
    DevicePreset('Redmi', '24117RK2CC', '15', 1440, 3200, 0),  # Redmi K80 Pro
    # OPPO / OnePlus (国行)
    DevicePreset('OPPO', 'PHZ110', '14', 1264, 2780, 0),  # OPPO Find X7
    DevicePreset('OPPO', 'PKB110', '15', 1256, 2760, 0),  # OPPO Find X8
    DevicePreset('OPPO', 'PJV110', '14', 1080, 2412, 0),  # OPPO Reno11
    DevicePreset('OnePlus', 'PJD110', '14', 1440, 3168, 0),  # OnePlus 12
    DevicePreset('OnePlus', 'PJZ110', '15', 1440, 3168, 0),  # OnePlus 13
    # vivo / iQOO (国行)
    DevicePreset('vivo', 'V2309A', '14', 1260, 2800, 0),  # vivo X100
    DevicePreset('vivo', 'V2405A', '15', 1260, 2800, 0),  # vivo X200
    DevicePreset('vivo', 'V2324A', '14', 1260, 2800, 0),  # iQOO 12
    DevicePreset('vivo', 'V2408A', '15', 1440, 3168, 0),  # iQOO 13
    # 三星 / Google (含 GMS，三星改为国际版后缀及常见分辨率)
    DevicePreset('samsung', 'SM-S918B', '14', 1440, 3088, 1),  # Galaxy S23 Ultra
    DevicePreset('samsung', 'SM-S928B', '14', 1440, 3120, 1),  # Galaxy S24 Ultra
    DevicePreset('google', 'Pixel 8', '14', 1080, 2400, 1),  # Pixel 8
    DevicePreset('google', 'Pixel 9 Pro', '15', 1280, 2856, 1),  # Pixel 9 Pro
)


_registered_presets: list[DevicePreset] = list(DEVICE_PRESETS)


def get_device_presets() -> tuple[DevicePreset, ...]:
    """获取当前已注册的全部机型预设"""
    return tuple(_registered_presets)


def register_device_preset(
    *presets: DevicePreset,
    replace: bool = False,
) -> None:
    """注册自定义机型预设到全局默认池

    Args:
        *presets: 要添加或替换的 `DevicePreset` 实例。
        replace: 为 True 时替换现有预设池；为 False 时追加到末尾。
    """
    if replace:
        if not presets:
            raise ValueError('At least one preset is required when replace=True')
        _registered_presets[:] = presets
        return
    _registered_presets.extend(presets)


def pick_device_preset(seed: Random | str | int | None = None) -> DevicePreset:
    """按 seed 或 Random 实例从真实机型预设池中抽取一条设备画像"""
    rand = seed if isinstance(seed, Random) else Random(seed)
    return rand.choice(_registered_presets)
