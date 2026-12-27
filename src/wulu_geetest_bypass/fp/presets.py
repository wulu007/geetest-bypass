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
    manufacturer: str = ''  # ro.product.manufacturer
    product: str = ''  # ro.product.name / 设备代号
    soc: str = ''  # ro.board.platform / ro.soc.model
    hardware: str = ''  # ro.hardware
    build_id: str = ''  # ro.build.id
    build_display: str = ''  # ro.build.display.id
    build_utc: int = 0  # ro.build.date.utc
    build_host: str = ''  # ro.build.host
    fingerprint: str = ''  # ro.product.build.fingerprint
    modem: str = ''  # gsm.version.baseband
    sensors: tuple[str, ...] = ()  # 真实硬件传感器列表
    battery_capacity: int | float = (
        5000  # 电池容量 mAh (PowerProfile.getBatteryCapacity)
    )


DEVICE_PRESETS: tuple[DevicePreset, ...] = (
    # ==================== 小米 / Redmi (国行) ====================
    # Xiaomi 14
    DevicePreset(
        'Xiaomi',
        '23127PN0CC',
        '14',
        1200,
        2670,
        0,
        'Adreno (TM) 750',
        battery_capacity=4610,
        manufacturer='Xiaomi',
        product='houji',
        soc='pineapple',
        hardware='qcom',
        build_id='AP31.240322.016',
        build_display='AP31.240322.016',
        build_utc=1715263146,
        build_host='pangu-build-component-system-105244-gvl8x-h8031-4j9m8',
        fingerprint='Xiaomi/houji/houji:14/AP31.240322.016/24.5.10:user/release-keys',
        modem='MPSS.DE.5.0-CN-b1c6035bff,MPSS.DE.5.0-CN-b1c6035bff',
        sensors=(
            'STMicro|lsm6dso Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dso Gyroscope Nonwakeup',
            'ams|TCS3720ALSPRX Ambient Light Sensor Nonwakeup',
            'BOSCH|bosch_bmp5 Barometer Nonwakeup',
        ),
    ),
    # Xiaomi 15
    DevicePreset(
        'Xiaomi',
        '24129PN74C',
        '15',
        1200,
        2670,
        0,
        'Adreno (TM) 830',
        battery_capacity=5400,
        manufacturer='Xiaomi',
        product='dada',
        soc='sun',
        hardware='qcom',
        build_id='AQ3A.240812.002',
        build_display='AQ3A.240812.002',
        build_utc=1735016594,
        build_host='pangu-build-component-system-401971-cvmvr-35xhv-jzx8t',
        fingerprint='Xiaomi/dada/dada:15/AQ3A.240812.002/OS2.0.101.0.VOCCNXM:user/release-keys',
        modem='MPSS.DE.7.0-CN-e33455638a,MPSS.DE.7.0-CN-e33455638a',
        sensors=(
            'STMicro|lsm6dsv Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dsv Gyroscope Nonwakeup',
            'ams|TCS3720ALSPRX Ambient Light Sensor Nonwakeup',
            'goertek|spl07 Barometer Nonwakeup',
        ),
    ),
    # Xiaomi 13
    DevicePreset(
        'Xiaomi',
        '2211133C',
        '14',
        1080,
        2400,
        0,
        'Adreno (TM) 740',
        battery_capacity=4500,
        manufacturer='Xiaomi',
        product='fuxi',
        soc='kalama',
        hardware='qcom',
        build_id='AQ3A.240912.001',
        build_display='AQ3A.240912.001',
        build_utc=1740145297,
        build_host='pangu-build-component-system-501465-18616-x3xcl-wlvq9',
        fingerprint='Xiaomi/fuxi/fuxi:15/AQ3A.240912.001/OS2.0.100.0.VMCMIXM:user/release-keys',
        modem='MPSS.DE.3.0.c1-CN-Sep 17 2025-02:51:39,MPSS.DE.3.0.c1-CN-Sep 17 2025-02:51:39',
        sensors=(
            'BOSCH|bmi26x Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'BOSCH|bmi26x Gyroscope Nonwakeup',
            'ams|TCS3720ALSPRX Ambient Light Sensor Nonwakeup',
        ),
    ),
    # Redmi Note 12 Turbo
    DevicePreset(
        'Redmi',
        '23049RAD8C',
        '14',
        1080,
        2400,
        0,
        'Adreno (TM) 725',
        manufacturer='Xiaomi',
        product='marble',
        soc='taro',
        hardware='qcom',
        build_id='AQ3A.241006.001',
        build_display='AQ3A.241006.001',
        build_utc=1749610990,
        build_host='pangu-build-component-system-124393-p7bb3-fh6sb-p3nz4',
        fingerprint='Xiaomi/marble/marble:15/AQ3A.241006.001/OS2.0.201.0.VMRCNXM:user/release-keys',
        modem='MPSS.DE.2.0.c1-GLB-May 19 2026-07:13:14,MPSS.DE.2.0.c1-GLB-May 19 2026-07:13:14',
        sensors=(
            'BOSCH|bmi26x Accelerometer Nonwakeup',
            'QST|qmc630x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'BOSCH|bmi26x Gyroscope Nonwakeup',
            'ams|tcs3701 Ambient Light Sensor Nonwakeup',
        ),
    ),
    # Redmi K70
    DevicePreset(
        'Redmi',
        '23113RKC6C',
        '14',
        1440,
        3200,
        0,
        'Adreno (TM) 740',
        dpr=3.5,
        manufacturer='Xiaomi',
        product='vermeer',
        soc='kalama',
        hardware='qcom',
        build_id='AQ3A.240912.001',
        build_display='AQ3A.240912.001',
        build_utc=1731333593,
        build_host='pangu-build-component-system-315621-07k8g-bgrtr-57jhd',
        fingerprint='Xiaomi/vermeer/vermeer:15/AQ3A.240912.001/OS2.0.0.14.VNKCNXM:user/release-keys',
        modem='MPSS.DE.3.0.c1-CN-Sep 24 2025-14:30:43,MPSS.DE.3.0.c1-CN-Sep 24 2025-14:30:43',
        sensors=(
            'STMicro|lsm6dsv Accelerometer Nonwakeup',
            'QST|qmc630x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dsv Gyroscope Nonwakeup',
            'ams|TCS3720ALSPRX Ambient Light Sensor Nonwakeup',
        ),
    ),
    # Redmi K80
    DevicePreset(
        'Redmi',
        '24122RKC7C',
        '15',
        1440,
        3200,
        0,
        'Adreno (TM) 750',
        dpr=3.5,
        battery_capacity=6550,
        manufacturer='Xiaomi',
        product='miro',
        soc='sun',
        hardware='qcom',
        build_id='AQ3A.240829.003',
        build_display='AQ3A.240829.003',
        build_utc=1735029637,
        build_host='pangu-build-component-system-398197-3hrfd-whslj-g44d6',
        fingerprint='Redmi/miro/miro:15/AQ3A.240829.003/OS2.0.102.0.VOMCNXM:user/release-keys',
        modem='MPSS.DE.7.0-CN-8605dbb173,MPSS.DE.7.0-CN-8605dbb173',
        sensors=(
            'STMicro|lsm6dsv Accelerometer Nonwakeup',
            'QST|qmc630x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dsv Gyroscope Nonwakeup',
            'sensortek|stk3bfx Ambient Light Sensor Nonwakeup',
        ),
    ),
    # Redmi K80 Pro
    DevicePreset(
        'Redmi',
        '24117RK2CC',
        '15',
        1440,
        3200,
        0,
        'Adreno (TM) 830',
        dpr=3.5,
        battery_capacity=6000,
        manufacturer='Xiaomi',
        product='zorn',
        soc='pineapple',
        hardware='qcom',
        build_id='AQ3A.240829.003',
        build_display='AQ3A.240829.003',
        build_utc=1735035367,
        build_host='pangu-build-component-system-402148-kcmg8-ljp15-6v3pf',
        fingerprint='Redmi/zorn/zorn:15/AQ3A.240829.003/OS2.0.101.0.VOKCNXM:user/release-keys',
        modem='MPSS.DE.5.0-CN-6ef8d56906,MPSS.DE.5.0-CN-6ef8d56906',
        sensors=(
            'STMicro|lsm6dsv Accelerometer Nonwakeup',
            'QST|qmc630x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dsv Gyroscope Nonwakeup',
            'sensortek|stk3bfx Ambient Light Sensor Nonwakeup',
        ),
    ),
    # ==================== OPPO / OnePlus (国行) ====================
    # OPPO Find X7
    DevicePreset(
        'OPPO',
        'PHZ110',
        '14',
        1264,
        2780,
        0,
        'Mali-G720-Immortalis MC12',
        manufacturer='OPPO',
        product='PHZ110',
        soc='mt6989',
        hardware='mt6989',
        modem='M_V3_P10,M_V3_P10',
        sensors=(
            'BOSCH|bmi2xy Accelerometer',
            'AKM|akm09918 Magnetometer',
            'OPLUS|Orientation',
            'BOSCH|bmi2xy Gyroscope',
            'AMS|OPLUS tcs3720 Light',
        ),
    ),
    # OPPO Find X8
    DevicePreset(
        'OPPO',
        'PKB110',
        '15',
        1256,
        2760,
        0,
        'Mali-G925-Immortalis MC12',
        battery_capacity=5630,
        manufacturer='OPPO',
        product='PKB110',
        soc='mt6991',
        hardware='mt6991',
        modem='M_V3_P10,M_V3_P10',
        sensors=(
            'BOSCH|bmi2xy Accelerometer',
            'AKM|akm09919 Magnetometer',
            'OPLUS|Orientation',
            'BOSCH|bmi2xy Gyroscope',
            'AMS|OPLUS tcs3743 Light',
        ),
    ),
    # OPPO Reno11
    DevicePreset(
        'OPPO',
        'PJV110',
        '14',
        1080,
        2412,
        0,
        'Mali-G610 MC6',
        battery_capacity=4800,
        manufacturer='OPPO',
        product='PJV110',
        soc='mt6895',
        hardware='mt6895',
        modem='M_V3_P10,M_V3_P10',
        sensors=(
            'BOSCH|bmi2xy Accelerometer',
            'MEMSIC|mmc5603 Magnetometer',
            'OPLUS|Orientation',
            'BOSCH|bmi2xy Gyroscope',
            'AMS|OPLUS tcs3720 Light',
        ),
    ),
    # OnePlus 12
    DevicePreset(
        'OnePlus',
        'PJD110',
        '14',
        1440,
        3168,
        0,
        'Adreno (TM) 750',
        dpr=3.5,
        battery_capacity=5400,
        manufacturer='OnePlus',
        product='PJD110',
        soc='pineapple',
        hardware='qcom',
        modem='MPSS.DE.5.0-02491-LANAI_GEN_PACK-1.60417.289,MPSS.DE.5.0-02491-LANAI_GEN_PACK-1.60417.289',
        sensors=(
            'BOSCH|bmi26x Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'OPLUS|orientation Nonwakeup',
            'BOSCH|bmi26x Gyroscope Nonwakeup',
            'ams|Aliased tcs3720 Ambient Light Sensor Nonwakeup',
        ),
    ),
    # OnePlus 13
    DevicePreset(
        'OnePlus',
        'PJZ110',
        '15',
        1440,
        3168,
        0,
        'Adreno (TM) 830',
        dpr=3.5,
        battery_capacity=6000,
        manufacturer='OnePlus',
        product='PJZ110',
        soc='sun',
        hardware='qcom',
        modem='Q_V1_P14,Q_V1_P14',
        sensors=(
            'BOSCH|bmi26x Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'OPLUS|orientation Nonwakeup',
            'BOSCH|bmi26x Gyroscope Nonwakeup',
            'ams|OPLUS tcs3720 Ambient Light Sensor Nonwakeup',
        ),
    ),
    # ==================== vivo / iQOO (国行) ====================
    # vivo X100
    DevicePreset(
        'vivo',
        'V2309A',
        '14',
        1260,
        2800,
        0,
        'Mali-G720-Immortalis MC12',
        manufacturer='vivo',
        product='PD2309',
        soc='mt6989',
        hardware='mt6989',
        modem='MOLY.NR16.R2.MP3.TC19.PR1.SP.V1.P218,MOLY.NR16.R2.MP3.TC19.PR1.SP.V1.P218',
        sensors=(
            'TDK|icm42631_acc',
            'MEMSIC|mmc5603',
            'MTK|ORIENTATION',
            'TDK|icm42631_gyro',
            'Sensortek|stk36c31_als',
        ),
    ),
    # vivo X200
    DevicePreset(
        'vivo',
        'V2405A',
        '15',
        1260,
        2800,
        0,
        'Mali-G925-Immortalis MC12',
        battery_capacity=5800,
        manufacturer='vivo',
        product='PD2405M',
        soc='mt6991',
        hardware='mt6991',
        modem='MOLY.NR17.R2.MP1.TC19.PR2.SP.V1.P97,MOLY.NR17.R2.MP1.TC19.PR2.SP.V1.P97',
        sensors=(
            'STMicro|lsm6dsvq_acc',
            'AKM|akm09919',
            'MTK|ORIENTATION',
            'STMicro|lsm6dsvq_gyro',
            'Goodix|gls6151c_als',
        ),
    ),
    # iQOO 12
    DevicePreset(
        'vivo',
        'V2324A',
        '14',
        1260,
        2800,
        0,
        'Adreno (TM) 750',
        manufacturer='vivo',
        product='PD2324',
        soc='mt6989',
        hardware='mt6989',
        modem='MOLY.NR16.R2.MP3.TC19.PR1.SP.V1.P232,MOLY.NR16.R2.MP3.TC19.PR1.SP.V1.P232',
        sensors=(
            'TDK|icm42631_acc',
            'MEMSIC|mmc5603',
            'MTK|ORIENTATION',
            'TDK|icm42631_gyro',
            'Sensortek|stk36c31_als',
        ),
    ),
    # iQOO 13
    DevicePreset(
        'vivo',
        'V2408A',
        '15',
        1440,
        3168,
        0,
        'Adreno (TM) 830',
        dpr=3.5,
        battery_capacity=6150,
        manufacturer='vivo',
        product='PD2408',
        soc='sun',
        hardware='qcom',
        modem='S.DE.7.0-02665.2-PAKALA_GEN_PACK-1.102998.196,S.DE.7.0-02665.2-PAKALA_GEN_PACK-1.102998.196',
        sensors=(
            'STMicro|lsm6dsvx Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'vivo|orientation Nonwakeup',
            'STMicro|vsen_gyro Gyroscope Nonwakeup',
            'goodix|gls6151c Ambient Light Sensor Nonwakeup',
        ),
    ),
    # ==================== 三星 / Google  ====================
    # Galaxy S23 Ultra
    DevicePreset(
        'samsung',
        'SM-S918B',
        '14',
        1440,
        3088,
        1,
        'Adreno (TM) 740',
        dpr=3.5,
        manufacturer='samsung',
        product='dm3qksx',
        soc='kalama',
        hardware='qcom',
        build_id='UP1A.231005.007',
        build_display='UP1A.231005.007.S918NKSU4CXI1',
        build_utc=1726902027,
        build_host='21DK7B22',
        fingerprint='samsung/dm3qksx/dm3q:14/UP1A.231005.007/S918NKSU4CXI1:user/release-keys',
        modem='S918BXXU9FZDP,S918BXXU9FZDP',
        sensors=(
            'STMicroelectronics|LSM6DSO Accelerometer',
            'AKM|AK09918 Magnetometer',
            'Samsung Electronics|Orientation Sensor',
            'STMicroelectronics|LSM6DSO Gyroscope',
            'AMS|TMD4913 Light Sensor',
            'STMicroelectronics|LPS22HH Barometer',
        ),
    ),
    # Galaxy S24 Ultra
    DevicePreset(
        'samsung',
        'SM-S928B',
        '14',
        1440,
        3120,
        1,
        'Adreno (TM) 750',
        dpr=3.5,
        manufacturer='samsung',
        product='e3qxxx',
        soc='pineapple',
        hardware='qcom',
        build_id='UP1A.231005.007',
        build_display='UP1A.231005.007.S928BXXS4AXKA',
        build_utc=1732251023,
        build_host='21DJ6C21',
        fingerprint='samsung/e3qxxx/e3q:14/UP1A.231005.007/S928BXXS4AXKA:user/release-keys',
        modem='SS.AT.4.3.c5-00165-SM6150_GEN_PACK-1.35003.12,SS.AT.4.3.c5-00165-SM6150_GEN_PACK-1.35003.12',
        sensors=(
            'STMicroelectronics|LSM6DSV Accelerometer',
            'AKM|AK09918 Magnetometer',
            'Samsung Electronics|Orientation Sensor',
            'STMicroelectronics|LSM6DSV Gyroscope',
            'SensorTek|STK33F11 Light Sensor',
            'STMicroelectronics|LPS22DF Barometer',
        ),
    ),
    # Pixel 8
    DevicePreset(
        'google',
        'Pixel 8',
        '14',
        1080,
        2400,
        1,
        'Mali-G715',
        9,
        2.625,
        battery_capacity=4575,
        manufacturer='Google',
        product='shiba',
        soc='zuma',
        hardware='shiba',
        build_id='AP2A.240605.024',
        build_display='AP2A.240605.024',
        build_utc=1716016212,
        build_host='r-82b05a39f2cf359a-z8kw',
        fingerprint='google/shiba/shiba:14/AP2A.240605.024/11860263:user/release-keys',
        modem='g5300i-260728-260806-B-16025597,g5300i-260728-260806-B-16025597',
        sensors=(
            'TDK-Invensense|ICM45631 Accelerometer',
            'Memsic|MMC56X3X Magnetometer',
            'Google|Orientation',
            'TDK-Invensense|ICM45631 Gyroscope',
            'AMS|TMD3719 Ambient Light',
            'TDK-Invensense|ICP20100 Pressure',
        ),
    ),
    # Pixel 9 Pro
    DevicePreset(
        'google',
        'Pixel 9 Pro',
        '15',
        1280,
        2856,
        1,
        'Mali-G715',
        battery_capacity=4700,
        manufacturer='Google',
        product='caiman',
        soc='zumapro',
        hardware='caiman',
        build_id='AD1A.240530.047',
        build_display='AD1A.240530.047',
        build_utc=1721965794,
        build_host='r-5ed19c9f6e4ddbc5-vcpd',
        fingerprint='google/caiman/caiman:14/AD1A.240530.047/12143574:user/release-keys',
        modem='g5400c-260604-260807-B-16035863,g5400c-260604-260807-B-16035863',
        sensors=(
            'TDK-Invensense|ICM45631 Accelerometer',
            'Memsic|MMC5616 Magnetometer',
            'Google|Orientation',
            'TDK-Invensense|ICM45631 Gyroscope',
            'AMS|TMD3733 Ambient Light',
            'TDK-Invensense|ICP20100 Pressure',
        ),
    ),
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
