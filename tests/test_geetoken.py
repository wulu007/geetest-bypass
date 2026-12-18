import base64
import hashlib
import struct

import pytest

from wulu_geetest_bypass.fp import (
    DevicePreset,
    gen_android_sec_ch_ua,
    gen_ce,
    gen_geeid,
    gen_ua,
    get_device_presets,
    pick_device_preset,
    register_device_preset,
)
from wulu_geetest_bypass.fp.presets import DEVICE_PRESETS
from wulu_geetest_bypass.geetoken import (
    BatteryInfo,
    DeviceInfo,
    GeeToken,
    GidInfo,
    GuardDeviceInfo,
    GuardRiskInfo,
    RiskInfo,
    build_geetoken,
    build_guard_device_info,
    build_guard_geetoken,
    build_guard_risk_info,
    decrypt_geetoken,
    encrypt_geetoken,
    gen_battery,
    gen_geetoken,
    gen_guard_geetoken,
)
from wulu_geetest_bypass.geetoken.crypto import (
    GEETOKEN_HEADER,
    GEETOKEN_VERSION,
    sign_content,
    sign_gid,
)


def test_geetoken_roundtrip():
    fp = hashlib.sha256(b'test-device').hexdigest()
    ts = '1733660000'
    gid_str, gid_sign = sign_gid(fp, ts)

    assert gid_str.startswith(f'G02-{ts}-{fp}-')
    assert len(gid_sign) == 16

    token_model = GeeToken(
        dev=DeviceInfo(
            app='Demo',
            pkg_name='com.example.demo',
            pkg_sign='AA:BB:CC',
            platform='xiaomi',
            model='23049RAD8C',
            os_version='14',
            app_version='1.0.0',
            build='100',
            width=1080,
            height=2400,
            boot_time=123456,
            ip={'wlan0': '192.168.1.10'},
            gpa=1,
            aum=0,
        ),
        test=RiskInfo(boot_id='550e8400-e29b-41d4-a716-446655440000'),
        gid=GidInfo(
            model='23049RAD8C',
            gid=gid_str,
            sign=gid_sign,
            fp=fp,
            fp_kind='1',
            ts=ts,
        ),
        sign=sign_content('hello'),
        ts=1733660005,
        et=12,
        extra_info={'custom_flag': 1},
    )

    encoded = encrypt_geetoken(token_model)
    packet = base64.b64decode(encoded)
    assert packet[:3] == GEETOKEN_HEADER
    assert packet[3:5] == GEETOKEN_VERSION
    iv = packet[5:21]
    assert len(iv) == 16
    assert all(c in b'0123456789abcdef' for c in iv)
    ct_len = struct.unpack('>I', packet[21:25])[0]
    assert len(packet[25:]) == ct_len

    decoded = decrypt_geetoken(encoded)
    assert decoded['appId'] == '54847f3301740c85982a1d3d566bd24e'
    assert decoded['libVer'] == '2.7.1.1'
    assert decoded['lib'] == 'GGD_LITE'
    assert decoded['ct'] == '1'
    assert decoded['crt'] == '5'
    assert decoded['level'] == 10
    assert decoded['ts'] == 1733660005
    assert decoded['et'] == 12
    assert decoded['sign'] == hashlib.sha256(b'hello').hexdigest()
    assert decoded['custom_flag'] == 1

    data = decoded['data']
    assert data['dev']['pla'] == 'xiaomi'
    assert data['dev']['ip'] == {'wlan0': '192.168.1.10'}
    assert data['test']['bid'] == '550e8400-e29b-41d4-a716-446655440000'
    assert data['gid']['3.0'] == gid_str
    assert data['gid']['sign'] == gid_sign
    assert data['gid']['ver'] == '3.0.0'
    assert data['gid']['name'] == 'geeid'


