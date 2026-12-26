import base64
import hashlib
import json
from types import SimpleNamespace

import pytest
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util import Padding

from wulu_geetest_bypass import GeeGuard, GeeGuardReceipt, WebConfig
from wulu_geetest_bypass._exceptions import ApiError, ConfigError
from wulu_geetest_bypass.crypto import CBC_IV, RSA_KEY, RSA_N_HEX
from wulu_geetest_bypass.fp import (
    Locale,
    WebDisplay,
    WebHardware,
    WebIdentity,
    gen_ce,
    pick_web_display,
    pick_web_hardware,
    pick_web_identity,
)
from wulu_geetest_bypass.geeguard import (
    TOKEN_MAGIC,
    WEB_PRESETS,
    WebEnv,
    WebPreset,
    WebRender,
    WebRiskProbes,
    WebRuntime,
    build_web_env,
    build_web_gee_token,
    build_web_payload,
    decrypt_local_id,
    encrypt_local_id,
    gen_web_durations,
    murmur3_x64_128,
    new_local_id,
    random_key,
    register_web_preset,
    sign,
)
from wulu_geetest_bypass.geeguard import local_id as gg_local_id
from wulu_geetest_bypass.geeguard import web_token as gg_web_token
from wulu_geetest_bypass.geeguard.web_env import gen_canvas_px, gen_feature_bitmap

MURMUR3 = {
    '': '00000000000000000000000000000000',
    'a': '85555565f6597889e6b53a48510e895a',
    'abc': 'b4963f3f3fad78673ba2744126ca2d52',
    'hello world': '533f6046eb7f610eab97467d60eb63b1',
    'The quick brown fox jumps over the lazy dog': 'e34bbc7bbc071b6c7a433ca9c49a9347',
}

THREEDES = {
    ('gt_local_id', 'abc'): 'F9CJXaat1hU=',
    ('gt_local_id_xxxxxxxxxxxx', 'abcdefgh'): 'nun24HDXAGxm7OyYW4cg8Q==',
    ('gt_local_id', 'f27ac299870b6938876d4e5b30d23f9e'): (
        'ySAlbk2ncjnyu14Tj3kBIgVMvbsmAlYbhipDodo+V3zd2a1UuNMIwA=='
    ),
    ('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijkl', 'abcdefgh'): 'Y1YsBt00QYpgOSoNkiuQdw==',
}

