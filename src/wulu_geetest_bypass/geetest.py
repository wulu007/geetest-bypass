from __future__ import annotations

import asyncio
import json
import random
import uuid
import warnings
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar, Unpack
from urllib.parse import quote

from wreq import Client, Emulation, Platform

from wulu_geetest_bypass.crypto import gen_td_sign
from wulu_geetest_bypass.fp import (
    Locale,
    gen_android_sec_ch_ua,
    gen_ce,
    gen_geeid,
    gen_ua,
    pick_emulation,
)
from wulu_geetest_bypass.geetoken import gen_geetoken
from wulu_geetest_bypass.track import (
    PointerType,
    gen_canvas_track,
    gen_click_track,
    gen_match_track,
    gen_nine_track,
    gen_slide_track,
    gen_svg_track,
    gen_winlinze_track,
    track_zip,
)
from wulu_geetest_bypass.utils import (
    call_icon_solver,
    detect_icon_type,
    format_userresponse,
    gt_callback,
    merge_headers,
    unwrap_jsonp,
)

from ._exceptions import ApiError, RateLimitError, VerifyError

if TYPE_CHECKING:
    from wreq.wreq import ClientConfig
from ._type import (
    AndroidConfig,
    ClientType,
    GeetestOptions,
    RiskType,
    Seccode,
    VerifyResponse,
    WPayload,
)
from .config import Config
from .crypto import build_w
from .parser import decode_scene, generate_pow, parse_abo_pair
from .solver import (
    discover_plugins,
    solve_canvas,
    solve_match,
    solve_slide,
    solve_svg,
    solve_winlinze,
)

_CLIENT_PLATFORM: dict[ClientType, Platform] = {
    'web': Platform.Windows,
    'web_mobile': Platform.Android,
    'android': Platform.Android,
    'ios': Platform.IOS,
}