def test_geetoken_iv_binds_sha256_prefix():
    plain = b'{"a":1}'
    encoded = encrypt_geetoken(plain)
    packet = base64.b64decode(encoded)
    iv = packet[5:21]
    assert iv[8:] == hashlib.sha256(plain).hexdigest()[:8].encode('ascii')

    # Golden vector aligned with libgtc4core.so sub_53DD4
    golden = 'R0VFAAUxMTIyMzM0NDAxNWFiZDdmAAAAECc8nwc1mlvLNbq5fbAGXQs='
    fixed_iv = b'11223344' + hashlib.sha256(plain).hexdigest()[:8].encode('ascii')
    assert encrypt_geetoken(plain, iv=fixed_iv) == golden
    assert decrypt_geetoken(golden) == {'a': 1}


def test_geetoken_without_dev():
    token_model = GeeToken(ts=1733660000)
    decoded = decrypt_geetoken(encrypt_geetoken(token_model))
    assert 'dev' not in decoded['data']
    assert 'test' in decoded['data']
    assert 'gid' in decoded['data']
    assert decoded['sign'] == ''


def test_gen_geetoken_deterministic_seed(monkeypatch):
    monkeypatch.setattr(
        'wulu_geetest_bypass.geetoken.generator.time.time', lambda: 1733660000.123
    )
    assert len(DEVICE_PRESETS) >= 20
    assert pick_device_preset('user-42') == pick_device_preset('user-42')

    m1 = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', seed='user-42'
    )
    m2 = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', seed='user-42'
    )

    assert m1.dev is not None
    assert m2.dev is not None
    assert m1.dev.model == m1.gid.model
    assert m1.dev == m2.dev
    assert m1.test == m2.test
    assert m1.gid.fp == m2.gid.fp
    assert m1.gid.d_uuid == m2.gid.d_uuid
    assert len(m1.gid.d_uuid) == 45
    assert m1.gid.d_uuid.endswith('1733660000123')
    assert m1.gid.mid == m2.gid.mid
    assert m1.gid.vmds == m2.gid.vmds

    token = gen_geetoken(
        'GeeTest v4 Demo',
        'com.example.demo',
        'AA:BB:CC',
        'test-captcha-id',
        'test-challenge',
        seed='user-42',
    )
    decoded = decrypt_geetoken(token)
    expected_content = b'test-captcha-idtest-challengecom.example.demo1.8.13'
    assert decoded['ts'] == 1733660000123
    assert decoded['sign'] == hashlib.sha256(expected_content).hexdigest()
    assert decoded['data']['dev']['app'] == 'GeeTest+v4+Demo'
    assert decoded['data']['dev']['mod'] == decoded['data']['gid']['m_m']
    assert decoded['data']['gid']['ts'] == '1733660000'
    assert decoded['data']['gid']['fp_k'] == '3'


def test_custom_device_preset():
    custom = DevicePreset('Nothing', 'A065', '14', 1080, 2412, 1)
    model = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', preset=custom
    )
    assert model.dev is not None
    assert model.dev.platform == 'Nothing'
    assert model.dev.model == 'A065'
    assert model.gid.model == 'A065'


def test_register_device_preset():
    original = get_device_presets()
    custom = DevicePreset('Sony', 'XQ-DQ72', '14', 1644, 3840, 1)

    try:
        register_device_preset(custom)
        assert custom in get_device_presets()
        assert len(get_device_presets()) == len(original) + 1

        register_device_preset(custom, replace=True)
        assert get_device_presets() == (custom,)
        assert pick_device_preset() == custom

        with pytest.raises(ValueError, match='At least one preset'):
            register_device_preset(replace=True)
    finally:
        register_device_preset(*original, replace=True)