JS_TOKEN = (
    'R0VFAAOtTHlTIY4OTH0I9X_P78kZiG1lf-9VfQ7IvCcQKFys7dB0p3-vYILO4WuQ-'
    'LkCb0ZoZYKqDAq2rD6ituCi-dVhvhfd4eyISTmbY_fsRDUPYs74f1UpggpogOjIZUBrQ3n9AvnVZ1lM1XmN6GWVP'
    'hhp7XfvqDCSU1eCRv79cPSZPrcVMgdKQH6qEQUfQHLwAIQV52CT7EdKGx7Gk0tLnqBKGSfq844ABqJkqrScdGZTX'
    'ge-dnurVQhuO-o_posFheAtf96-mQCmM08wAaO7M4GiT-qJ591rDXezzW529f3F2POEHVrfKz2diI-Do67MaoQqX'
    'RhuYfDPRchqT1Q2CaDpdoLFpx_Z3cBzJ8RhlNTluVPhleIQpySgUk7OLoXluMzUf49XPnSJ11TMSlgTBfT7ztjkX'
    'gmShiKQSWk53CdRIqphzOIVprpmUBrNCbOHN2P5FKfJc6WOMc5ehxbDbiL14gDnvgbyBEJRRRv7wnkjfA0KNqd6Z'
    'p0PYiytHYiVzC-mD8_evkWA_g0rzGJpiz5iwM0wprwRv78tOOPEzOFsLyLL0YjdxXL1N7L1QyCQz3HBag5eM88Iq'
    'rCSn9RWjnczHeU89lC2jDv11sDzQhejUBM6H1dPkr_Zz83YLdDw4krlVclsUcS2CJJXDQYovcwNJy-'
    'u5BQgMcyImR3aNS5tnzvkH9xioamyj4zmwiUSRwvFW8zfzIyK5-aSvEttbEsUwvD-FOtDH0zr6e-'
    '_kP0Xa1chivv6GwozKTQr1P_wHUyG_9wHbri0V-'
    'AncymRsqLieFjLK3p3NiHraqg9mKaMsn2iXTe93GUYDI4nNyiMg4MIKNyHhjQs7YLQbC7zP-'
    'F6BVRyLl4CBrNDKHInzybugTl5U6p5qo_VORcXt-Pv-4Y6GzAvjLuW1pPfPq-SeDUooFAgMnLMTAAYIk86poarVQ'
    'DecQ95DA3ydSlQ8TBjuGyN5GPmFkd7mcxlhLeHe6mBt9mw2UlhMqn7PPLeEBLeKnOIZJPqMjjCGEDZJX_oNOUmjG'
    'zWSclJstdjfEpkLxuumi1bqkP5NgbvaFczOL8i2tsl3bvGhG301WMCOMDNqIaLWEPfAtcPSfGuzNv00dCyF4te-G'
    'zRhx8GFIswW9yfzKa1zv95t2LZML4THTTtHdGVfXed5PYcjxyieLFiBAR3sJfwiJeAdBCt4jUlO1ZLnSgkYu1_xc'
    'avMVM9whtr91tQjAyFfF0dtTPIn_8QLYkmAE-'
    's0jgqKNJCliAnVW9XRtcZ2FL0NLn2zOzXOdVWaG8e4F7ntulTphhG9YwzDAsn-pattp6onUaDUL1jO4FbJhjPh2I'
    'v63yELgXHN7YOLRhOgbYzcetqZgarkUnmA3Cqm6I4L4uAHjHPlxR_5noN2N4u9PamAlcXBaAAU-'
    'gxpLHyM52N10tC3gfl9uK25k7maS2C8E6HP8z0mAFbiYNjCr0OHJCR3PpfY9ggmbYCa-'
    'LRi2nIhhO1cZnN5Iv1Ol71v3TKl8OzNFCDQR-gWL9_CoS5L5ds7OcYKwkvin_zj8PfAwqjVTMTRlQUpUFIuluKhc'
    '6lXwnTHEKwHopIHFgMzz5JwXgU6-ChZge4dmYPURmPEcjr5YTrx3f3BxCRZTmQbEgdZrgpbc-sjFhMV51_FrC9QQ'
    '9pl4cOY9bDPJyrt6oao3qeD7bQjT_QogML69luGSG2lFfqSm_DloxkTmDA0snDTA5AglwaoBjczxMLNCgyLxqDDP'
    'cgKIJK06VB12WR8dL0B0sCkvYrf-U42375TwWeUxQLW6hK3GN8AJWOJLTdhwBZcd6uRInsLdXE-'
    'pF6agca1gC5LJTgL5kbaIxvDI6lfBJJHGqgOu4bTgk13LNXV603FBZmGQVG85XBQ2gYo-gv7SIa9LcmnqcBKEvaT'
    'l0Js9ArmhYQLkWH2M6izg7dzxuaH_EVgoUG8uYqsnG1P910IBYL7hNhPidFOhgpPA74BmKtgBYpqCghqMC6XUtYY'
    '8eIoSU1BH5hPXDt_P_Mre7UcmdsKtmCmOrYtcWFvbbgBLy3pnFSgGMtySWdeEL25s0rbQYHXpgR65YPkzeAlxB3-'
    'JSLd8tgnU53qKs_fesdM2V23gn8N7gF-8DNdmWcnsbLt75PXlfKoAT35DM2'
)
JS_TOKEN_KEY = 'l5shkq2OCR8cxJh9gaxfSf7Up8JXm1bj'
JS_EM_HEX = (
    '0002b03d63e988107317387636dfb765b7bbafeebcbd3207e4d6b1b2823955ec'
    '04c309260d162b5db31245383d8ea8b8ecc1affaa687e5ae83d70160288f9f66'
    'ac0def6098c95a75a3feff834edd7b3c0905f2df6db6f729feabcd481e7e7600'
    '6c3573686b71324f43523863784a6839676178665366375570384a586d31626a'
)


def _decode_web_token(token: str, key: str) -> dict:
    raw = base64.urlsafe_b64decode(token)
    assert raw[:5] == TOKEN_MAGIC
    plain = Padding.unpad(
        AES.new(key.encode(), AES.MODE_CBC, CBC_IV).decrypt(raw[5:-128]),
        AES.block_size,
        style='pkcs7',
    )
    return json.loads(plain)


@pytest.mark.parametrize(('data', 'expected'), MURMUR3.items())
def test_murmur3_matches_the_sdk(data, expected):
    assert murmur3_x64_128(data) == expected


