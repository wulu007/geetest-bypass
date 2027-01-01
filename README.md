<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/banner.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/banner.svg" />
    <img src="https://raw.githubusercontent.com/wulu007/geetest-bypass/main/docs/banner.svg" alt="wulu-geetest-bypass banner" />
  </picture>
</p>

<p align="center">
  <a href="https://github.com/wulu007/geetest-bypass/actions"><img alt="GitHub Actions Workflow Status" src="https://img.shields.io/github/actions/workflow/status/wulu007/geetest-bypass/ci.yml?label=CI&logo=github"></a>
  <a href="https://pypi.org/project/wulu-geetest-bypass/"><img src="https://img.shields.io/pypi/v/wulu-geetest-bypass?color=blue&logo=pypi&logoColor=white" alt="PyPI"></a>
  <a href="https://pypi.org/project/wulu-geetest-bypass/"><img src="https://img.shields.io/badge/python-3.11+-blue?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://github.com/wulu007/geetest-bypass/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License"></a>
  <a href="https://github.com/wulu007/geetest-bypass"><img src="https://img.shields.io/badge/geetest-v4-orange" alt="Geetest v4"></a>
  <a href="https://github.com/wulu007/geetest-bypass/issues/32"><img src="https://img.shields.io/badge/clients-web%20%7C%20android-brightgreen" alt="Clients"></a>
  <a href="https://pypi.org/project/wulu-geetest-bypass/"><img src="https://static.pepy.tech/personalized-badge/wulu-geetest-bypass?period=total&units=INTERNATIONAL_SYSTEM&left_color=BLACK&right_color=GREEN&left_text=downloads" alt="downloads"></a>
</p>

<p align="center">
 <b>English</b> | <a href="./README.zh-CN.md"><b>简体中文</b></a>
</p>

> A lightweight, pure Python library to automatically solve **Geetest Behavioral CAPTCHA v4** without Node.js or headless browsers. Features dynamic mouse trajectory simulation, 10 built-in risk type solvers, accessible voice bypass, and an extensible custom solver registry.

## ✨ Features

