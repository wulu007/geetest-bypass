import json
import re
from functools import cache
from importlib.resources import files
from typing import ClassVar, NamedTuple

from ._exceptions import ConfigError


class Patrol(NamedTuple):
    biht: str
    lib_key: str
    lib_val: str
    abo_key: str
    abo_val: str
    # Defaulted rather than removed: tracking has been mandatory since v1.9.7 and the
    # extractor no longer records it, so an entry may or may not carry it. Entries that
    # were written while it was recorded still win. Retire the field once they age out.
    track_enable: bool = True


class GctEntry(NamedTuple):
    gct_key: str
    gct_val: str


def _load_json_dict(name: str) -> dict[str, dict]:
    path = files('wulu_geetest_bypass').joinpath('data', name)
    try:
        raw = json.loads(path.read_text(encoding='utf-8'))
    except OSError as e:
        raise ConfigError(f'{name} is unreadable: {e}') from e
    except ValueError as e:
        raise ConfigError(f'{name} is not valid JSON') from e
    if not isinstance(raw, dict):
        raise ConfigError(f'{name} is not a JSON object')
    return raw


class Config:
    gee_guard: ClassVar = {
        'roe': {
            'aup': '3',
            'sep': '3',
            'egp': '3',
            'auh': '3',
            'rew': '3',
            'snh': '3',
            'res': '3',
            'cdc': '3',
        }
    }

    em: ClassVar = {
        'cp': 0,
        'ek': '11',
        'nt': 0,
        'ph': 0,
        'sc': 0,
        'si': 0,
        'wd': 1,
    }

    # NodeEnvHoneypot vector (v1.9.9+): one slot per probe, all zero for a real browser.
    nd: ClassVar = [0, 0, 0, 0, 0, 0, 0]

    # Touch capability (v1.9.9+): maxTouchPoints / createEvent('TouchEvent') / ontouchstart.
    # Desktop non-touch Chrome throws NotSupportedError on createEvent('TouchEvent') (te=False),
    # whereas touch-enabled mobile browsers / Android WebView support it (te=True).
    tc: ClassVar = {'mtp': 0, 'te': False, 'ts': False}
    tc_mobile: ClassVar = {'mtp': 5, 'te': True, 'ts': True}

    # DevTools/CDP probe vector (v1.9.10+): all zero (MISS) for a clean browser.
    cd: ClassVar = [0, 0, 0]

    _patrols: ClassVar[dict[str, Patrol]] = {}

    @staticmethod
    def _ver(static_path: str | None) -> str:
        return (static_path or '').removeprefix('/v4/static/')

    @classmethod
    def register_patrol(cls, static_path: str, patrol: Patrol) -> None:
        """Register patrol values for a build, taking priority over ``data/*.json``.

        Also the escape hatch for a build the daily job has not recorded yet::

            Config.register_patrol('/v4/static/v1.9.7-fc2ddc', Patrol(...))

        To change a single field of a known build, start from its resolved values::

            cfg = Config.from_static_path('/v4/static/v1.9.7-fc2ddc')
            Config.register_patrol('/v4/static/v1.9.7-fc2ddc', cfg._replace(lib_key='x'))
        """
        cls._patrols[cls._ver(static_path)] = patrol

    @classmethod
    def from_static_path(cls, static_path: str | None) -> Patrol:
        """Resolve the patrol values of the build a site is serving.

        ``static_path`` comes from the ``/load`` response, e.g.
        ``/v4/static/v1.9.7-fc2ddc``. Each ``data/*.json`` is read at most once.
        There is deliberately no fallback: values from another build are rejected
        by the server with an opaque failure.
        """
        ver = cls._ver(static_path)
        # Must stay in sync with the /^(v?\d+\.\d+\.\d+)/ in scripts/extract-config.mjs.
        major = re.match(r'v?\d+\.\d+\.\d+', ver)
        if major is None:
            raise ConfigError(f'unsupported static_path: {static_path!r}')

        name = f'{major[0]}-config.json'
        if ver not in cls._patrols:
            cls._load(name)
        patrol = cls._patrols.get(ver)
        if patrol is None:
            raise ConfigError(f'no config for {ver} in {name}')
        return patrol

    @classmethod
    def _load(cls, name: str) -> None:
        raw = _load_json_dict(name)
        try:
            # setdefault, so an entry registered by the user survives the file load.
            for ver, entry in raw.items():
                cls._patrols.setdefault(ver, Patrol(**entry))
        except TypeError as e:
            raise ConfigError(f'{name} has a malformed entry: {e}') from e


@cache
def _load_gct_entries() -> dict[str, GctEntry]:
    raw = _load_json_dict('geeguard-gct.json')
    try:
        return {build: GctEntry(**entry) for build, entry in raw.items()}
    except TypeError as e:
        raise ConfigError(f'geeguard-gct.json has a malformed entry: {e}') from e


class GctConfig:
    """GeeGuard Web ``_gct`` self-hash lookup backed by ``data/geeguard-gct.json``."""

    _URL_RE = re.compile(r'/(v?\d+\.\d+\.\d+)/js/geeGuard\.([0-9a-fA-F]+)\.js(?:$|\?)')
    _overrides: ClassVar[dict[str, GctEntry]] = {}

    @classmethod
    def _parse_build(cls, build_or_url: str) -> str:
        text = build_or_url.strip()
        if m := cls._URL_RE.search(text):
            return f'{m[1]}-{m[2]}'
        return text

    @classmethod
    def register(cls, build_or_url: str, entry: GctEntry) -> None:
        """Register a GeeGuard ``_gct`` entry for a build or script URL."""
        cls._overrides[cls._parse_build(build_or_url)] = entry

    @classmethod
    def default(cls) -> GctEntry:
        """Return the latest ``_gct`` entry from ``data/geeguard-gct.json``."""
        if not (entries := _load_gct_entries()):
            raise ConfigError('geeguard-gct.json has no entries')
        latest = next(reversed(entries))
        return cls._overrides.get(latest, entries[latest])

    @classmethod
    def from_build(cls, build_or_url: str | None = None) -> GctEntry:
        """Resolve a GeeGuard ``_gct`` entry from ``vX.Y.Z-<hash>`` or script URL."""
        if build_or_url is None:
            return cls.default()
        build = cls._parse_build(build_or_url)
        if not build:
            raise ConfigError(f'unsupported GeeGuard build: {build_or_url!r}')
        if entry := cls._overrides.get(build) or _load_gct_entries().get(build):
            return entry
        raise ConfigError(f'no config for {build} in geeguard-gct.json')