@pytest.mark.parametrize(
    ('key', 'plain', 'expected'), [(*k, v) for k, v in THREEDES.items()]
)
def test_3des_matches_the_sdk(key, plain, expected):
    assert encrypt_local_id(plain, key) == expected
    assert decrypt_local_id(expected, key) == plain


def test_token_frame_layout():
    token = build_web_gee_token({'v': 2})
    raw = base64.urlsafe_b64decode(token)
    assert raw[:5] == TOKEN_MAGIC == b'GEE\x00\x03'
    assert len(raw) - 5 - 128 == 16
    assert len(raw[-128:]) == 128


def test_our_frame_reproduces_the_sdk_token_byte_for_byte(monkeypatch):
    raw = base64.urlsafe_b64decode(JS_TOKEN)
    payload = _decode_web_token(JS_TOKEN, JS_TOKEN_KEY)
    monkeypatch.setattr(gg_web_token, 'random_key', lambda length=32: JS_TOKEN_KEY)
    ours = base64.urlsafe_b64decode(build_web_gee_token(payload))
    assert ours[:5] == raw[:5]
    assert ours[5:-128] == raw[5:-128]


def test_sdk_rsa_block_is_pkcs1_v15_over_the_aes_key():
    em = bytes.fromhex(JS_EM_HEX)
    assert len(em) == 128
    assert em[:2] == b'\x00\x02'
    sep = em.index(b'\x00', 2)
    assert 0 not in em[2:sep]
    assert em[sep + 1 :].decode() == JS_TOKEN_KEY

    block = base64.urlsafe_b64decode(JS_TOKEN)[-128:]
    assert (
        pow(int(JS_EM_HEX, 16), 0x10001, int(RSA_N_HEX, 16)).to_bytes(128, 'big')
        == block
    )


def test_rsa_primitive_round_trips():
    assert RSA_KEY.n == int(RSA_N_HEX, 16)
    assert RSA_KEY.e == 0x10001
    assert RSA_KEY.size_in_bits() == 1024

    pair = RSA.generate(1024)
    message = random_key(32).encode()
    block = PKCS1_v1_5.new(pair.public_key()).encrypt(message)
    assert len(block) == 128
    assert PKCS1_v1_5.new(pair).decrypt(block, None) == message


def test_local_id_matches_sdk(monkeypatch):
    monkeypatch.setattr(gg_web_token, 'random_key', lambda n=32: 'A' * 32)
    monkeypatch.setattr(gg_local_id.time, 'time', lambda: 1.5)
    assert new_local_id() == murmur3_x64_128('A' * 32 + '1500')


def test_payload_keeps_sdk_key_order_and_drops_empty_uid():
    payload = build_web_payload(
        env={'g1': 1},
        durations={'g1': [0, 0]},
        local_id='abc',
        app_id='app',
        g_token='tok',
        gct_val='1234567890123',
        gct_key='dmis',
        custom_info='info',
    )
    assert list(payload) == [
        'v',
        'appId',
        'local_id',
        'env',
        'ct',
        'gToken',
        'ts',
        'sign',
        'tu',
        'du',
        'dmis',
    ]
    assert payload['dmis'] == '1234567890'
    assert payload['sign'] == sign('info')

    with_uid = build_web_payload(
        env={},
        durations={},
        local_id='abc',
        app_id='app',
        uid='u1',
    )
    assert list(with_uid)[:2] == ['v', 'uid']


