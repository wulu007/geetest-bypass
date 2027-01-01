from __future__ import annotations

import base64
import struct
import zlib
from dataclasses import dataclass
from typing import Any, Literal, NamedTuple


class ShapeLayer(NamedTuple):
    """Static vector polygon layer (each item is a sub-polygon)."""

    fill: str
    points: tuple[tuple[tuple[int, int], ...], ...]
    opacity: float | None = None


class TapeItem(NamedTuple):
    """Per-frame tape track for a dynamic layer."""

    frames: tuple[tuple[int, ...], ...]
    base: tuple[int, ...] | None = None

    def pos_at(self, frame: int) -> tuple[float, float] | None:
        """Return ``(tx, ty)`` in px if ``frame`` has a visible affine matrix."""
        if not 0 <= frame < len(self.frames):
            return None
        fr = self.frames[frame]
        if len(fr) < 6 or (fr[0] == 0 and fr[3] == 0):
            return None
        return fr[4] / 10, fr[5] / 10

    def active_positions(self) -> list[tuple[int, float, float]]:
        """Return ``(frame_idx, tx, ty)`` for every visible affine frame."""
        return [
            (f, fr[4] / 10, fr[5] / 10)
            for f, fr in enumerate(self.frames)
            if len(fr) >= 6 and (fr[0] != 0 or fr[3] != 0)
        ]


class DragTarget(NamedTuple):
    """Draggable target or candidate definition."""

    origin: tuple[float, float]
    hitbox: tuple[float, float, float, float]
    layers: tuple[ShapeLayer, ...]


@dataclass(frozen=True, slots=True)
class DynLayer:
    """Style metadata for a dynamic layer."""

    fill: str
    opacity: float | None = None
    pts: float | None = None
    ring: bool = False
    primitive: str | None = None
    sides: int | None = None


@dataclass(frozen=True, slots=True)
class ScenePacket:
    """Decoded Geetest v4 canvas ``question_path`` packet."""

    w: int
    h: int
    bg: str
    palette: tuple[str, ...]
    below: tuple[ShapeLayer, ...]
    above: tuple[ShapeLayer, ...]
    dyn: tuple[DynLayer, ...]
    interaction: dict[str, Any]
    anim: dict[str, Any] | None = None
    tape: tuple[tuple[TapeItem, ...], ...] | None = None
    raster: dict[str, Any] | None = None
    control: dict[str, Any] | None = None
    version: int = 2

    @property
    def render_mode(self) -> Literal['tape', 'anim', 'raster', 'static']:
        if self.tape is not None:
            return 'tape'
        if self.anim is not None:
            return 'anim'
        if self.raster is not None:
            return 'raster'
        return 'static'

    @property
    def tape_items(self) -> tuple[TapeItem, ...]:
        """Return the primary :class:`TapeItem` for each dynamic layer."""
        if self.tape is None:
            return ()
        return tuple(items[0] for items in self.tape if items and items[0].frames)


class _Reader:
    def __init__(self, data: bytes) -> None:
        self.b = data
        self.pos = 0

    def byte(self) -> int:
        if self.pos >= len(self.b):
            raise ValueError('unexpected eof')
        v = self.b[self.pos]
        self.pos += 1
        return v

    def uint(self) -> int:
        r = 0
        s = 1
        for _ in range(5):
            c = self.byte()
            r += (c & 0x7F) * s
            if not (c & 0x80):
                return r
            s *= 128
        raise ValueError('uint overflow')

    def sint(self) -> int:
        v = self.uint()
        return -(v + 1) // 2 if v % 2 else v // 2

    def take(self, n: int) -> bytes:
        if n > len(self.b) - self.pos:
            raise ValueError('unexpected eof')
        v = self.b[self.pos : self.pos + n]
        self.pos += n
        return v

    def end(self) -> None:
        if self.pos != len(self.b):
            raise ValueError(f'trailing {len(self.b) - self.pos} bytes')