def test_boot_time_and_boot_id_time_factor(monkeypatch):
    base_ts = 1733660000.0
    monkeypatch.setattr(
        'wulu_geetest_bypass.geetoken.generator.time.time', lambda: base_ts
    )
    m1 = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', seed='user-42'
    )

    # 同一开机周期内向前推进 5.25 秒: boot_id 不变, boot_time 精确增加 5250 ms
    monkeypatch.setattr(
        'wulu_geetest_bypass.geetoken.generator.time.time', lambda: base_ts + 5.25
    )
    m2 = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', seed='user-42'
    )

    assert m1.dev is not None and m2.dev is not None
    assert m1.test.boot_id == m2.test.boot_id
    assert m1.dev.ip == m2.dev.ip
    assert m2.dev.boot_time - m1.dev.boot_time == 5250

    # 跨过最大 14 天重启周期: boot_id 与 boot_time 同步重置，同网段下 DHCP 重分配 IP
    monkeypatch.setattr(
        'wulu_geetest_bypass.geetoken.generator.time.time',
        lambda: base_ts + 15 * 86400,
    )
    m3 = build_geetoken(
        'Demo', 'com.example.demo', 'AA:BB:CC', 'cid', 'chg', seed='user-42'
    )
    assert m3.dev is not None
    assert m3.test.boot_id != m1.test.boot_id
    assert m3.dev.ip['wlan0'].rsplit('.', 1)[0] == m1.dev.ip['wlan0'].rsplit('.', 1)[0]


def test_gen_ce_android_preset():
    preset = DevicePreset(
        'Xiaomi', '23127PN0CC', '14', 1200, 2670, 0, 'Adreno (TM) 750', cores=8, dpr=3.0
    )
    ce = gen_ce(preset=preset)
    assert ce['g1'] == 8
    assert ce['g2'] == 8
    assert ce['g3'] == (890, 400)
    assert ce['g8'] == 'Linux aarch64'
    assert ce['g17'] == {'v5': 'ANGLE (Qualcomm, Adreno (TM) 750, OpenGL ES 3.2)'}
    assert gen_ce()['g8'] == 'Win32'
    assert gen_ce(seed='pc-1') == gen_ce(seed='pc-1')
    assert gen_ce(client_type='android', seed='dev-1') == gen_ce(
        client_type='web_mobile', seed='dev-1'
    )


def test_gen_ua():
    preset = DevicePreset(
        'Xiaomi', '23127PN0CC', '14', 1200, 2670, 0, 'Adreno (TM) 750'
    )
    wv_ua = gen_ua('android', preset=preset, chrome_version=145)
    assert 'Android 14; 23127PN0CC Build/' in wv_ua
    assert '; wv)' in wv_ua
    assert 'Chrome/145.0.7615.' in wv_ua
    assert ' Mobile Safari/537.36' in wv_ua
    assert 'Android 10; K' in gen_ua('web_mobile', chrome_version=145)
    assert 'Chrome/145.0.0.0 Safari/537.36' in gen_ua('web', chrome_version=145)
    assert gen_ua('android', seed='dev-1') == gen_ua('android', seed='dev-1')

    pixel = DevicePreset('google', 'Pixel 8', '14', 1080, 2400, 1, 'Mali-G715')
    mtk = DevicePreset(
        'OPPO', 'PHZ110', '14', 1264, 2780, 0, 'Mali-G720-Immortalis MC12'
    )
    assert 'Build/UKQ1.' in wv_ua
    assert 'Build/UP1A.' in gen_ua('android', seed='dev-2', preset=mtk)
    assert any(
        tag in gen_ua('android', seed='dev-2', preset=pixel)
        for tag in ('Build/AP1A.', 'Build/AP2A.', 'Build/UD1A.')
    )

    assert gen_android_sec_ch_ua(147) == (
        '"Android WebView";v="147", "Not.A/Brand";v="8", "Chromium";v="147"'
    )
    assert gen_android_sec_ch_ua(158) == (
        '"Chromium";v="158", "Not.A/Brand";v="24", "Android WebView";v="158"'
    )