def test_web_env_default_structure_and_domains():
    env_model = WebEnv()
    assert isinstance(env_model.identity, WebIdentity)
    assert isinstance(env_model.locale, Locale)
    assert isinstance(env_model.display, WebDisplay)
    assert isinstance(env_model.hardware, WebHardware)
    assert isinstance(env_model.render, WebRender)
    assert isinstance(env_model.runtime, WebRuntime)
    assert isinstance(env_model.risk, WebRiskProbes)

    assert env_model.page_url is None
    assert env_model.host_path == ''
    assert env_model.locale.accept_language == 'zh-CN,zh;q=0.9,en;q=0.8'
    assert Locale.ZH == Locale.ZH_CN == Locale()
    assert Locale.EN == Locale.EN_US
    assert Locale.EN.accept_language == 'en-US,en;q=0.9'
    assert Locale.JA.tz_info == ('Asia/Tokyo', 540)
    assert Locale(languages=('en-US', 'en')).accept_language == 'en-US,en;q=0.9'
    assert Locale(languages=('en-US',)).accept_language == 'en-US'

    env = env_model.to_dict()
    assert len(env) == 76
    assert not ({'g11', 'g12', 'g28'} & set(env))
    assert env['r11'] == env['t11']
    assert env['r19'] == env['t19']
    assert env['r13'] == env['t13'] == ''
    assert env['r16'] == env['t16']
    assert env['r8'] == env['t2']['js'][1:] == ['1', '1', 'border-box border-box', 1]
    assert env['t6'] == [0, 81, 21, 22, 27]
    assert gen_feature_bitmap(150)['pr'] == '__________8BAA'
    assert gen_feature_bitmap(151)['pr'] == '____________AQ'
    assert env['t5'] == gen_feature_bitmap(145)
    assert env['t5']['pr'] != '____________AQ'
    assert env['g22'] == '181777a962a343405444726d0137ed8d'
    edge_env = WebEnv(identity=WebIdentity(browser_name='Edge')).to_dict()
    assert edge_env['t6'] == [0, 72, 24, 25, 30]
    assert edge_env['g22'] == '7d3ced2e250e0a37875e53086a27ec3c'

    assert gen_canvas_px((-989169054, -975678098, -975798501, 1083645806)) == [
        0,
        4,
        [-989169054, -975678098, -975798501, 1083645806],
        'axQH_-vb6P-ByYH_MYzO_7OTnP8kG6f_55u5_7Hxkf9a0XT_3xrU_0poaP__4SD_7ewt_00y5P9WVkH_T6M5_w',
    ]
    assert gen_canvas_px((-687830309, 1043133963, -997332828, 772362885)) == [
        0,
        4,
        [-687830309, 1043133963, -997332828, 772362885],
        'jMSh_yDwQ_-8Oi3_nH6F_yV4Pv-MU3P_ms6Z_6Cnxf8_kKH_ncGv__X1Pv8WUzn_iTr3_5SbSf-5U3__MgBp_w',
    ]
    px1 = gen_canvas_px()
    px2 = gen_canvas_px()
    assert px1[:2] == [0, 4] and len(px1[2]) == 4 and len(px1[3]) == 86
    assert px1[2] != px2[2]

    rd_a1 = build_web_env(seed='rd-seed-1').to_dict()['t7']['rd']
    rd_a2 = build_web_env(seed='rd-seed-1').to_dict()['t7']['rd']
    rd_b = build_web_env(seed='rd-seed-2').to_dict()['t7']['rd']
    assert rd_a1 == rd_a2
    assert rd_a1 != rd_b
    assert rd_a1[:2] == [0, 1] and len(rd_a1[2]) == 32 and len(rd_a1[3]) == 32

    g14_a1 = build_web_env(seed='rd-seed-1').to_dict()['g14']
    g14_a2 = build_web_env(seed='rd-seed-1').to_dict()['g14']
    g14_b = build_web_env(seed='rd-seed-2').to_dict()['g14']
    assert g14_a1 == g14_a2
    assert g14_a1 != g14_b
    assert len(g14_a1) == 32

    g16_a1 = build_web_env(seed='rd-seed-1').to_dict()['g16']
    g16_a2 = build_web_env(seed='rd-seed-1').to_dict()['g16']
    g16_b = build_web_env(seed='rd-seed-2').to_dict()['g16']
    assert g16_a1 == g16_a2
    assert g16_a1 != g16_b
    assert len(g16_a1) == 32
    assert env['t4']['tz'] == [0, 480, 480]
    assert env['t4']['uc'][:2] == [0, 145]
    assert env['t4']['wg'] == [
        0,
        ['05bd7a4d52b9044ab86a5bd17e7dc660', '934d9a602ffa3bb0c7d0b3693362a2d9'],
        ['05bd7a4d52b9044ab86a5bd17e7dc660', '934d9a602ffa3bb0c7d0b3693362a2d9'],
    ]

    du = gen_web_durations('web-du-seed')
    assert len(du) == 79
    assert all(isinstance(v, list) and len(v) == 2 and v[1] == 0 for v in du.values())
    assert gen_web_durations('web-du-seed') == du