- 🚀 **Pure Python 3.11+** — Zero Node.js, headless browsers, or external runtime dependencies required.
- 🛡️ **Multi-Risk Type Support** — Out-of-the-box solvers for 10 risk types ([see full table](#supported-risk-types)).
- 🎯 **Human-like Track Simulation** — Dynamically generated mouse trajectories for every run (no fixed replays).
- 🔁 **Smart Auto-Retry** — One-call `resolve()` automatically retries up to 3 times on transient failures.
- 🕹️ **Granular Step-by-Step Flow** — Separate `load()` and `verify()` steps for intercepting payloads and tokens.
- ♿ **Accessible Voice Bypass** — Seamlessly switch to offline speech recognition when the voice channel is enabled.
- 🔌 **Extensible Solver Registry** — Easily plug in custom OCR / Vision models, or override built-in solvers.
- 📱 **Android Client Support** — Built-in `GeeToken` generation, `w.mi` payload, WebView `User-Agent` / `Sec-Ch-Ua` alignment, and `seed`-driven device fingerprints.
- 🌐 **Advanced Networking** — Native support for proxy chains, browser TLS fingerprint emulation, and custom headers.

<a id="supported-risk-types"></a>
## 🧩 Supported Risk Types

| Type       | Description              | Dependency | Support |
| ---------- | ------------------------ | ---------- | ------- |
| `ai`       | Silent verification      | none       | ✅      |
| `canvas`   | Interactive canvas       | none       | ✅      |
| `slide`    | Slider puzzle            | `[slide]`  | ✅      |
| `match`    | 3×3 connect              | none       | ✅      |
| `winlinze` | Gomoku                   | none       | ✅      |
| `svg_seed` | SVG 3x3 image selection  | `[svg]`    | ✅      |
| `svg_icon` | SVG 2x2 icon selection   | `[svg]`    | ✅      |
| `voice`    | Voice verification       | `[voice]`  | ✅      |
| `icon`     | Direction icon click     | `[icon]`   | ✅      |
|            | Similarity icon click    | `[icon]`   | 🧪      |
| `word`     | Word click               | `[word]`   | ✅      |
| `nine`     | Nine-grid                | `[nine]`   | 🧪      |
| `phrase`   | Phrase click order       | `[phrase]` | ✅      |
| `pencil`   | Doodle                   | none       | ❌      |
| `space`    | Spatial reasoning        | none       | ❌      |

The `Dependency` column refers to the [dependency groups](#installation) below.

- ✅ — Built-in solver, ready to use.
- 🧪 — Experimental solver; not fully validated.
- ❌ — No built-in solver; register your own via [custom solvers](#register-custom-solvers).

📊 Measured pass rate and latency per type: [BENCHMARK](docs/BENCHMARK.md).

<a id="installation"></a>
## 📦 Installation

`uv` is recommended (faster, more modern Python package manager):

```bash
uv add "wulu-geetest-bypass[all]"
```

You can also use `pip`:

```bash
pip install "wulu-geetest-bypass[all]"
```

Dependency groups (install only what you need):

```bash
# voice verification
uv add "wulu-geetest-bypass[voice]"

# slide puzzle (requires opencv)
uv add "wulu-geetest-bypass[slide]"

# SVG icon & seed selection
uv add "wulu-geetest-bypass[svg]"

# icon click (direction & similarity questions)
uv add "wulu-geetest-bypass[icon]"
gt-pull download icon  # prefetch the model

# phrase captcha (click the four characters in phrase order)
uv add "wulu-geetest-bypass[phrase]"
gt-pull download phrase  # prefetch the models

# Install everything
uv add "wulu-geetest-bypass[all]"
```

### Command line

> **New in 0.5.0.** The `gt-pull` command and the `wulu_geetest_bypass.fetcher`
> entry point group do not exist in 0.4.x and earlier. Upgrade with
> `uv add -U wulu-geetest-bypass`.

The package installs a `gt-pull` command. Extensions that ship a large model
register a downloader through the `wulu_geetest_bypass.fetcher` entry point group,
and the CLI discovers them — one command covers all of them:

```bash
gt-pull status                   # installed plugins and their cached assets
gt-pull download <name>          # one plugin's assets; cached files are skipped
gt-pull download --all           # every registered plugin
gt-pull download --all --force   # re-download from scratch
```

Models are fetched on first use anyway; the command is for prefetching, e.g. when
baking them into an image. Extension models live on HuggingFace — set `HF_ENDPOINT`
(e.g. `https://hf-mirror.com`) before running the command to route through a mirror.

For extension authors: register a `pooch.Pooch` — or a zero-argument factory that
returns one — under the same entry point group; the entry point name becomes the CLI
argument. The discovery logic is `wulu_geetest_bypass.cli.discover_fetchers`.

## 🚀 Quick Start

```python
import asyncio
from wulu_geetest_bypass import Geetest


async def main():
    g = Geetest(captcha_id='your_captcha_id', risk_type='slide')
    result = await g.resolve()
    print(result)
    # {
    #     "captcha_id": "xxx",
    #     "lot_number": "xxx",
    #     "pass_token": "xxx",
    #     "gen_time": "xxx",
    #     "captcha_output": "xxx"
    # }


asyncio.run(main())
```

That is all you need for the common case. See [Advanced Usage](#advanced-usage) for retry control, the step-by-step flow, voice mode, custom solvers, and HTTP configuration.

<a id="advanced-usage"></a>
## 💡 Advanced Usage

### Automatic retry and one-call `resolve()`

`resolve()` is `load()` + `verify()` in one call, with automatic retry on failure:

```python
g = Geetest(captcha_id='your_captcha_id', risk_type='slide')
result = await g.resolve()  # default: up to 3 attempts
result = await g.resolve(retry=5)  # override the attempt count
```

On the final failure it raises `VerifyError` instead of returning a partial result.

### Step-by-step flow: `load()` → `verify()`

When you need to intervene between the two stages (log, inspect the payload, run your own recognition), call them separately:

```python
g = Geetest(captcha_id='your_captcha_id', risk_type='slide')
data = (
    await g.load()
)  # init data: captcha_type, lot_number, payload, process_token, pow_detail, ...
response = await g.verify(data)  # full response: status + data
```

`load()` returns a dict whose fields can be passed directly into `verify()`. The return types are listed under [Data Models](#data-models).

### Accessible (voice) mode

Some Geetest v4 sites enable the voice channel (accessible mode) server-side. When a site supports it, **regardless of the original risk type**, you can force voice verification via `voice=True`, bypassing the original slider / click behavioral checks:

```python
# Originally a slide verification, but the site supports accessible mode
g = Geetest(captcha_id='your_captcha_id', risk_type='slide', voice=True)
result = await g.resolve()
```

The flow becomes: load voice captcha → download audio → recognize digits offline → submit verification. No browser environment or image recognition needed.

> **Note**: Not all sites enable the accessible channel. If unsupported, the `show_voice` field in `load()` returns `false`, and setting `voice=True` has no effect — the original `risk_type` is still used.

### Register custom solvers

For risk types without built-in support, inject a custom solver via `register_solver`:

```python
from wulu_geetest_bypass import Geetest


def solve_icon(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]: ...


Geetest.register_solver('icon', solve_icon)
```

Once registered, `generate_w()` calls it automatically with the corresponding payload fields. **Click/draw solvers return normalized coordinates in `[0, 1]` relative to the verification image** — the library takes care of scaling them to the window/payload formats (e.g. `userresponse` uses image-based percent × 10000) and of generating the click tracks (including the final submit-button click for `icon`/`word`/`phrase`):

| Type                          | Solver signature                                              |
| ----------------------------- | ------------------------------------------------------------- |
| `icon`                        | `(imgs: bytes, ques: list[bytes][, icon_type: IconType]) -> list[tuple[float, float]]` |
| `word`                        | `(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]` |
| `phrase`                      | `(imgs: bytes) -> list[tuple[float, float]]`                  |
| `nine`                        | `(imgs: bytes, ques: list[bytes], nine_nums: int) -> list[tuple[int, int]]` |
| `pencil`                      | `(imgs: bytes) -> list`                                       |
| `space`                       | Not built-in separately; Geetest routes `space` to `svg_icon` (solved by the SVG solver) |

Built-in solvers can also be overridden, either by passing the solver directly or as a decorator:

```python
Geetest.register_solver('slide', my_custom_slide_solver)
```

```python
@Geetest.register_solver('slide')
def my_custom_slide_solver(bg, slice, ypos): ...
```

### Android client (`client_type='android'`)

Pass `client_type='android'` together with an [`AndroidConfig`](#configuration--geetestoptions) describing the host app. An instance-level `seed` (auto-generated if omitted) keeps the device preset, WebView `User-Agent` / `Sec-Ch-Ua` headers, TLS emulation, `ce`, `mi.geeid`, and `GeeToken` aligned:

```python
from wulu_geetest_bypass import AndroidConfig, Geetest

g = Geetest(
    captcha_id='your_captcha_id',
    risk_type='slide',
    client_type='android',
    seed='device-001',
    android=AndroidConfig(
        app='MyApp',
        pkg_name='com.example.app',
        pkg_sign='AA:BB:CC:...',
        app_version='1.0.0',
        build='100',
    ),
)
result = await g.resolve()
```

> **Note**: On Android, `User-Agent`, `Sec-Ch-Ua*`, and `X-Requested-With` are derived from `seed` and `AndroidConfig` so HTTP headers stay consistent with `ce` and `GeeToken`.

### GeeGuard (`WebConfig` / `AndroidConfig`)

`GeeGuard` supports both Web (`g5/gd.js`) and Android (`GeeToken`) risk-control tokens and works as a sync or async context manager:

```python
from wulu_geetest_bypass import GeeGuard, Locale, WebConfig

async with GeeGuard(
    'your_app_id',
    WebConfig(page_url='https://example.com/login', locale=Locale.ZH_CN),
) as guard:
    token = await guard.resolve({'scene': 'login'})
```

For Android, pass `AndroidConfig(...)` (with optional `preset: DevicePreset | None`) instead of `WebConfig`; `submit_receipt()` returns a `GeeGuardReceipt` exposing `effective_token`, `gee_token`, `responded_gee_token`, `gee_id` (Android), and `local_id` (Web).

### Proxy and HTTP client configuration

`Geetest` forwards HTTP options to `wreq.Client(**client_options)`, so proxies, custom headers, and client emulation are configured once at construction time via `client_options`:

```python
g = Geetest(
    captcha_id='your_captcha_id',
    risk_type='slide',
    client_options={
        'proxy': 'http://127.0.0.1:8080',
        'headers': {'Accept-Language': 'zh-CN,zh;q=0.9'},
    },
)
```

## 📖 API Reference

### Configuration — `Geetest(**options)`

| Parameter        | Type                  | Description                                                            |
| ---------------- | --------------------- | ---------------------------------------------------------------------- |
| `captcha_id`     | `str`                 | Verification ID (required)                                             |
| `risk_type`      | `RiskType`            | Risk type, default `'ai'`                                              |
| `client_type`    | `ClientType`          | Client type, `'web'` / `'web_mobile'` / `'android'` / `'ios'`          |
| `lang`           | `Lang`                | Language, `'zho'` / `'eng'` / `'fra'` / `'deu'` and 13 more            |
| `locale`         | `Locale`              | Client timezone & languages (`Locale.ZH_CN` by default; `Locale.EN_US`, `Locale.JA_JP`, etc.) |
| `tz`             | `TimezoneConfig`      | *Deprecated* — use `locale` instead (`{'name': 'Asia/Shanghai', 'offset': 480}` fallback) |
| `voice`          | `bool`                | Enable accessible voice verification (requires `[voice]`)              |
| `seed`           | `str \| int`          | Seed for deterministic device preset, UA, emulation, `ce`, `GeeToken`  |
| `android`        | `AndroidConfig`       | Host app metadata (`app`, `pkg_name`, `pkg_sign`, `app_version`, `build`, optional `preset`); required when `client_type='android'` |
| `client_options` | `wreq.ClientConfig`   | Kwargs dict passed to `wreq.Client(...)` (proxy, headers, emulation)   |
| `pt`             | `Encryption \| None`  | Encryption mode (`0` / `1` / `2`); auto-selected when omitted          |

### Data models

`load() -> dict` returns init data containing `captcha_type`, `lot_number`, `payload`, `process_token`, `pow_detail` and other fields, passable directly into `verify()`.

`verify(data) -> VerifyResponse`:

```python
class VerifyResponse:
    status: str  # "success" / "error"
    data: VerifyData  # VerifyDataSuccess | VerifyDataFail, discriminated by `result`


class VerifyDataSuccess:  # result == "success"
    lot_number: str
    result: str
    fail_count: int
    seccode: Seccode  # success only
    score: str
    payload: str
    process_token: str
    payload_protocol: int


class VerifyDataFail:  # result == "fail" / "forbidden" / "continue" — no seccode
    lot_number: str
    result: str
    fail_count: int
    score: str
    payload: str
    process_token: str
    payload_protocol: int
```

`resolve(retry=3) -> Seccode`:

```python
class Seccode:
    captcha_id: str
    lot_number: str
    pass_token: str
    gen_time: str
    captcha_output: str
```

| Parameter | Type  | Description                          |
| --------- | ----- | ------------------------------------ |
| `retry`   | `int` | Retries on `fail`, default `3`; `forbidden` raises at once |

### Exceptions

| Exception      | Description                                                           |
| -------------- | --------------------------------------------------------------------- |
| `GeetestError` | Base class of all custom exceptions                                   |
| `VerifyError`  | `/verify` did not return `success`; carries `.result` / `.fail_count` |

`VerifyError.result` is the raw server value: `fail` (scored and rejected — wrong answer,
bad headers or low risk score; retryable), `forbidden` (rejected before scoring — an
IP-level rate limit, not an answer problem; back off or change the exit IP) or `continue`
(another round of the same challenge is wanted, `match` only).

## ⚖️ Disclaimer

This project is for learning and research purposes only. Users should comply with applicable laws and platform terms of service; any illegal use is prohibited. The author assumes no responsibility for any legal issues arising from the use of this project.

## 🤝 Support & Updates

- This project continuously tracks Geetest v4 behavioral verification changes and updates the bypass logic and solvers promptly.
- Please open an [Issue](https://github.com/wulu007/geetest-bypass/issues) if you encounter problems, and PRs are welcome.
- If this project helps you, feel free to give it a ⭐ Star to encourage continued development.

## 🙏 Credits

The direction `icon` solver uses a third-party YOLO model rather than one trained here. Both
the ONNX file and the direction mapping table in `_config.py` come from
[gaogzhen/GeekedTest](https://github.com/gaogzhen/GeekedTest) under the MIT License —
see [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md) for the full text.

The `phrase` solver's ordering model is fine-tuned from
[uer/chinese_roberta_L-2_H-128](https://huggingface.co/uer/chinese_roberta_L-2_H-128),
one of the Chinese RoBERTa Miniatures pre-trained by
[UER-py](https://github.com/dbiir/UER-py) on CLUECorpusSmall. The upstream model card
declares no license — see [THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md).

Thanks also to [xKiian/GeekedTest](https://github.com/xKiian/GeekedTest), which
gaogzhen/GeekedTest builds on.

## 📄 License

Released under the MIT License — see [LICENSE](./LICENSE).