def test_geetest_seed_consistency():
    from wreq import Platform

    from wulu_geetest_bypass import AndroidConfig, Geetest
    from wulu_geetest_bypass.fp import pick_emulation

    android_cfg = AndroidConfig(
        app='Demo',
        pkg_name='com.geetest.captcha.demo',
        pkg_sign='deadbeef',
        app_version='1.8.13',
        build='100',
    )
    gt = Geetest(
        captcha_id='test', client_type='android', seed='fixed-seed', android=android_cfg
    )
    assert gt.seed == 'fixed-seed'
    assert Geetest(captcha_id='test').seed
    _, ver1 = pick_emulation(Platform.Android, 'fixed-seed', chrome_only=True)
    _, ver2 = pick_emulation(Platform.Android, 'fixed-seed', chrome_only=True)
    assert ver1 == ver2
    assert f'Chrome/{ver1}.' in gen_ua('android', 'fixed-seed', chrome_version=ver1)

    with pytest.raises(ValueError, match='android config'):
        Geetest(captcha_id='test', client_type='android')

    base_ms = 1_796_915_000_000
    g1 = gen_geeid('fixed-seed', base_ms)
    g2 = gen_geeid('fixed-seed', base_ms + 3_600_000)
    g3 = gen_geeid('fixed-seed', base_ms + 160 * 86_400_000)
    assert g1 == g2
    assert len(g1['fp']) == 64
    assert base_ms - 150 * 86_400_000 <= int(g1['ts']) <= base_ms
    assert g1['bd'] == '$unknown'
    assert g1['ver'] == '1.0.0'
    assert g1['client_type'] == 'android'
    assert g3['fp'] != g1['fp']
    assert g3['ts'] != g1['ts']


def test_guard_risk_info():
    default_dict = GuardRiskInfo().to_dict()
    assert len(default_dict) == 46
    assert default_dict['ir'] == 0
    assert default_dict['ka'] == {'st': '-2'}
    assert default_dict['ads'] == 'stopped'
    assert default_dict['mua'] == 'Android-Mms/2.0'
    assert default_dict['srs'] == -101
    assert 'lauf' not in default_dict

    full = GuardRiskInfo(
        lauf='1970-01-02 21:42:01',
        lauv='RELEASE-8.01.03.308-261102-11171006-R',
        laun='系统桌面',
        lau='com.miui.home',
        pat='/data/user/0/com.example.demo/files',
        sb=79,
        srs=0,
        boot_id='ab326364-5210-4631-834a-6a08976409e6',
    )
    full_dict = full.to_dict()
    assert list(full_dict.keys()) == [
        'ir',
        'edp',
        'ka',
        'iam',
        'idse',
        'iod',
        'idv',
        'ads',
        'dtp',
        'idc',
        'xpd',
        'sub',
        'slp',
        'smp',
        'sh',
        'nhdp',
        'fi',
        'ghdp',
        'rtp',
        'rrt',
        'rrs',
        'rmp',
        'pm',
        'sp',
        'ro',
        'sfp',
        'iss',
        'py',
        'onv',
        'gas',
        'lauf',
        'lauv',
        'laun',
        'lau',
        'pat',
        'sen',
        'sou',
        'suv',
        'mua',
        'brl',
        'sb',
        'build',
        'nnp',
        'srs',
        'bid',
        'sdi',
        'sat',
        'fit',
        'lut',
    ]

    token = GeeToken(lib='GGD', lib_ver='2.7.4', test=full, ts=1797071265052)
    decoded = decrypt_geetoken(encrypt_geetoken(token))
    assert decoded['data']['test']['sb'] == 79
    assert decoded['data']['test']['bid'] == 'ab326364-5210-4631-834a-6a08976409e6'