def test_build_web_env_and_custom_preset():
    env = build_web_env(
        seed='web-seed-42',
        chrome_version=147,
        locale=Locale('America/New_York', ('en-US', 'en'), offset=-300),
        screen=(2560, 1440),
        page_url='https://login.example.com/auth',
    ).to_dict()

    assert env['g23'] == 'America/New_York'
    assert env['t4']['tz'] == [0, -300, -300]
    assert 'Chrome/147.0.0.0' in env['r11']
    assert 'Chrome/147.0.0.0' in env['t11']
    assert env['r19']['browser']['major'] == '147'
    assert env['t4']['uc'][:2] == [0, 147]
    chromium_full = next(
        x['version'] for x in env['t9']['fullVersionList'] if x['brand'] == 'Chromium'
    )
    assert env['t4']['uc'][5] == chromium_full
    assert not env['t4']['uc'][5].endswith('.0.0.0')
    assert env['r13'] == env['t13'] == 'login.example.com/auth'
    assert env['g3'] == [2560, 1440]
    assert env['r16']['ow'] == 2560
    assert env['t16'] == env['r16']
    assert env['g43'] == [['en-US']]
    assert env['t4']['lc'] == [0, 'en-US', ['en-US', 'en']]

    shared_seed = 'shared-display-seed'
    picked = pick_web_display(shared_seed)
    ce_shared = gen_ce(seed=shared_seed)
    env_shared = build_web_env(seed=shared_seed).to_dict()
    assert tuple(picked.screen_pair) == ce_shared['g3']
    assert picked.screen_pair == env_shared['g3']
    hw_picked = pick_web_hardware(shared_seed)
    assert hw_picked.cores == ce_shared['g1'] == env_shared['g1']
    assert hw_picked.memory_gb == ce_shared['g2'] == env_shared['g2']
    assert hw_picked.webgl_renderer == ce_shared['g17']['v5']
    assert (
        build_web_env(seed=shared_seed, hardware=hw_picked).to_dict()['g17']['v5']
        == hw_picked.webgl_renderer
    )
    assert pick_web_identity(shared_seed) == build_web_env(seed=shared_seed).identity

    edge_159 = WebIdentity(chrome_version='159.0.8154.113', browser_name='Edge')
    assert edge_159.ua_data['brands'] == [
        {'brand': 'Microsoft Edge', 'version': '159'},
        {'brand': 'Not/A)Brand', 'version': '8'},
        {'brand': 'Chromium', 'version': '159'},
    ]
    assert edge_159.ua_data['fullVersionList'][1] == {
        'brand': 'Not/A)Brand',
        'version': '8.0.0.0',
    }

    base = WEB_PRESETS['win11_radeon_780m']
    custom = WebPreset(
        name='custom_test_gpu',
        canvas_2d='00112233445566778899aabbccddeeff',
        webgl_params=base.webgl_params,
        webgl_render=base.webgl_render,
        webgl_renderer=base.webgl_renderer,
    )
    register_web_preset(custom)
    try:
        custom_env = build_web_env(preset=custom, cores=8, memory_gb=8).to_dict()
        assert custom_env['g1'] == 8
        assert custom_env['g2'] == 8
        assert custom_env['g39'] == 2172649472
        assert custom_env['g14'] == '00112233445566778899aabbccddeeff'
    finally:
        WEB_PRESETS.pop('custom_test_gpu', None)


def test_geeguard_zero_config_web_fetch_receipt(monkeypatch):
    monkeypatch.setattr(gg_web_token, 'random_key', lambda n=32: JS_TOKEN_KEY)
    guard = GeeGuard('web-app-id', seed='web-seed-1')
    assert guard.client_type == 'web'
    assert isinstance(guard.config, WebConfig)

    receipt = guard.fetch_receipt({'scene': 'login'})
    assert isinstance(receipt, GeeGuardReceipt)
    assert receipt.gee_id is None
    assert receipt.local_id is not None and len(receipt.local_id) == 32

    decoded = _decode_web_token(receipt.gee_token, JS_TOKEN_KEY)
    assert decoded['appId'] == 'web-app-id'
    assert decoded['ct'] == '3'
    assert decoded['local_id'] == receipt.local_id
    assert decoded['sign'] == hashlib.sha256(b'{"scene":"login"}').hexdigest()
    assert decoded['dmis'] == '1786369547'
    assert f'Chrome/{guard._chrome_version}.0.0.0' in decoded['env']['r11']


