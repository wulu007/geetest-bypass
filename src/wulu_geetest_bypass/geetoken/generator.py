import base64
import hashlib
import os
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from random import Random
from typing import Any
from urllib.parse import quote_plus
from uuid import UUID

from .crypto import encrypt_geetoken, sign_content, sign_gid
from .model import (
    BatteryInfo,
    DeviceInfo,
    GeeToken,
    GidInfo,
    GuardDeviceInfo,
    GuardRiskInfo,
    RiskInfo,
)
from ..fp.presets import DevicePreset, pick_device_preset

_LAN_SUBNETS = ('192.168.1', '192.168.31', '192.168.0', '10.0.0')
_MIN_BOOT_CYCLE_MS = 3 * 86_400_000
_MAX_BOOT_CYCLE_MS = 14 * 86_400_000
_API_LEVELS = {
    '11': '30',
    '12': '31',
    '13': '33',
    '14': '34',
    '15': '35',
    '16': '36',
    '17': '37',
}
_BRAND_PROFILES: dict[str, dict[str, Any]] = {
    'xiaomi': {
        'man': 'Xiaomi',
        'rcgc': 'android-xiaomi',
        'soc': 'pineapple',
        'rh': 'qcom',
        'gvb': 'MPSS.DE.5.0-CN-00123-1',
        'rbh': 'pangu-build-component-system-892104-x82k1',
        'sensors': (
            'STMicro|lsm6dsv Accelerometer Nonwakeup',
            'akm|ak0991x Magnetometer Nonwakeup',
            'xiaomi|orientation  Nonwakeup',
            'STMicro|lsm6dsv Gyroscope Nonwakeup',
            'goodix|glsx Ambient Light Sensor Nonwakeup',
        ),
    },
    'oppo': {
        'man': 'OPPO',
        'rcgc': 'android-oppo',
        'soc': 'pineapple',
        'rh': 'qcom',
        'gvb': 'MPSS.DE.5.0-CN-00412-2',
        'rbh': 'dg02-pool-build-20419',
        'sensors': (
            'BOSCH|bmi2xy Accelerometer',
            'AKM|akm09918 Magnetometer',
            'OPLUS|Orientation',
            'BOSCH|bmi2xy Gyroscope',
            'AMS|OPLUS tcs3720 Light',
        ),
    },
    'vivo': {
        'man': 'vivo',
        'rcgc': 'android-vivo',
        'soc': 'pineapple',
        'rh': 'qcom',
        'gvb': 'MPSS.DE.5.0-CN-00308-1',
        'rbh': 'compiler-vivo-build-18231',
        'sensors': (
            'TDK|icm42631_acc',
            'MEMSIC|mmc5603',
            'MTK|ORIENTATION',
            'TDK|icm42631_gyro',
            'Sensortek|stk36c31_als',
        ),
    },
    'samsung': {
        'man': 'samsung',
        'rcgc': 'android-samsung-ss',
        'soc': 'pineapple',
        'rh': 'qcom',
        'gvb': 'S928BXXU2AXE4,S928BXXU2AXE4',
        'rbh': '21SWDD1008',
        'sensors': (
            'STMicroelectronics|LSM6DSV Accelerometer',
            'AKM|AK09918 Magnetometer',
            'Samsung Electronics|Orientation Sensor',
            'STMicroelectronics|LSM6DSV Gyroscope',
            'SensorTek|STK33F11 Light Sensor',
        ),
    },
    'google': {
        'man': 'Google',
        'rcgc': 'android-google',
        'soc': 'zuma',
        'rh': 'tensor',
        'gvb': 'g5300q-240308-240419-B-11730916',
        'rbh': 'abfarm-us-west1-c-0042',
        'sensors': (
            'TDK-Invensense|ICM45631 Accelerometer',
            'Memsic|MMC56X3X Magnetometer',
            'Google|Orientation',
            'TDK-Invensense|ICM45631 Gyroscope',
            'AMS|TMD3719 Ambient Light',
        ),
    },
}
_BRAND_ALIASES = {
    'redmi': 'xiaomi',
    'oneplus': 'oppo',
}


def _random_uuid4(rand: Random) -> str:
    return str(UUID(int=rand.getrandbits(128), version=4))


def _random_lan_ip(rand: Random, host_rand: Random | None = None) -> dict[str, str]:
    subnet = rand.choice(_LAN_SUBNETS)
    host = (host_rand or rand).randint(2, 250)
    return {'wlan0': f'{subnet}.{host}'}


