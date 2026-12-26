from __future__ import annotations

import json
import time
import uuid
from collections.abc import Awaitable, Mapping
from dataclasses import dataclass
from random import Random
from typing import TYPE_CHECKING, Any, Self
from urllib.parse import urlsplit

from wreq import Client, Emulation, HeaderMap, Platform

from wulu_geetest_bypass.fp import (
    DevicePreset,
    WebIdentity,
    emulation_for_identity,
    gen_dalvik_ua,
    pick_device_preset,
    pick_emulation,
    pick_web_identity,
)
from wulu_geetest_bypass.geetoken import build_guard_geetoken, encrypt_geetoken

from .local_id import new_local_id
from .web_env import build_web_env, gen_web_durations
from .web_token import build_web_gee_token, build_web_payload
from .._exceptions import ApiError, RateLimitError
from .._type import AndroidConfig, ClientType, WebConfig
from ..config import GctConfig

if TYPE_CHECKING:
    from wreq.wreq import ClientConfig


@dataclass
class GeeGuardReceipt:
    """GeeGuard 回执，统一兼容 Android (`GeeGuardReceipt`) 与 Web (`g5/gd.js`)。"""

    gee_token: str
    gee_id: str | None = None
    responded_gee_token: str | None = None
    local_id: str | None = None

    @property
    def effective_token(self) -> str:
        """优先返回服务端签发的 `responded_gee_token`，为空时回退本地 `gee_token`。"""
        return self.responded_gee_token or self.gee_token