def test_build_guard_risk_info_deterministic_and_consistent():
    now_ms = 1_797_071_265_052
    r1 = build_guard_risk_info('com.example.app', seed='guard-seed-1', now_ms=now_ms)
    r2 = build_guard_risk_info('com.example.app', seed='guard-seed-1', now_ms=now_ms)
    r3 = build_guard_risk_info('com.example.app', seed='guard-seed-2', now_ms=now_ms)
    assert r1 == r2
    assert r1 != r3

    d1 = r1.to_dict()
    assert len(d1) == 46
    assert d1['lau'] == ''
    assert 'lauf' not in d1
    assert 'lauv' not in d1
    assert 'laun' not in d1
    assert d1['pat'] == '/data/user/0/com.example.app/files'
    assert d1['build']['rbi'] in d1['build']['rbdi']
    assert d1['build']['rpb'] == d1['brl']['soc']
    assert d1['sou'] == ''
    assert int(d1['fit']) <= int(d1['lut']) <= now_ms // 1000
    assert len(d1['sen']) >= 5
    assert set(d1['sat']) == {'b', 's', 'sam', 'saa'}
    sam_ns, sam_ino, sam_op = d1['sat']['sam'].split('|')
    saa_ns, saa_ino, saa_op = d1['sat']['saa'].split('|')
    assert sam_ino == saa_ino
    assert sam_op == 'm' and saa_op == 'a'
    assert int(saa_ns) <= int(sam_ns) <= now_ms * 1_000_000

    for preset in DEVICE_PRESETS:
        info = build_guard_risk_info(preset=preset, seed='preset-check', now_ms=now_ms)
        assert info.sou == ''
        assert info.brl['pro'] == preset.product
        assert info.brl['soc'] == preset.soc
        assert info.build['gvb'] == preset.modem
        assert info.sen == list(preset.sensors)
        assert len(info.sen) >= 5

    android14 = DevicePreset('Xiaomi', '23127PN0CC', '14', 1200, 2670, 0)
    android15 = DevicePreset('Xiaomi', '24129PN74C', '15', 1200, 2670, 0)
    assert build_guard_risk_info(preset=android14, seed='s', now_ms=now_ms).srs == -101
    assert build_guard_risk_info(preset=android15, seed='s', now_ms=now_ms).srs == 0


def test_gen_battery_deterministic_and_consistent():
    default_bat = BatteryInfo()
    assert default_bat.to_dict() == {
        'br': 80,
        'bs': 3,
        'plu': 0,
        'hea': 2,
        'btv': 4150,
        'btc': 5000,
    }

    now_ms = 1_797_071_265_052
    b1 = gen_battery('bat-seed-1', now_ms=now_ms)
    b2 = gen_battery('bat-seed-1', now_ms=now_ms)
    b3 = gen_battery('bat-seed-1', now_ms=now_ms + 30_000)
    assert isinstance(b1, BatteryInfo)
    assert b1 == b2
    assert b1.capacity == b3.capacity
    assert 0 <= b1.level - b3.level <= 1
    assert gen_battery('bat-seed-1') == gen_battery('bat-seed-1')
    assert b1.status == 3
    assert b1.plugged == 0
    assert b1.health == 2
    assert 0 <= b1.level <= 100
    assert 3450 <= b1.voltage <= 4480
    assert set(b1.to_dict()) == {'br', 'bs', 'plu', 'hea', 'btv', 'btc'}

    low = gen_battery('bat-seed-2', level=20, capacity=5400)
    high = gen_battery('bat-seed-2', level=90, capacity=5400)
    assert low.to_dict() == {
        'br': 20,
        'bs': 3,
        'plu': 0,
        'hea': 2,
        'btv': low.voltage,
        'btc': 5400,
    }
    assert high.voltage > low.voltage

    xiaomi14 = DEVICE_PRESETS[0]
    assert gen_battery('bat-seed-2', preset=xiaomi14).capacity == 4610
    assert isinstance(gen_battery('bat-seed-2', preset=xiaomi14).capacity, int)
    from random import Random

    expected_cap = pick_device_preset(Random('bat-seed-1')).battery_capacity
    assert b1.capacity == expected_cap


