import hashlib
import json
from types import SimpleNamespace

import pytest

from wulu_geetest_bypass import AndroidConfig, GeeGuard, GeeGuardReceipt
from wulu_geetest_bypass._exceptions import ApiError, RateLimitError
from wulu_geetest_bypass.fp import gen_dalvik_ua
from wulu_geetest_bypass.geetoken import decrypt_geetoken


def _android_cfg() -> AndroidConfig:
    return AndroidConfig(
        app='Demo App',
        pkg_name='com.example.demo',
        pkg_sign='0123456789abcdef0123456789abcdef01234567',
        app_version='2.1.0',
        build='210',
    )


def test_geeguard_fetch_receipt():
    guard = GeeGuard('app-id-123', _android_cfg(), seed='guard-client-seed')
    receipt = guard.fetch_receipt({'attr': 'login', 'scene': 'home'})

    assert isinstance(receipt, GeeGuardReceipt)
    assert receipt.gee_id.startswith('G02-')
    assert receipt.gee_id_timestamp == receipt.gee_id.split('-')[1]
    assert receipt.responded_gee_token is None
    assert receipt.effective_token == receipt.gee_token

    decoded = decrypt_geetoken(receipt.gee_token)
    assert decoded['appId'] == 'app-id-123'
    assert decoded['lib'] == 'GGD'
    assert decoded['libVer'] == '2.7.4'
    assert decoded['sign'] == (
        hashlib.sha256(b'{"attr":"login","scene":"home"}').hexdigest()
    )
    assert 'dev' in decoded['data']
    assert gen_dalvik_ua(guard.seed, preset=guard.preset).startswith(
        f'Dalvik/2.1.0 (Linux; U; Android {guard.preset.os_version}; '
        f'{guard.preset.model} Build/'
    )

    guard_no_dev = GeeGuard(
        'app-id-123', _android_cfg(), dev_info=False, seed='guard-client-seed'
    )
    no_dev_decoded = decrypt_geetoken(guard_no_dev.fetch_receipt().gee_token)
    assert 'dev' not in no_dev_decoded['data']


@pytest.mark.asyncio
async def test_geeguard_submit_receipt_success(monkeypatch):
    guard = GeeGuard('app-id-123', _android_cfg(), seed='guard-client-seed')
    captured: dict = {}

    async def fake_post(url, *, headers=None, body=None):
        captured['url'] = url
        captured['headers'] = headers
        captured['body'] = body

        async def _text():
            return json.dumps({'code': 0, 'data': {'gee_token': 'server-signed-tok'}})

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(post=fake_post))
    receipt = await guard.submit_receipt()

    assert captured['url'] == GeeGuard.DEFAULT_REPORT_URL
    assert captured['headers'] == {
        'API-Version': '1',
        'AppID': 'app-id-123',
        'GeeID': receipt.gee_id,
        'Client-Type': '1',
        'Content-Type': 'application/x-www-form-urlencoded',
    }
    assert captured['body'] == receipt.gee_token
    assert receipt.responded_gee_token == 'server-signed-tok'
    assert receipt.effective_token == 'server-signed-tok'
    assert receipt.original_response is not None


@pytest.mark.asyncio
async def test_geeguard_submit_receipt_errors_and_fallback(monkeypatch):
    guard = GeeGuard('app-id-123', _android_cfg(), seed='guard-client-seed')

    async def fake_api_err(url, *, headers=None, body=None):
        async def _text():
            return json.dumps({'code': -501, 'msg': 'invalid'})

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(post=fake_api_err))
    with pytest.raises(ApiError):
        await guard.submit_receipt()

    async def fake_429(url, *, headers=None, body=None):
        async def _text():
            return ''

        return SimpleNamespace(status=429, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(post=fake_429))
    with pytest.raises(RateLimitError):
        await guard.submit_receipt()


@pytest.mark.asyncio
async def test_geeguard_resolve_retry_and_fallback(monkeypatch):
    guard = GeeGuard('app-id-123', _android_cfg(), seed='guard-client-seed')
    attempts = 0

    async def flaky_post(url, *, headers=None, body=None):
        nonlocal attempts
        attempts += 1

        async def _text():
            if attempts < 2:
                return json.dumps({'code': -501, 'msg': 'retry'})
            return json.dumps({'code': 0, 'data': {'gee_token': 'ok-after-retry'}})

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(post=flaky_post))
    token = await guard.resolve(retry=3)
    assert attempts == 2
    assert token == 'ok-after-retry'

    async def always_fail(url, *, headers=None, body=None):
        async def _text():
            return json.dumps({'code': -501, 'msg': 'down'})

        return SimpleNamespace(status=200, text=_text)

    monkeypatch.setattr(guard, 'client', SimpleNamespace(post=always_fail))
    fallback_token = await guard.resolve(retry=2, fallback_on_error=True)
    assert decrypt_geetoken(fallback_token)['appId'] == 'app-id-123'

    with pytest.raises(ApiError):
        await guard.resolve(retry=2, fallback_on_error=False)