def _decompress_packet(blob: str) -> bytes:
    data = base64.b64decode(blob, validate=True)
    if not data:
        raise ValueError('empty scene packet')
    if data[0] == 2:
        if len(data) < 9:
            raise ValueError('truncated compressed header')
        comp_len, raw_len = struct.unpack('<II', data[1:9])
        if comp_len != len(data) - 9:
            raise ValueError(
                f'compressed length mismatch: {comp_len} != {len(data) - 9}'
            )
        data = zlib.decompress(data[9:], -15)
        if len(data) != raw_len:
            raise ValueError(f'uncompressed length mismatch: {len(data)} != {raw_len}')
    return data


def _shape_meta(rd: _Reader, palette: tuple[str, ...]) -> tuple[str, float | None]:
    fill = palette[rd.uint()]
    opacity = rd.sint() / 1e6 if rd.byte() & 1 else None
    return fill, opacity


def _read_sints(rd: _Reader) -> list[int]:
    sub = _Reader(rd.take(rd.uint()))
    vals: list[int] = []
    while sub.pos < len(sub.b):
        vals.append(sub.sint())
    return vals


def _read_points(rd: _Reader) -> tuple[tuple[tuple[int, int], ...], ...]:
    vals = _read_sints(rd)
    polys: list[tuple[tuple[int, int], ...]] = []
    i = 0
    while i < len(vals):
        cnt = vals[i]
        i += 1
        if not 3 <= cnt <= 256:
            raise ValueError(f'invalid polygon vertex count: {cnt}')
        poly: list[tuple[int, int]] = []
        x = y = 0
        for _ in range(cnt):
            x += vals[i]
            y += vals[i + 1]
            i += 2
            poly.append((x, y))
        polys.append(tuple(poly))
    return tuple(polys)


def _read_deltas(rd: _Reader, stride: int, keys: int) -> tuple[int, ...]:
    vals = _read_sints(rd)
    if len(vals) != stride * keys:
        raise ValueError(f'delta length mismatch: {len(vals)} != {stride * keys}')
    for i in range(len(vals)):
        if i >= stride:
            vals[i] += vals[i - stride]
        if not -1_000_000 <= vals[i] <= 1_000_000:
            raise ValueError(f'delta value out of range: {vals[i]}')
    return tuple(vals)


def _read_layers(rd: _Reader, palette: tuple[str, ...]) -> tuple[ShapeLayer, ...]:
    out: list[ShapeLayer] = []
    for _ in range(rd.uint()):
        fill, opacity = _shape_meta(rd, palette)
        out.append(ShapeLayer(fill=fill, points=_read_points(rd), opacity=opacity))
    return tuple(out)


def _check_pts(v: list[int]) -> None:
    i = 0
    while i < len(v):
        c = v[i]
        i += 1 + 2 * c
        if i > len(v):
            raise ValueError('malformed tape polygon')


def _require_section(sections: dict[int, bytes], tag: int) -> _Reader:
    if tag not in sections:
        raise ValueError(f'missing required section {tag}')
    return _Reader(sections[tag])


def _decode_anim(
    sec: bytes, palette: tuple[str, ...]
) -> tuple[list[DynLayer], dict[str, Any]]:
    p = _Reader(sec)
    anim: dict[str, Any] = {
        'fps': p.uint(),
        'loop': bool(p.byte()),
        'frame_count': p.uint(),
        'key_count': p.uint(),
        'codec': 'delta-varint-base64',
        'strides': [],
        'data': [],
    }
    dyn: list[DynLayer] = []
    for _ in range(p.uint()):
        fill, opacity = _shape_meta(p, palette)
        kind = p.byte()
        if kind == 0:
            layer = DynLayer(
                fill=fill, opacity=opacity, primitive='regular-polygons', sides=p.uint()
            )
        else:
            layer = DynLayer(
                fill=fill, opacity=opacity, pts=p.sint() / 1000, ring=(kind == 2)
            )
        stride = p.uint()
        anim['strides'].append(stride)
        anim['data'].append(_read_deltas(p, stride, anim['key_count']))
        dyn.append(layer)
    p.end()
    return dyn, anim