@pytest.mark.asyncio
async def test_geeguard_web_submit_receipt_preload_and_report(monkeypatch):
    guard = GeeGuard(
        'web-app-id',
        WebConfig(page_url='https://auth.example.com/login'),
        seed='web-seed-1',
    )
    calls: dict = {}

    async def fake_get(url, *, query=None):
        calls['get_url'] = url
        calls['get_query'] = query

        async def _text():
            return json.dumps(
                {
                    'status': 'success',
                    'code': 0,
                    'data': {'g_token': 'server-gtoken-1', 'env': False},
                }
            )

        return SimpleNamespace(status=200, text=_text)

    async def fake_post(url, *, headers=None, body=None):
        calls['post_url'] = url
        calls['post_headers'] = headers
        calls['post_body'] = body

        async def _text():
            return json.dumps(
                {
                    'status': 'success',
                    'code': 0,
                    'data': {'gee_token': 'server-responded-web-tok'},
                }
            )

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(get=fake_get, post=fake_post))
    receipt = await guard.submit_receipt()

    assert calls['get_url'] == 'https://riskct.geetest.com/g2/api/v1/pre_load'
    assert calls['get_query'] == {'client_type': 'web', 'appid': 'web-app-id'}
    assert calls['post_url'] == GeeGuard.DEFAULT_REPORT_URL
    assert calls['post_headers'] == {
        'API-Version': '1',
        'AppID': 'web-app-id',
        'Client-Type': '3',
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    assert json.loads(calls['post_body']) == receipt.gee_token
    assert receipt.responded_gee_token == 'server-responded-web-tok'
    assert receipt.effective_token == 'server-responded-web-tok'


@pytest.mark.asyncio
async def test_geeguard_web_bypass_and_errors(monkeypatch):
    guard = GeeGuard('web-app-id', seed='web-seed-1')

    async def fake_bypass_get(url, *, query=None):
        async def _text():
            return json.dumps(
                {
                    'status': 'success',
                    'code': 0,
                    'data': {'g_token': 'bypass-gtok', 'type': 'bypass'},
                }
            )

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(get=fake_bypass_get))
    receipt = await guard.submit_receipt()
    assert receipt.responded_gee_token is None
    assert receipt.effective_token == receipt.gee_token

    async def fake_preload(url, *, query=None):
        async def _text():
            return json.dumps(
                {
                    'status': 'success',
                    'code': 0,
                    'data': {'g_token': 'preset-gtok', 'env': False},
                }
            )

        return SimpleNamespace(status=200, text=_text)

    async def fake_err(url, *, headers=None, body=None):
        async def _text():
            return json.dumps({'status': 'error', 'code': -501, 'msg': 'bad'})

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(
        guard, 'client', SimpleNamespace(get=fake_preload, post=fake_err)
    )
    with pytest.raises(ApiError):
        await guard.submit_receipt()


@pytest.mark.asyncio
async def test_geeguard_context_managers_close_client(monkeypatch):
    closed = 0

    def fake_close():
        nonlocal closed
        closed += 1

    with GeeGuard('web-app-id', seed='ctx-1') as sync_guard:
        monkeypatch.setattr(sync_guard, 'client', SimpleNamespace(close=fake_close))
        assert sync_guard.fetch_receipt().local_id is not None
    assert closed == 1

    async with GeeGuard('web-app-id', seed='ctx-2') as async_guard:
        monkeypatch.setattr(async_guard, 'client', SimpleNamespace(close=fake_close))
        assert async_guard.fetch_receipt().local_id is not None
    assert closed == 2


@pytest.mark.asyncio
async def test_geeguard_web_resolve_config_error_fallback(monkeypatch):
    guard = GeeGuard('web-app-id', seed='cfg-fallback')
    calls = 0

    async def fake_preload(url, *, query=None):
        nonlocal calls
        calls += 1

        async def _text():
            return json.dumps(
                {
                    'status': 'success',
                    'code': 0,
                    'data': {
                        'g_token': 'gtok-new-build',
                        'static_path': '/v9.9.9/js/',
                        'js': 'geeGuard.deadbeef.js',
                    },
                }
            )

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(get=fake_preload))
    token = await guard.resolve({'scene': 'login'}, retry=3, fallback_on_error=True)
    assert token.startswith('R0VF')
    assert calls == 1

    with pytest.raises(ConfigError):
        await guard.resolve({'scene': 'login'}, retry=3, fallback_on_error=False)
    assert calls == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_geeguard_web_live_resolve():
    async with GeeGuard('pqazveto39uagvbajldxbarg0ivwdqbc') as guard:
        receipt = await guard.submit_receipt()
        assert receipt.responded_gee_token is not None
        assert receipt.responded_gee_token.startswith('RzAy')
