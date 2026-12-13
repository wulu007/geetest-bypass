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
from .model import DeviceInfo, GeeToken, GidInfo, GuardRiskInfo, RiskInfo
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

    fit_sec = (
        install_ts
        if install_ts is not None
        else cur_sec - rand.randint(7 * 86_400, 90 * 86_400)
    )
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
        sat=gen_sat(seed, cur_ms, boot_epoch, boot_time, fit_sec),
        fit=str(fit_sec),
        lut=str(fit_sec),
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

    now_sec = time.time()
    now_ms = int(now_sec * 1000)
    gid_ts = str(int(now_sec))

    # 三级降级指纹: 32 位无横杠小写 UUID hex + 13 位毫秒级时间戳 -> SHA-256 -> G02 签名
    d_uuid = f'{UUID(int=rand.getrandbits(128), version=4).hex}{now_ms}'
    fp = hashlib.sha256(d_uuid.encode('utf-8')).hexdigest()
    gid_str, gid_sign = sign_gid(fp, gid_ts)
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
        gid=GidInfo(
            model=device_preset.model,
            d_uuid=d_uuid,
            gid=gid_str,
            sign=gid_sign,
            fp=fp,
            fp_kind='3',
            ts=gid_ts,
            mid=base64.b64encode(rand.randbytes(32)).decode('ascii'),
            vmds=rand.randbytes(8).hex(),
        ),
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