class GeeGuard:
    DEFAULT_REPORT_URL = 'https://riskct.geetest.com/g2/api/v1/client_report'
    DEFAULT_PRELOAD_PATH = '/g2/api/v1/pre_load'

    def __init__(
        self,
        app_id: str,
        config: AndroidConfig | WebConfig | None = None,
        *,
        dev_info: bool = True,
        report_url: str = DEFAULT_REPORT_URL,
        seed: str | None = None,
        client_options: ClientConfig | None = None,
    ) -> None:
        if not app_id:
            raise ValueError('app_id must not be empty')
        if config is not None and not isinstance(config, (AndroidConfig, WebConfig)):
            raise TypeError('config must be an AndroidConfig, WebConfig, or None')

        self.app_id = app_id
        self.config: AndroidConfig | WebConfig = (
            config if config is not None else WebConfig()
        )
        self.dev_info = dev_info
        self.report_url = report_url
        self.seed = seed if seed is not None else uuid.uuid4().hex
        self.preset: DevicePreset | None = (
            self.config.preset or pick_device_preset(Random(self.seed))
            if isinstance(self.config, AndroidConfig)
            else None
        )
        self._chrome_version: int | None = None
        self._web_identity: WebIdentity | None = None
        self._web_local_id: str | None = (
            self.config.local_id if isinstance(self.config, WebConfig) else None
        )
        self.emulation, self.client = self._init_client(client_options or {})

    def close(self) -> None:
        """关闭底层 HTTP 客户端连接池。"""
        close = getattr(self.client, 'close', None)
        if callable(close):
            close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        self.close()

    @property
    def is_android(self) -> bool:
        return isinstance(self.config, AndroidConfig)

    @property
    def client_type(self) -> ClientType:
        return 'android' if self.is_android else 'web'

    @property
    def _preload_url(self) -> str:
        parts = urlsplit(self.report_url)
        return f'{parts.scheme}://{parts.netloc}{self.DEFAULT_PRELOAD_PATH}'

    def _init_client(self, op: ClientConfig) -> tuple[Emulation, Client]:
        emulation = op.get('emulation')
        if self.is_android:
            if emulation is None:
                emulation, _ = pick_emulation(
                    Platform.Android,
                    self.seed,
                    chrome_only=True,
                )
            base_headers: dict[str, str] = {
                'User-Agent': gen_dalvik_ua(self.seed, preset=self.preset),
            }
        else:
            assert isinstance(self.config, WebConfig)
            self._web_identity = pick_web_identity(self.seed)
            self._web_locale = self.config.locale
            self._chrome_version = int(self._web_identity.major)
            if emulation is None:
                emulation = emulation_for_identity(self._web_identity, Platform.Windows)
            base_headers = {
                'Accept': '*/*',
                'Accept-Language': self._web_locale.accept_language,
                'Sec-Fetch-Site': 'cross-site',
                'Sec-Fetch-Mode': 'cors',
                'Sec-Fetch-Dest': 'empty',
            }
            if self.config.page_url:
                parts = urlsplit(
                    self.config.page_url
                    if '://' in self.config.page_url
                    else f'https://{self.config.page_url}'
                )
                origin = f'{parts.scheme}://{parts.netloc}'
                base_headers['Origin'] = origin
                base_headers['Referer'] = f'{origin}/'

        headers = HeaderMap(base_headers)
        extra_headers = op.get('headers')

        if isinstance(extra_headers, HeaderMap):
            for k, val in extra_headers:
                headers[bytes(k).decode('latin-1')] = bytes(val).decode('latin-1')
        elif extra_headers:
            for k, val in extra_headers.items():
                headers[k] = val

        return emulation, Client(
            **(dict(op) | {'headers': headers, 'emulation': emulation})  # type: ignore
        )

    @staticmethod
    def _serialize_content(content: str | Mapping[str, Any] | None) -> str:
        if content is None:
            return ''
        if isinstance(content, str):
            return content
        return json.dumps(dict(content), separators=(',', ':'), ensure_ascii=False)

    def _fetch_android_receipt(
        self,
        content: str | Mapping[str, Any] | None,
        *,
        outer_info: dict[str, Any] | None = None,
    ) -> GeeGuardReceipt:
        assert isinstance(self.config, AndroidConfig)
        token = build_guard_geetoken(
            self.config.app,
            self.config.pkg_name,
            self.config.pkg_sign,
            app_id=self.app_id,
            content=self._serialize_content(content),
            dev_info=self.dev_info,
            outer_info=outer_info,
            app_version=self.config.app_version,
            build=self.config.build,
            preset=self.preset,
            seed=self.seed,
        )
        return GeeGuardReceipt(
            gee_id=token.gid.gid,
            gee_token=encrypt_geetoken(token),
        )

    def _fetch_web_receipt(
        self,
        content: str | Mapping[str, Any] | None,
        *,
        g_token: str | None = None,
        gct_build: str | None = None,
        load_time: int = 0,
        static_time: int | None = None,
    ) -> GeeGuardReceipt:
        assert isinstance(self.config, WebConfig)
        if self._web_local_id is None:
            self._web_local_id = new_local_id()
        local_id = self._web_local_id

        env = build_web_env(
            seed=self.seed,
            preset=self.config.preset,
            identity=self._web_identity,
            locale=self._web_locale,
            page_url=self.config.page_url,
        ).to_dict()
        durations = gen_web_durations(self.seed)
        ts = int(time.time() * 1000)
        resolved_g_token = g_token or ''
        gct = GctConfig.from_build(gct_build)

        payload = build_web_payload(
            env=env,
            durations=durations,
            local_id=local_id,
            app_id=self.app_id,
            g_token=resolved_g_token,
            gct_val=gct.gct_val,
            gct_key=gct.gct_key,
            uid=self.config.uid,
            custom_info=self._serialize_content(content),
            static_time=static_time,
            load_time=load_time,
            ts=ts,
        )
        return GeeGuardReceipt(
            gee_token=build_web_gee_token(payload),
            local_id=local_id,
        )

    def fetch_receipt(
        self,
        content: str | Mapping[str, Any] | None = None,
        *,
        outer_info: dict[str, Any] | None = None,
    ) -> GeeGuardReceipt:
        """在本地生成 `GeeGuardReceipt`（对应 `GeeGuard.fetchReceipt`）。"""
        if self.is_android:
            return self._fetch_android_receipt(content, outer_info=outer_info)
        return self._fetch_web_receipt(content)

    async def _request_json(self, action: str, coro: Awaitable[Any]) -> dict[str, Any]:
        try:
            resp = await coro
            if resp.status == 429:
                raise RateLimitError(f'geeguard {action} rate limited (HTTP 429)')
            if resp.status != 200:
                raise RuntimeError(f'geeguard {action} failed with HTTP {resp.status}')
            return json.loads(await resp.text())
        except (RateLimitError, RuntimeError):
            raise
        except Exception as e:
            raise RuntimeError(f'geeguard {action} request failed: {e}') from e

    async def _web_pre_load(self) -> tuple[str, int, bool, str | None]:
        t0 = time.perf_counter_ns()
        payload = await self._request_json(
            'pre_load',
            self.client.get(
                self._preload_url,
                query={'client_type': 'web', 'appid': self.app_id},
            ),
        )

        if payload.get('status') != 'success' or payload.get('code', 0) != 0:
            raise ApiError('pre_load', payload)

        data = payload.get('data') or {}
        load_time = max(1, (time.perf_counter_ns() - t0) // 1_000_000)
        static_path = str(data.get('static_path') or '')
        js_path = str(data.get('js') or '')
        gct_build = f'{static_path}{js_path}' if static_path and js_path else None
        return (
            str(data.get('g_token') or ''),
            load_time,
            data.get('type') == 'bypass',
            gct_build,
        )

    async def _post_report(self, receipt: GeeGuardReceipt) -> GeeGuardReceipt:
        is_android = self.is_android
        headers = {
            'API-Version': '1',
            'AppID': self.app_id,
            'Client-Type': '1' if is_android else '3',
            'Content-Type': 'application/x-www-form-urlencoded',
        }
        if is_android and receipt.gee_id is not None:
            headers['GeeID'] = receipt.gee_id
        body = receipt.gee_token if is_android else json.dumps(receipt.gee_token)
        payload = await self._request_json(
            'report',
            self.client.post(self.report_url, headers=headers, body=body),
        )

        if payload.get('status') == 'error' or (
            payload.get('code') != 0 and payload.get('status') != 'success'
        ):
            raise ApiError('client_report', payload)

        token = (payload.get('data') or {}).get('gee_token')
        if isinstance(token, str) and token:
            receipt.responded_gee_token = token
        return receipt

    async def submit_receipt(
        self,
        content: str | Mapping[str, Any] | None = None,
        *,
        outer_info: dict[str, Any] | None = None,
    ) -> GeeGuardReceipt:
        """生成并向极验服务端上报回执以换取 `responded_gee_token`。"""
        if self.is_android:
            return await self._post_report(
                self._fetch_android_receipt(content, outer_info=outer_info)
            )
        assert isinstance(self.config, WebConfig)

        g_token, load_time, is_bypass, gct_build = await self._web_pre_load()
        if is_bypass:
            return self._fetch_web_receipt(
                content,
                g_token=g_token,
                gct_build=gct_build,
                load_time=load_time,
            )

        receipt = self._fetch_web_receipt(
            content, g_token=g_token, gct_build=gct_build, load_time=load_time
        )
        return await self._post_report(receipt)

    async def resolve(
        self,
        content: str | Mapping[str, Any] | None = None,
        *,
        outer_info: dict[str, Any] | None = None,
        retry: int = 3,
        fallback_on_error: bool = True,
    ) -> str:
        """一键生成并上报回执，重试失败后返回可用 token（优先 `responded_gee_token`，失败可回退本地 `gee_token`）"""
        for attempt in range(1, retry + 1):
            try:
                receipt = await self.submit_receipt(content, outer_info=outer_info)
                return receipt.effective_token
            except (RateLimitError, ApiError, RuntimeError):
                if attempt == retry:
                    if fallback_on_error:
                        return self.fetch_receipt(
                            content, outer_info=outer_info
                        ).gee_token
                    raise
        raise ValueError('retry must be >= 1')