def _derive_boot_state(seed: str | int, now_ms: int) -> tuple[int, str, int]:
    """按时间切片联动派生开机周期、boot_id 与递增 boot_time (ms)"""
    boot_rand = Random(f'{seed}:boot')
    cycle_ms = boot_rand.randint(_MIN_BOOT_CYCLE_MS, _MAX_BOOT_CYCLE_MS)
    offset_ms = boot_rand.randint(0, cycle_ms - 1)
    boot_epoch, elapsed_ms = divmod(now_ms + offset_ms, cycle_ms)
    boot_id = _random_uuid4(Random(f'{seed}:boot:{boot_epoch}'))
    return boot_epoch, boot_id, max(elapsed_ms, 1_000)


_CST = timezone(timedelta(hours=8))


def _format_cst_date(ts_sec: int) -> str:
    # UTC+8 CST format matching ro.build.date via RFC 2822 English names
    dt = datetime.fromtimestamp(ts_sec, _CST)
    wday, _, month, year, hms, _ = format_datetime(dt).split()
    return f'{wday[:-1]} {month} {dt.day:2d} {hms} CST {year}'


def gen_sat(
    seed: str | int,
    cur_ms: int,
    boot_epoch: int,
    boot_time: int,
    fit_sec: int,
) -> dict[str, str]:
    """生成一致的 `/proc` 与 `/sdcard/Android` stat 纳秒时间戳及 inode 字典"""
    boot_rand = Random(f'{seed}:sat:boot:{boot_epoch}')
    dev_rand = Random(f'{seed}:sat')
    cur_sec = cur_ms // 1000

    boot_ns = max(cur_ms - boot_time, 1_000_000) * 1_000_000 + boot_rand.randint(
        0, 999_999_999
    )
    boot_ino = boot_rand.randint(120_000_000, 180_000_000)
    storage_ns = dev_rand.randint(100_000_000_000_000, 200_000_000_000_000)
    storage_ino = dev_rand.randint(120, 220)

    # sam 与 saa stat 同一目录 /sdcard/Android/，必须共用同一个 inode
    sd_ino = dev_rand.randint(10_000, 10_200)
    saa_sec = fit_sec - dev_rand.randint(7 * 86_400, 90 * 86_400)
    sam_sec = dev_rand.randint(fit_sec, max(fit_sec, cur_sec))
    saa_ns = saa_sec * 1_000_000_000 + dev_rand.randint(0, 999_999_999)
    sam_ns = sam_sec * 1_000_000_000 + dev_rand.randint(0, 999_999_999)

    return {
        'b': f'{boot_ns}|{boot_ino}|m',
        's': f'{storage_ns}|{storage_ino}|a',
        'sam': f'{sam_ns}|{sd_ino}|m',
        'saa': f'{saa_ns}|{sd_ino}|a',
    }


