from __future__ import annotations

import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from random import Random
from typing import Any

from wreq import Client, Emulation, HeaderMap, Platform

from wulu_geetest_bypass.fp import (
    DevicePreset,
    gen_dalvik_ua,
    pick_device_preset,
    pick_emulation,
)
from wulu_geetest_bypass.geetoken import build_guard_geetoken, encrypt_geetoken

from .._exceptions import ApiError, RateLimitError
from .._type import AndroidConfig


@dataclass
class GeeGuardReceipt:
    """GeeGuard 回执，对应 Android SDK `GeeGuardReceipt`"""

    gee_id: str
    gee_id_timestamp: str
    gee_token: str
    responded_gee_token: str | None = None
    original_response: str | None = None

    @property
    def effective_token(self) -> str:
        """优先返回服务端签发的 `responded_gee_token`，为空时回退本地 `gee_token`"""
        return self.responded_gee_token or self.gee_token


class GeeGuard:
    DEFAULT_REPORT_URL = 'https://riskct.geetest.com/g2/api/v1/client_report'

    def __init__(
        self,
        app_id: str,
        android: AndroidConfig,
        *,
        dev_info: bool = True,
        report_url: str = DEFAULT_REPORT_URL,
        preset: DevicePreset | None = None,
        seed: str | None = None,
        client_options: Mapping[str, Any] | None = None,
    ) -> None:
        if not app_id:
            raise ValueError('app_id must not be empty')
        if not isinstance(android, AndroidConfig):
            raise ValueError('android config must be an AndroidConfig instance')

        self.app_id = app_id
        self.android = android
        self.dev_info = dev_info
        self.report_url = report_url
        self.seed = seed if seed is not None else uuid.uuid4().hex
        self.preset = preset or pick_device_preset(Random(self.seed))
        self.emulation, self.client = self._init_client(client_options or {})

    def _init_client(self, op: Mapping[str, Any]) -> tuple[Emulation, Client]:
        emulation = op.get('emulation')
        if emulation is None:
            emulation, _ = pick_emulation(
                Platform.Android,
                self.seed,
                chrome_only=True,
            )
        ua = gen_dalvik_ua(self.seed, preset=self.preset)
        headers = HeaderMap({'User-Agent': ua, **op.get('headers', {})})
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

    def fetch_receipt(
        self,
        content: str | Mapping[str, Any] | None = None,
        *,
        outer_info: dict[str, Any] | None = None,
    ) -> GeeGuardReceipt:
        """在本地生成 `GeeGuardReceipt`（对应 `GeeGuard.fetchReceipt`）"""
        token = build_guard_geetoken(
            self.android.app,
            self.android.pkg_name,
            self.android.pkg_sign,
            app_id=self.app_id,
            content=self._serialize_content(content),
            dev_info=self.dev_info,
            outer_info=outer_info,
            app_version=self.android.app_version,
            build=self.android.build,
            preset=self.preset,
            seed=self.seed,
        )
        gee_id = token.gid.gid
        parts = gee_id.split('-')
        gee_id_ts = parts[1] if len(parts) == 4 else token.gid.ts
        return GeeGuardReceipt(
            gee_id=gee_id,
            gee_id_timestamp=gee_id_ts,
            gee_token=encrypt_geetoken(token),
        )

    async def submit_receipt(
        self,
        content: str | Mapping[str, Any] | None = None,
        *,
        outer_info: dict[str, Any] | None = None,
    ) -> GeeGuardReceipt:
        """生成并向极验服务端上报回执以换取 `responded_gee_token`"""
        receipt = self.fetch_receipt(content, outer_info=outer_info)
        try:
            resp = await self.client.post(
                self.report_url,
                headers={
                    'API-Version': '1',
                    'AppID': self.app_id,
                    'GeeID': receipt.gee_id,
                    'Client-Type': '1',
                    'Content-Type': 'application/x-www-form-urlencoded',
                },
                body=receipt.gee_token,
            )
            if resp.status == 429:
                raise RateLimitError('geeguard report rate limited (HTTP 429)')
            if resp.status != 200:
                raise RuntimeError(f'geeguard report failed with HTTP {resp.status}')
            receipt.original_response = await resp.text()
            payload = json.loads(receipt.original_response)
        except (RateLimitError, RuntimeError):
            raise
        except Exception as e:
            raise RuntimeError(f'geeguard report request failed: {e}') from e

        if payload.get('code') != 0:
            raise ApiError('client_report', payload)

        token = (payload.get('data') or {}).get('gee_token')
        if isinstance(token, str) and token:
            receipt.responded_gee_token = token
        return receipt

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