def test_guard_device_info_40_keys():
    now_ms = 1_797_071_265_052
    xiaomi14 = DEVICE_PRESETS[0]
    dev = build_guard_device_info(
        'Demo App',
        'com.example.demo',
        '0123456789abcdef0123456789abcdef01234567',
        app_version='2.1.0',
        build='210',
        preset=xiaomi14,
        seed='guard-dev-seed',
        now_ms=now_ms,
    )
    assert isinstance(dev, GuardDeviceInfo)
    d = dev.to_dict()
    assert list(d.keys()) == [
        'app',
        'ven',
        'ps',
        'ps2',
        'prp',
        'pla',
        'mod',
        'osv',
        'rel',
        'bui',
        'br',
        'bs',
        'plu',
        'hea',
        'btv',
        'cou',
        'lang',
        'w',
        'h',
        'bt',
        'bri',
        's',
        'op',
        'car',
        'btc',
        'rad',
        'mem',
        'tsz',
        'asz',
        'os',
        'loc',
        'ism',
        'ip',
        'sim',
        'ssid',
        'bssid',
        'rssi',
        'gpa',
        'hdt',
        'aum',
    ]
    assert len(d) == 40
    assert d['app'] == 'Demo+App'
    assert d['ps2'] == d['ps']
    assert d['prp'].startswith('/data/app/~~')
    assert d['prp'].endswith('/base.apk')
    assert 40 <= d['bri'] <= 60
    assert d['s'] == xiaomi14.dpr
    assert d['btc'] == 4610
    assert isinstance(d['btc'], int)
    assert d['loc'] == {'st': 0, 'se': '1'}
    assert d['ssid'] == ''
    assert d['bssid'] == ''
    assert d['rssi'] == -1
    assert d['asz'] <= d['tsz']
    assert d['tsz'] % 4096 == 0
    assert d['asz'] % 4096 == 0

    risk = build_guard_risk_info(
        'com.example.demo',
        preset=xiaomi14,
        seed='guard-dev-seed',
        now_ms=now_ms,
        brightness=dev.brightness,
    )
    token = GeeToken(lib='GGD', lib_ver='2.7.4', dev=dev, test=risk, ts=now_ms)
    decoded = decrypt_geetoken(encrypt_geetoken(token))
    assert len(decoded['data']['dev']) == 40
    assert decoded['data']['dev']['bri'] == decoded['data']['test']['sb']


def test_guard_geetoken_roundtrip():
    now_ms = 1_797_071_265_052
    xiaomi14 = DEVICE_PRESETS[0]
    raw = gen_guard_geetoken(
        'Demo App',
        'com.example.demo',
        '0123456789abcdef0123456789abcdef01234567',
        app_id='custom-app-id',
        content='biz-payload',
        outer_info={'scene': 'login', 'retry': 1},
        preset=xiaomi14,
        seed='guard-full-seed',
        now_ms=now_ms,
    )
    decoded = decrypt_geetoken(raw)
    assert decoded['lib'] == 'GGD'
    assert decoded['libVer'] == '2.7.4'
    assert decoded['level'] == 10
    assert decoded['appId'] == 'custom-app-id'
    assert decoded['sign'] == hashlib.sha256(b'biz-payload').hexdigest()
    assert decoded['scene'] == 'login'
    assert decoded['retry'] == 1
    assert len(decoded['data']['dev']) == 40
    assert len(decoded['data']['test']) == 46
    assert len(decoded['data']['gid']) == 16
    assert decoded['data']['dev']['bri'] == decoded['data']['test']['sb']
    op = decoded['data']['dev']['op']
    assert decoded['data']['test']['build']['gon'] == f'{op},{op}'

    no_dev = build_guard_geetoken(
        'Demo App',
        'com.example.demo',
        '0123456789abcdef0123456789abcdef01234567',
        dev_info=False,
        seed='guard-full-seed',
        now_ms=now_ms,
    ).to_dict()
    assert 'appId' not in no_dev
    assert no_dev['sign'] == ''
    assert 'dev' not in no_dev['data']