def gen_battery(
    seed: str | int | None = None,
    *,
    preset: DevicePreset | None = None,
    now_ms: int | None = None,
    level: int | None = None,
    capacity: int | float | None = None,
) -> BatteryInfo:
    """生成一致的 Android 电池状态组"""
    seed = seed if seed is not None else os.urandom(16).hex()
    device_preset = preset or pick_device_preset(Random(seed))
    dev_rand = Random(f'{seed}:battery')

    raw_cap = capacity if capacity is not None else device_preset.battery_capacity
    cap: int | float = int(raw_cap) if float(raw_cap).is_integer() else raw_cap
    if level is not None:
        lvl = max(0, min(100, level))
    elif now_ms is not None:
        step_ms = dev_rand.randint(300_000, 480_000)
        offset = dev_rand.randint(0, 83)
        lvl = 98 - ((now_ms // step_ms + offset) % 84)
    else:
        lvl = dev_rand.randint(15, 98)

    mv_jitter = Random(f'{seed}:battery_mv').randint(-20, 20)
    voltage = max(3450, min(4480, 3550 + int(lvl * 8.0) + mv_jitter))

    return BatteryInfo(level=lvl, voltage=voltage, capacity=cap)


_CARRIER_NAMES: dict[str, str] = {
    '46000': '中国移动',
    '46002': '中国移动',
    '46004': '中国移动',
    '46007': '中国移动',
    '46008': '中国移动',
    '46001': '中国联通',
    '46006': '中国联通',
    '46009': '中国联通',
    '46003': '中国电信',
    '46005': '中国电信',
    '46011': '中国电信',
    '46015': '中国广电',
}
_MEM_TOTAL_OPTIONS = ('7618432', '11842316', '15728640')
_STORAGE_TOTAL_OPTIONS = (118_000_000_000, 239_000_000_000, 492_000_000_000)


def _apk_resource_path(pkg_name: str, rand: Random) -> str:
    if not pkg_name:
        return ''
    seg1 = base64.urlsafe_b64encode(rand.randbytes(16)).decode('ascii').rstrip('=')
    seg2 = base64.urlsafe_b64encode(rand.randbytes(16)).decode('ascii').rstrip('=')
    return f'/data/app/~~{seg1}/{pkg_name}-{seg2}/base.apk'


def build_guard_device_info(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    *,
    app_version: str = '1.0.0',
    build: str = '1',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    now_ms: int | None = None,
    brightness: int | None = None,
    sim_operator: str | None = None,
    country: str = 'CN',
    language: str = 'zh',
) -> GuardDeviceInfo:
    """按设备画像与 seed 构造一致的 `GuardDeviceInfo` (`GGD v2.7.4` `data.dev` 40 键)"""
    seed = seed if seed is not None else os.urandom(16).hex()
    rand = Random(f'{seed}:guard_dev')
    device_preset = preset or pick_device_preset(Random(seed))
    cur_ms = now_ms if now_ms is not None else int(time.time() * 1000)

    boot_epoch, _, boot_time = _derive_boot_state(seed, cur_ms)
    battery = gen_battery(seed, preset=device_preset, now_ms=cur_ms)
    op = sim_operator or rand.choice(('46000', '46001', '46011'))
    carrier = _CARRIER_NAMES.get(op, '中国移动')
    bri = brightness if brightness is not None else Random().randint(40, 60)

    tsz = rand.choice(_STORAGE_TOTAL_OPTIONS) // 4096 * 4096
    asz = int(tsz * rand.uniform(0.30, 0.75)) // 4096 * 4096

    return GuardDeviceInfo(
        app=quote_plus(app),
        pkg_name=pkg_name,
        pkg_sign=pkg_sign,
        pkg_sign_v2=pkg_sign,
        pkg_path=_apk_resource_path(pkg_name, rand),
        platform=device_preset.platform,
        model=device_preset.model,
        os_version=device_preset.os_version,
        app_version=app_version,
        build=build,
        battery=battery,
        country=country,
        language=language,
        width=device_preset.width,
        height=device_preset.height,
        boot_time=boot_time,
        brightness=bri,
        scaled_density=device_preset.dpr,
        sim_operator=op,
        carrier=carrier,
        mem_total=rand.choice(_MEM_TOTAL_OPTIONS),
        total_storage=tsz,
        avail_storage=asz,
        ip=_random_lan_ip(rand, Random(f'{seed}:ip:{boot_epoch}')),
        gpa=device_preset.gpa,
    )


def build_guard_risk_info(
    pkg_name: str = '',
    *,
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    now_ms: int | None = None,
    boot_id: str | None = None,
    brightness: int | None = None,
    install_ts: int | None = None,
    sim_operator: str | None = None,
) -> GuardRiskInfo:
    """按设备画像与 seed 构造一致的 `GuardRiskInfo` (`GGD v2.7.4` `data.test`)"""
    seed = seed if seed is not None else os.urandom(16).hex()
    rand = Random(f'{seed}:guard_test')
    device_preset = preset or pick_device_preset(Random(seed))
    cur_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    cur_sec = cur_ms // 1000

    brand_key = device_preset.platform.lower()
    brand_key = _BRAND_ALIASES.get(brand_key, brand_key)
    profile = _BRAND_PROFILES.get(brand_key, _BRAND_PROFILES['xiaomi'])

    os_ver = device_preset.os_version
    try:
        os_major = int(os_ver.split('.', 1)[0])
    except ValueError:
        os_major = 14
    api_level = _API_LEVELS.get(str(os_major), str(max(os_major + 20, 30)))

    codename = (
        device_preset.product
        or ''.join(ch for ch in device_preset.model.lower() if ch.isalnum())[:10]
    )
    if not codename:
        codename = 'generic'
    build_id = device_preset.build_id or (
        f'{"AP2A" if os_major >= 15 else "UP1A"}.'
        f'{rand.randint(240101, 261228)}.{rand.randint(1, 30):03d}'
    )
    build_display = device_preset.build_display or build_id
    release_tag = f'OS{max(os_major - 13, 1)}.0.{rand.randint(1, 15)}.0'
    fp = device_preset.fingerprint or (
        f'{device_preset.platform}/{codename}/{codename}:{os_ver}/'
        f'{build_id}/{release_tag}:user/release-keys'
    )
    soc = device_preset.soc or profile['soc']
    hardware = device_preset.hardware or profile['rh']
    manufacturer = device_preset.manufacturer or (
        profile['man'] if brand_key in _BRAND_PROFILES else device_preset.platform
    )
    modem = device_preset.modem or profile['gvb']
    build_host = device_preset.build_host or profile['rbh']
    sensors = (
        list(device_preset.sensors)
        if device_preset.sensors
        else list(profile['sensors'])
    )

    build_utc = device_preset.build_utc or (
        cur_sec - rand.randint(30 * 86_400, 180 * 86_400)
    )
    boot_epoch, derived_bid, boot_time = _derive_boot_state(seed, cur_ms)
    if boot_id is not None:
        derived_bid = boot_id

    if install_ts is None:
        install_ts = cur_sec - rand.randint(7 * 86_400, 90 * 86_400)
    op = sim_operator or rand.choice(('46000', '46001', '46011'))

    brl = {
        'man': manufacturer,
        'pla': device_preset.platform,
        'mod': device_preset.model,
        'osv': os_ver,
        'api': api_level,
        'pro': codename,
        'abl': 'arm64-v8a',
        'cai': 'arm64-v8a',
        'soc': soc,
        'fp': fp,
        'cn': f'0-{max(device_preset.cores - 1, 0)}',
    }
    build_props = {
        'gss': 'LOADED,LOADED',
        'gvb': modem,
        'gvri': '',
        'nh': '',
        'rbdu': str(build_utc),
        'rbd': _format_cst_date(build_utc),
        'rbdi': build_display,
        'rbh': build_host,
        'rbi': build_id,
        'rpb': soc,
        'gnt': 'LTE,LTE',
        'rcgc': profile['rcgc']
        if brand_key in _BRAND_PROFILES
        else f'android-{brand_key}',
        'gon': f'{op},{op}',
        'rh': hardware,
        'rmvr': '',
        'rhbd': '',
        'rchvh': '',
    }

    return GuardRiskInfo(
        pm=[str(rand.randint(5200, 9200))],
        pat=f'/data/user/0/{pkg_name}/files' if pkg_name else '',
        sen=sensors,
        brl=brl,
        sb=brightness if brightness is not None else rand.randint(45, 220),
        build=build_props,
        srs=0 if os_major >= 15 else -101,
        boot_id=derived_bid,
        sat=gen_sat(seed, cur_ms, boot_epoch, boot_time, install_ts),
        fit=str(install_ts),
        lut=str(install_ts),
    )


def _build_gid_info(rand: Random, model: str, now_ms: int) -> GidInfo:
    """按三级降级指纹策略生成 `GidInfo` (`3.0`/`sign`)"""
    gid_ts = str(now_ms // 1000)
    d_uuid = f'{UUID(int=rand.getrandbits(128), version=4).hex}{now_ms}'
    fp = hashlib.sha256(d_uuid.encode('utf-8')).hexdigest()
    gid_str, gid_sign = sign_gid(fp, gid_ts)
    return GidInfo(
        model=model,
        d_uuid=d_uuid,
        gid=gid_str,
        sign=gid_sign,
        fp=fp,
        fp_kind='3',
        ts=gid_ts,
        mid=base64.b64encode(rand.randbytes(32)).decode('ascii'),
        vmds=rand.randbytes(8).hex(),
    )


def build_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    captcha_id: str,
    challenge: str,
    *,
    app_version: str = '1.0.0',
    build: str = '1',
    sdk_version: str = '1.8.13',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    extra_info: dict[str, Any] | None = None,
) -> GeeToken:
    """构造完整的 GeeToken 模型对象"""
    if not captcha_id or not challenge:
        raise ValueError('captcha_id and challenge must not be empty')
    seed = seed if seed is not None else os.urandom(16).hex()
    rand = Random(seed)
    device_preset = preset or pick_device_preset(rand)

    now_ms = int(time.time() * 1000)
    gid_info = _build_gid_info(rand, device_preset.model, now_ms)
    boot_epoch, boot_id, boot_time = _derive_boot_state(seed, now_ms)
    content = f'{captcha_id}{challenge}{pkg_name}{sdk_version}'

    return GeeToken(
        dev=DeviceInfo(
            app=quote_plus(app),
            pkg_name=pkg_name,
            pkg_sign=pkg_sign,
            app_version=app_version,
            build=build,
            platform=device_preset.platform,
            model=device_preset.model,
            os_version=device_preset.os_version,
            width=device_preset.width,
            height=device_preset.height,
            boot_time=boot_time,
            ip=_random_lan_ip(rand, Random(f'{seed}:ip:{boot_epoch}')),
            gpa=device_preset.gpa,
        ),
        gid=gid_info,
        test=RiskInfo(boot_id=boot_id),
        sign=sign_content(content),
        ts=now_ms,
        et=rand.randint(15, 85),
        extra_info=dict(extra_info) if extra_info else {},
    )


def gen_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    captcha_id: str,
    challenge: str,
    *,
    app_version: str = '1.0.0',
    build: str = '1',
    sdk_version: str = '1.8.13',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    extra_info: dict[str, Any] | None = None,
) -> str:
    """生成并加密返回完整的 GeeToken 字符串"""
    token = build_geetoken(
        app,
        pkg_name,
        pkg_sign,
        captcha_id,
        challenge,
        app_version=app_version,
        build=build,
        sdk_version=sdk_version,
        preset=preset,
        seed=seed,
        extra_info=extra_info,
    )
    return encrypt_geetoken(token)


def build_guard_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    *,
    app_id: str | None = None,
    content: str = '',
    dev_info: bool = True,
    outer_info: dict[str, Any] | None = None,
    app_version: str = '1.0.0',
    build: str = '1',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    now_ms: int | None = None,
    brightness: int | None = None,
    sim_operator: str | None = None,
    country: str = 'CN',
    language: str = 'zh',
) -> GeeToken:
    """构造完整的 GeeGuard (`GGD v2.7.4`) `GeeToken` 模型对象"""
    seed = seed if seed is not None else os.urandom(16).hex()
    rand = Random(seed)
    device_preset = preset or pick_device_preset(rand)
    cur_ms = now_ms if now_ms is not None else int(time.time() * 1000)

    bri = brightness if brightness is not None else Random().randint(40, 60)
    op = sim_operator or rand.choice(('46000', '46001', '46011'))

    dev = (
        build_guard_device_info(
            app,
            pkg_name,
            pkg_sign,
            app_version=app_version,
            build=build,
            preset=device_preset,
            seed=seed,
            now_ms=cur_ms,
            brightness=bri,
            sim_operator=op,
            country=country,
            language=language,
        )
        if dev_info
        else None
    )
    test = build_guard_risk_info(
        pkg_name,
        preset=device_preset,
        seed=seed,
        now_ms=cur_ms,
        brightness=bri,
        sim_operator=op,
    )
    gid = _build_gid_info(rand, device_preset.model, cur_ms)

    return GeeToken(
        gid=gid,
        test=test,
        dev=dev,
        app_id=app_id,
        lib_ver='2.7.4',
        sign=sign_content(content) if content else '',
        lib='GGD',
        ts=cur_ms,
        et=rand.randint(15, 85),
        extra_info=dict(outer_info) if outer_info else {},
    )


def gen_guard_geetoken(
    app: str,
    pkg_name: str,
    pkg_sign: str,
    *,
    app_id: str | None = None,
    content: str = '',
    dev_info: bool = True,
    outer_info: dict[str, Any] | None = None,
    app_version: str = '1.0.0',
    build: str = '1',
    preset: DevicePreset | None = None,
    seed: str | int | None = None,
    now_ms: int | None = None,
    brightness: int | None = None,
    sim_operator: str | None = None,
    country: str = 'CN',
    language: str = 'zh',
) -> str:
    """生成并加密返回完整的 GeeGuard (`GGD v2.7.4`) `GeeToken` 字符串"""
    token = build_guard_geetoken(
        app,
        pkg_name,
        pkg_sign,
        app_id=app_id,
        content=content,
        dev_info=dev_info,
        outer_info=outer_info,
        app_version=app_version,
        build=build,
        preset=preset,
        seed=seed,
        now_ms=now_ms,
        brightness=brightness,
        sim_operator=sim_operator,
        country=country,
        language=language,
    )
    return encrypt_geetoken(token)
