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
    gpu: str = ''  # WebGL GPU 渲染器 (UNMASKED_RENDERER_WEBGL)
    cores: int = 8  # CPU 核心数 (navigator.hardwareConcurrency)
    dpr: float = 3.0  # 设备像素比 (window.devicePixelRatio)


DEVICE_PRESETS: tuple[DevicePreset, ...] = (
    # ==================== 小米 / Redmi (国行) ====================
    # Xiaomi 14
    DevicePreset('Xiaomi', '23127PN0CC', '14', 1200, 2670, 0, 'Adreno (TM) 750'),
    # Xiaomi 15
    DevicePreset('Xiaomi', '24129PN74C', '15', 1200, 2670, 0, 'Adreno (TM) 830'),
    # Xiaomi 13
    DevicePreset('Xiaomi', '2211133C', '14', 1080, 2400, 0, 'Adreno (TM) 740'),
    # Redmi Note 12 Turbo
    DevicePreset('Redmi', '23049RAD8C', '14', 1080, 2400, 0, 'Adreno (TM) 725'),
    # Redmi K70
    DevicePreset(
        'Redmi', '23113RKC6C', '14', 1440, 3200, 0, 'Adreno (TM) 740', dpr=3.5
    ),
    # Redmi K80
    DevicePreset(
        'Redmi', '24122RKC7C', '15', 1440, 3200, 0, 'Adreno (TM) 750', dpr=3.5
    ),
    # Redmi K80 Pro
    DevicePreset(
        'Redmi', '24117RK2CC', '15', 1440, 3200, 0, 'Adreno (TM) 830', dpr=3.5
    ),
    # ==================== OPPO / OnePlus (国行) ====================
    # OPPO Find X7
    DevicePreset('OPPO', 'PHZ110', '14', 1264, 2780, 0, 'Mali-G720-Immortalis MC12'),
    # OPPO Find X8
    DevicePreset('OPPO', 'PKB110', '15', 1256, 2760, 0, 'Mali-G925-Immortalis MC12'),
    # OPPO Reno11
    DevicePreset('OPPO', 'PJV110', '14', 1080, 2412, 0, 'Mali-G610 MC6'),
    # OnePlus 12
    DevicePreset('OnePlus', 'PJD110', '14', 1440, 3168, 0, 'Adreno (TM) 750', dpr=3.5),
    # OnePlus 13
    DevicePreset('OnePlus', 'PJZ110', '15', 1440, 3168, 0, 'Adreno (TM) 830', dpr=3.5),
    # ==================== vivo / iQOO (国行) ====================
    # vivo X100
    DevicePreset('vivo', 'V2309A', '14', 1260, 2800, 0, 'Mali-G720-Immortalis MC12'),
    # vivo X200
    DevicePreset('vivo', 'V2405A', '15', 1260, 2800, 0, 'Mali-G925-Immortalis MC12'),
    # iQOO 12
    DevicePreset('vivo', 'V2324A', '14', 1260, 2800, 0, 'Adreno (TM) 750'),
    # iQOO 13
    DevicePreset('vivo', 'V2408A', '15', 1440, 3168, 0, 'Adreno (TM) 830', dpr=3.5),
    # ==================== 三星 / Google  ====================
    # Galaxy S23 Ultra
    DevicePreset(
        'samsung', 'SM-S918B', '14', 1440, 3088, 1, 'Adreno (TM) 740', dpr=3.5
    ),
    # Galaxy S24 Ultra
    DevicePreset(
        'samsung', 'SM-S928B', '14', 1440, 3120, 1, 'Adreno (TM) 750', dpr=3.5
    ),
    # Pixel 8
    DevicePreset('google', 'Pixel 8', '14', 1080, 2400, 1, 'Mali-G715', 9, 2.625),
    # Pixel 9 Pro
    DevicePreset('google', 'Pixel 9 Pro', '15', 1280, 2856, 1, 'Mali-G715'),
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