class Geetest:
    BASE_URL = 'https://gcaptcha4.geetest.com'
    IMG_BASE = 'https://static.geetest.com'

    default_headers: ClassVar = {
        'Accept': '*/*',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        'Sec-Fetch-Site': 'cross-site',
        'Sec-Fetch-Mode': 'no-cors',
        'Sec-Fetch-Dest': 'script',
    }

    _solvers: dict = {
        'ai': lambda: None,
        'canvas': solve_canvas,
        'slide': solve_slide,
        'svg_seed': solve_svg,
        'svg_icon': solve_svg,
        'match': solve_match,
        'winlinze': solve_winlinze,
    }
    _solvers.update(discover_plugins())

    def __init__(self, **kwargs: Unpack[GeetestOptions]):
        """See :class:`~wulu_geetest_bypass._type.GeetestOptions` for available parameters."""
        self.captcha_id = kwargs['captcha_id']
        self.risk_type = kwargs.get('risk_type', 'ai')
        self.client_type = kwargs.get('client_type', 'web')
        self.lang = kwargs.get('lang', 'zh')
        if (locale := kwargs.get('locale')) is not None:
            self.locale = locale
        elif (tz := kwargs.get('tz')) is not None:
            warnings.warn(
                'Geetest(tz=...) is deprecated; pass locale=Locale(...) instead',
                DeprecationWarning,
                stacklevel=2,
            )
            self.locale = Locale(timezone=tz['name'], offset=tz.get('offset'))
        else:
            self.locale = Locale.ZH_CN
        self.user_info: str | None = kwargs.get('user_info')
        self.voice = kwargs.get('voice')
        self.pt = kwargs.get('pt')
        self.seed = kwargs.get('seed', uuid.uuid4().hex)
        self.challenge: str = kwargs.get('challenge') or str(uuid.uuid4())
        self.android: AndroidConfig | None = kwargs.get('android')
        if self.client_type == 'android' and not isinstance(
            self.android, AndroidConfig
        ):
            raise ValueError("android config is required when client_type='android'")
        self.track_enable = kwargs.get('track_enable')  # None = follow the served build
        self.api_url = kwargs.get('api_url', self.BASE_URL).rstrip('/')
        self.static_url = kwargs.get('static_url', self.IMG_BASE).rstrip('/')
        self.emulation, self.client = self._init_client(
            kwargs.get('client_options', {})
        )

    def _init_client(self, op: ClientConfig) -> tuple[Emulation, Client]:
        emulation = op.get('emulation')
        chrome_ver = None
        if emulation is None:
            platform = _CLIENT_PLATFORM.get(self.client_type, Platform.Windows)
            emulation, chrome_ver = pick_emulation(
                platform,
                self.seed,
                chrome_only=self.client_type in ('android', 'web_mobile'),
            )

        headers = merge_headers(
            {
                **self.default_headers,
                'Accept-Language': self.locale.accept_language,
            },
            op.get('headers'),
        )
        # Override UA and Sec-Ch-Ua* on Android so they match ce/GeeToken.
        if self.client_type == 'android':
            assert self.android is not None
            headers['User-Agent'] = gen_ua(
                self.client_type, self.seed, chrome_version=chrome_ver
            )
            headers['Sec-Ch-Ua-Mobile'] = '?1'
            headers['Sec-Ch-Ua-Platform'] = '"Android"'
            headers['X-Requested-With'] = self.android.pkg_name
            if chrome_ver is not None:
                headers['Sec-Ch-Ua'] = gen_android_sec_ch_ua(chrome_ver)
        return emulation, Client(
            **(dict(op) | {'headers': headers, 'emulation': emulation})  # type: ignore
        )

    async def load(self):
        self.challenge = str(uuid.uuid4())
        params = {
            'callback': gt_callback(),
            'captcha_id': self.captcha_id,
            'challenge': self.challenge,
            'client_type': self.client_type,
            'risk_type': self.risk_type,
            'lang': self.lang,
        }
        if self.voice:
            params['switch_to'] = 'voice'
        if self.user_info:
            params['user_info'] = self.user_info

        return (await self._get_jsonp('/load', params, 'load'))['data']

    async def _load_resource(self, path: str) -> bytes:
        try:
            resp = await self.client.get(f'{self.static_url}/{path.lstrip("/")}')
            # wreq 0.13 returns memoryview; downstream solvers expect bytes.
            return bytes(await resp.bytes())  # pyrefly: ignore[unnecessary-type-conversion]
        except Exception as e:
            raise RuntimeError(f'load resource failed: {e}') from e

    async def _load_resources(self, *paths: str) -> list[bytes]:
        return await asyncio.gather(*(self._load_resource(p) for p in paths))

    async def _get_jsonp(self, path: str, query: dict, what: str) -> dict:
        try:
            resp = await self.client.get(f'{self.api_url}{path}', query=query)
        except Exception as e:
            raise RuntimeError(f'{what} request failed: {e}') from e
        if resp.status == 429:
            raise RateLimitError(f'{what} request rate limited (HTTP 429)')
        try:
            data = unwrap_jsonp(await resp.text())
        except Exception as e:
            raise RuntimeError(f'{what} request failed: {e}') from e
        if data.get('status') == 'error':
            raise ApiError(what, data)
        return data

    async def verify(self, data) -> VerifyResponse:
        if data['captcha_type'] == 'slide':
            data['bg'], data['slice'] = await self._load_resources(
                data['bg'], data['slice']
            )
        elif data['captcha_type'] == 'svg_icon':
            question, data['answer_path'] = await self._load_resources(
                data['question_path'], data['answer_path']
            )
            data['question_path'] = question.decode()
        elif data['captcha_type'] in ('icon', 'word', 'nine'):
            if data['captcha_type'] == 'icon' and 'icon_type' not in data:
                ques_items = data.get('ques', ())
                if all(isinstance(p, str) for p in ques_items):
                    data['icon_type'] = detect_icon_type(ques_items)
            imgs, *ques = await self._load_resources(data['imgs'], *data['ques'])
            data['imgs'], data['ques'] = imgs, ques
        elif data['captcha_type'] in ('phrase', 'space', 'pencil'):
            data['imgs'] = await self._load_resource(data['imgs'])
        elif data['captcha_type'] == 'voice':
            data['voice_audio'] = await self._load_resource(data['voice_path'])

        data.setdefault('captcha_id', self.captcha_id)
        if self.pt is not None:
            data['pt'] = self.pt.value

        pointer_type = (
            PointerType.TOUCH
            if self.client_type in ('android', 'ios', 'web_mobile')
            else PointerType.MOUSE
        )
        ans = self.auto_solve(data, pointer_type=pointer_type)
        cfg = Config.from_static_path(data.get('static_path'))
        if not (cfg.track_enable if self.track_enable is None else self.track_enable):
            ans.pop('track', None)
        ans['track'] = td = track_zip(ans['track']) if 'track' in ans else None
        query = {
            'callback': gt_callback(),
            'captcha_id': self.captcha_id,
            'client_type': self.client_type,
            'risk_type': self.risk_type,
            'lot_number': data['lot_number'],
            'payload': data['payload'],
            'process_token': data['process_token'],
            'payload_protocol': data['payload_protocol'],
            'pt': data['pt'],
            'w': self.generate_w(data, ans),
        }
        if td is not None:
            query['td'] = td
        if self.client_type == 'android':
            assert self.android is not None
            query['GeeToken'] = gen_geetoken(
                self.android.app,
                self.android.pkg_name,
                self.android.pkg_sign,
                self.captcha_id,
                self.challenge,
                app_version=self.android.app_version,
                build=self.android.build,
                sdk_version=self.android.sdk_version,
                seed=self.seed,
                extra_info=self.android.extra_info,
            )

        res: VerifyResponse = await self._get_jsonp('/verify', query, 'verify')  # type: ignore
        if self.user_info and res['data']['result'] == 'success':
            res['data']['seccode']['userInfo'] = self.user_info
        return res

    async def resolve(self, retry: int = 3) -> Seccode:
        """``load`` + ``verify``, retrying ``fail``; ``forbidden`` aborts at once."""
        for attempt in range(1, retry + 1):
            data = await self.load()
            data = (await self.verify(data))['data']
            if data['result'] == 'success':
                return data['seccode']
            if data['result'] == 'forbidden' or attempt == retry:
                # pyrefly: ignore [bad-argument-type]
                raise VerifyError(data, attempt)
        raise ValueError('retry must be >= 1')

    @property
    def is_mobile(self) -> bool:
        return self.client_type != 'web'

    def generate_w(self, data: WPayload, ans: dict) -> str:
        lot_number = data['lot_number']
        pow_detail = data['pow_detail']
        cfg = Config.from_static_path(data.get('static_path'))
        payload = {
            **generate_pow(lot_number, data['captcha_id'], **pow_detail),
            **parse_abo_pair(cfg.abo_key, cfg.abo_val, lot_number),
            cfg.lib_key: cfg.lib_val,
            'biht': cfg.biht,
            'device_id': '',
            'em': Config.em,
            'ep': '123',
            'geetest': 'captcha',
            'lang': 'zh',
            'lot_number': lot_number,
            'nd': Config.nd,
            'tc': (Config.tc_mobile if self.is_mobile else Config.tc),
            'tz': self.locale.tz_dict,
            'cd': Config.cd,
            'ce': gen_ce(client_type=self.client_type, seed=self.seed),
            **{k: v for k, v in ans.items() if k != 'track'},
        }
        if 'track' in ans and ans['track'] is not None:
            payload['td_sign'] = gen_td_sign(lot_number, ans['track'])
        if self.client_type == 'android':
            assert self.android is not None
            payload['mi'] = {
                'geeid': gen_geeid(self.seed),
                'packageName': self.android.pkg_name,
                'displayName': quote(self.android.app, safe="-_.!~*'()"),
                'appVer': self.android.app_version,
                'build': self.android.build,
                'clientVersion': self.android.sdk_version,
            }
        if data['guard']:
            payload.update(Config.gee_guard)

        return build_w(json.dumps(payload, separators=(',', ':')), int(data['pt']))

    @classmethod
    def auto_solve(
        cls,
        data: WPayload,
        *,
        pointer_type: PointerType = PointerType.MOUSE,
    ) -> dict[str, Any]:
        ct = data['captcha_type']
        solver = cls._solvers.get(ct)
        if solver is None:
            raise NotImplementedError(f'risk_type {ct} not implemented')

        ans: dict[str, Any] = {}
        match data['captcha_type']:
            case 'ai':
                pass  # Ai not need to solve, just return empty answer
            case 'slide':
                set_left = solver(data['bg'], data['slice'], data['ypos'])
                ans['setLeft'] = set_left
                ans['userresponse'] = set_left / 1.0059466666666665 + 2
                ans['track'], ans['passtime'] = gen_slide_track(
                    set_left, pointer_type=pointer_type
                )
            case 'svg_seed' | 'svg_icon':
                from .solver.svg import frame_times, grid_cols

                layer, point, *rest = solver(data['question_path'], data['answer_path'])
                start, end = frame_times(data['question_path'])[layer]
                ans['userresponse'] = point
                ans['passtime'] = random.randint(start + 50, end - 50)
                cols = rest[0] if rest else grid_cols(data['question_path'])
                ans['track'] = gen_svg_track(
                    point, cols, ans['passtime'], pointer_type=pointer_type
                )
            case 'match':
                cells = solver(data['ques'])
                if cells is None:
                    raise NotImplementedError('match: no matching-swap found')
                ans['userresponse'] = cells
                ans['track'], ans['passtime'] = gen_match_track(
                    cells, pointer_type=pointer_type
                )
            case 'winlinze':
                cells = solver(data['ques'])
                if cells is None:
                    raise NotImplementedError('winlinze: no winning move found')
                ans['userresponse'] = cells
                ans['track'], ans['passtime'] = gen_winlinze_track(
                    cells, pointer_type=pointer_type
                )
            case 'icon':
                clicks = call_icon_solver(
                    solver,
                    data['imgs'],
                    data['ques'],
                    data.get('icon_type', 'direction'),
                )
                ans['userresponse'] = format_userresponse(clicks)
                ans['track'], ans['passtime'] = gen_click_track(
                    clicks, pointer_type=pointer_type
                )
            case 'word':
                clicks = solver(data['imgs'], data['ques'])
                ans['userresponse'] = format_userresponse(clicks)
                ans['track'], ans['passtime'] = gen_click_track(
                    clicks, pointer_type=pointer_type
                )
            case 'nine':
                cells = solver(data['imgs'], data['ques'], data['nine_nums'])
                if not cells:
                    raise NotImplementedError('nine: no cells found')
                ans['userresponse'] = cells
                ans['track'], ans['passtime'] = gen_nine_track(
                    cells, pointer_type=pointer_type
                )
            case 'phrase':
                ret = solver(data['imgs'])
                if ret and isinstance(ret[0], (list, tuple)) and len(ret[0]) == 2:
                    clicks = ret
                    ans['userresponse'] = format_userresponse(clicks)
                    ans['track'], ans['passtime'] = gen_click_track(
                        clicks, pointer_type=pointer_type
                    )
                else:
                    ans['userresponse'] = ret
                    ans['passtime'] = random.randint(1000, 2000)
            case 'space' | 'pencil':
                ans['userresponse'] = solver(data['imgs'])
                ans['passtime'] = random.randint(1000, 2000)
                # TODO: add track generation for space/pencil captchas
                # Currently, the track is not generated for these captcha types, but it can be implemented in the future if needed.
            case 'voice':
                parts = data['voice_path'].split('/')
                lang = parts[-2]
                version = parts[-3] if len(parts) >= 3 else ''
                ans['userresponse'] = solver(data['voice_audio'], lang, version)
                ans['passtime'] = random.randint(20000, 30000)
            case 'canvas':
                sc = decode_scene(data['question_path'])
                action = solver(sc)
                wait_ms = (
                    round(sc.anim['frame_count'] / sc.anim['fps'] * 1000)
                    if sc.anim
                    else 0
                )
                ans['track'], timed_action = gen_canvas_track(
                    action, wait_ms=wait_ms, pointer_type=pointer_type
                )
                ans['userresponse'] = [timed_action.to_userresponse()]
                ans['passtime'] = timed_action.passtime
            case _:
                raise NotImplementedError(
                    f'risk_type {data["captcha_type"]} not implemented'
                )

        return ans

    @classmethod
    def register_solver(cls, risk: RiskType, solver: Callable | None = None):
        """Register ``solver`` for the given ``risk`` type.

        Usage 1 (direct call)::

            Geetest.register_solver('slide', my_slide_func)

        Usage 2 (decorator factory)::

            @Geetest.register_solver('slide')
            def my_slide_func(bg, slice, ypos): ...
        """

        def decorator(fn: Callable):
            cls._solvers[risk] = fn
            return fn

        if solver is None:
            return decorator
        return decorator(solver)
