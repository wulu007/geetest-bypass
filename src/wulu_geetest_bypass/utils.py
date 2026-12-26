import inspect
import json
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from wreq import HeaderMap

from ._type import IconType


def format_userresponse(clicks: list[tuple[float, float]]) -> list[list[int]]:
    """Convert a list of (x, y) clicks to the userresponse format."""
    return [[round(x * 10000), round(y * 10000)] for x, y in clicks]


def unwrap_jsonp(text: str) -> dict:
    t = text.strip()
    return json.loads(t[t.index('(') + 1 : t.rindex(')')])


def gt_callback() -> str:
    return f'geetest_{int(time.time() * 1000)}'


def detect_icon_type(paths: Sequence[str]) -> IconType:
    """Infer icon captcha subtype from ``/load`` ``ques`` resource paths."""
    if any('icon_arrows' in p or 'icon_material' in p for p in paths):
        return 'direction'
    if any(p.lstrip('/').startswith('static_resources/icon/') for p in paths):
        return 'similarity'
    return 'direction'


def call_icon_solver(
    solver: Callable[..., Any],
    imgs: bytes,
    ques: list[bytes],
    icon_type: IconType = 'direction',
) -> list[tuple[float, float]]:
    """Invoke an ``icon`` solver, passing ``icon_type`` only if accepted."""
    try:
        params = inspect.signature(solver).parameters.values()
    except (ValueError, TypeError):
        return solver(imgs, ques)

    positional = sum(
        1
        for p in params
        if p.kind
        in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
    )
    if positional >= 3 or any(
        p.kind is inspect.Parameter.VAR_POSITIONAL for p in params
    ):
        return solver(imgs, ques, icon_type)
    return solver(imgs, ques)


def merge_headers(
    base: Mapping[str, str],
    extra: HeaderMap | Mapping[str, str] | None = None,
) -> HeaderMap:
    """Build a :class:`wreq.HeaderMap` from ``base`` and optional ``extra`` headers."""
    headers = HeaderMap(dict(base))
    if isinstance(extra, HeaderMap):
        for k, val in extra:
            headers[bytes(k).decode('latin-1')] = bytes(val).decode('latin-1')
    elif extra:
        for k, val in extra.items():
            headers[k] = val
    return headers