def _decode_tape(
    sec: bytes, palette: tuple[str, ...]
) -> tuple[list[DynLayer], tuple[tuple[TapeItem, ...], ...], dict[str, Any]]:
    p = _Reader(sec)
    n = p.uint()
    dyn: list[DynLayer] = []
    for _ in range(n):
        fill, opacity = _shape_meta(p, palette)
        pts = p.uint() / 1000
        ring = bool(p.byte())
        dyn.append(DynLayer(fill=fill, opacity=opacity, pts=pts or None, ring=ring))
    q = _Reader(p.take(p.uint()))
    p.end()

    anim = {'fps': q.uint(), 'loop': bool(q.uint()), 'frame_count': q.uint()}
    if q.uint() != n:
        raise ValueError('tape layer count mismatch')

    def read_frame() -> list[int]:
        k = q.uint()
        return [q.sint() for _ in range(k)]

    def read_frames(is_base: bool, is_pts: bool) -> tuple[tuple[int, ...], ...]:
        prev: list[int] = []
        arr: list[tuple[int, ...]] = []
        for _ in range(anim['frame_count']):
            v = read_frame()
            v = [v[i] + (prev[i] if i < len(prev) else 0) for i in range(len(v))]
            if is_base:
                if len(v) != 6:
                    raise ValueError(f'expected 6-element affine matrix, got {len(v)}')
            elif is_pts:
                if len(v) % 2 != 0:
                    raise ValueError(f'expected even point array, got {len(v)}')
            else:
                _check_pts(v)
            arr.append(tuple(v))
            prev = v
        return tuple(arr)

    tape: list[tuple[TapeItem, ...]] = []
    for i in range(n):
        items: list[TapeItem] = []
        if q.uint() & 1:
            if dyn[i].pts is not None:
                raise ValueError('grouped tape cannot specify pts')
            for _ in range(q.uint()):
                hb = bool(q.uint())
                base: tuple[int, ...] | None = None
                if hb:
                    raw_base = read_frame()
                    _check_pts(raw_base)
                    base = tuple(raw_base)
                items.append(TapeItem(frames=read_frames(hb, False), base=base))
        else:
            items.append(TapeItem(frames=read_frames(False, dyn[i].pts is not None)))
        tape.append(tuple(items))
    q.end()
    return dyn, tuple(tape), anim


def _decode_raster(sections: dict[int, bytes]) -> dict[str, Any]:
    p = _Reader(sections[137])
    ras: dict[str, Any] = {
        'x': p.uint(),
        'y': p.uint(),
        'w': p.uint(),
        'h': p.uint(),
        'width': p.uint(),
        'height': p.uint(),
        'cell': p.uint(),
        'dot': p.uint(),
        'dark': p.uint(),
        'light': p.uint(),
        'speed': p.uint(),
        'shift': p.uint(),
        'driftX': p.uint(),
        'driftY': p.uint(),
        'period': p.uint(),
        'phase': p.uint(),
        'opacity': p.uint(),
        'texture': p.take(p.uint()),
        'region': p.take(p.uint()),
        'overlay': p.take(p.uint()),
    }
    p.end()

    if 138 in sections:
        p = _Reader(sections[138])
        ras['motion2'] = {
            'driftX': p.uint(),
            'driftY': p.uint(),
            'period': p.uint(),
            'phase': p.uint(),
            'shift': p.uint(),
            'speed': p.uint(),
        }
        p.end()
    if 139 in sections:
        p = _Reader(sections[139])
        p.uint()
        ras['dotLayers'] = [
            {'shift': p.uint(), 'vx': p.sint() / 1000, 'vy': p.sint() / 1000}
            for _ in range(2)
        ]
        p.end()
    if 140 in sections:
        p = _Reader(sections[140])
        p.uint()
        regs = []
        for _ in range(p.uint()):
            regs.append(
                {
                    'driftX': p.uint(),
                    'driftY': p.uint(),
                    'period': p.uint(),
                    'phase': p.uint(),
                    'shift': p.uint(),
                    'speed': p.uint(),
                    'region': p.take(p.uint()),
                }
            )
        ras['regions'] = regs
        p.end()
    return ras


def _decode_interaction(
    sec: bytes, palette: tuple[str, ...], w: int, h: int
) -> dict[str, Any]:
    p = _Reader(sec)
    mode = p.byte()

    def read_target() -> DragTarget:
        a = [p.sint() / 10 for _ in range(6)]
        return DragTarget(
            origin=(a[0], a[1]),
            hitbox=(a[2], a[3], a[4], a[5]),
            layers=_read_layers(p, palette),
        )

    if mode == 0:
        out: dict[str, Any] = {'mode': 'tap'}
    elif mode == 1:
        out = {
            'mode': 'drag',
            'axis': 'xy',
            'submit': 'end',
            'bounds': (0, 0, w, h),
            'target': read_target(),
        }
    else:
        out = {
            'mode': 'drag',
            'axis': 'xy',
            'submit': 'end',
            'bounds': (0, 0, w, h),
            'candidates': tuple(read_target() for _ in range(p.uint())),
        }
    p.end()
    return out


def _decode_control(sec: bytes, palette: tuple[str, ...]) -> dict[str, Any]:
    p = _Reader(sec)
    kind = p.byte()
    out: dict[str, Any] = {'kind': ('stroke', 'rotate', 'rate')[kind]}
    if kind:
        div = 10 if kind == 1 else 1000
        out['cx'] = p.sint() / div
        out['cy'] = p.sint() / div
    if kind == 2:
        out['min'] = p.sint() / 1000
        out['max'] = p.sint() / 1000
        out['value'] = p.sint() / 1000
        out['scale'] = p.sint() / 1000
        out['layers'] = _read_layers(p, palette)
    p.end()
    return out


def decode_scene(question_path: str) -> ScenePacket:
    """Decode a Geetest v4 canvas ``question_path`` binary blob into a :class:`ScenePacket`."""
    data = _decompress_packet(question_path)
    r = _Reader(data)
    if r.byte() != 1:
        raise ValueError('unsupported scene packet version')

    sections: dict[int, bytes] = {}
    while r.pos < len(data):
        tag = r.byte()
        ln = r.uint()
        sec = r.take(ln)
        if 129 <= tag <= 140:
            if tag in sections:
                raise ValueError(f'duplicate section {tag}')
            sections[tag] = sec
        elif tag & 0x80:
            raise ValueError(f'bad tag {tag}')

    p = _require_section(sections, 130)
    palette = tuple('#' + p.take(3).hex() for _ in range(p.uint()))
    p.end()

    p = _require_section(sections, 129)
    w, h, bg = p.uint(), p.uint(), palette[p.uint()]
    p.end()

    p = _require_section(sections, 131)
    below = _read_layers(p, palette)
    p.end()

    p = _require_section(sections, 132)
    above = _read_layers(p, palette)
    p.end()

    dyn: list[DynLayer] = []
    anim: dict[str, Any] | None = None
    tape: tuple[tuple[TapeItem, ...], ...] | None = None
    raster: dict[str, Any] | None = None

    if 133 in sections:
        dyn, anim = _decode_anim(sections[133], palette)
    if 135 in sections:
        dyn, tape, anim = _decode_tape(sections[135], palette)
    if 137 in sections:
        raster = _decode_raster(sections)

    interaction = _decode_interaction(_require_section(sections, 134).b, palette, w, h)
    control = _decode_control(sections[136], palette) if 136 in sections else None

    return ScenePacket(
        w=w,
        h=h,
        bg=bg,
        palette=palette,
        below=below,
        above=above,
        dyn=tuple(dyn),
        interaction=interaction,
        anim=anim,
        tape=tape,
        raster=raster,
        control=control,
    )
