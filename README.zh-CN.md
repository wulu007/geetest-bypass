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
 <a href="./README.md"><b>English</b></a> | <b>简体中文</b>
</p>

> 一个轻量级纯 Python 库，无需 Node.js 或无头浏览器即可自动通过 **极验行为验证 v4（Geetest Behavioral CAPTCHA v4）**。具备动态鼠标轨迹仿真、10 种内置风险类型求解器、无障碍语音绕过，以及可扩展的自定义求解器注册机制。

## ✨ 特性

- 🚀 **纯 Python 3.11+** — 零 Node.js、零无头浏览器、零外部运行时依赖。
- 🛡️ **多风险类型支持** — 开箱即用的 10 种风险类型求解器（[完整表格见下](#supported-risk-types)）。
- 🎯 **拟人化轨迹仿真** — 每次运行都动态生成鼠标轨迹（非固定回放）。
- 🔁 **智能自动重试** — 单次调用 `resolve()` 在瞬时失败时自动重试最多 3 次。
- 🕹️ **精细的分步流程** — 分离的 `load()` 与 `verify()` 步骤，便于拦截 payload 与 token。
- ♿ **无障碍语音绕过** — 在语音通道开启时无缝切换至离线语音识别。
- 🔌 **可扩展求解器注册表** — 轻松接入自定义 OCR / 视觉模型，或覆盖内置求解器。
- 📱 **Android 原生端支持** — 内置 `GeeToken` 生成、`w.mi` 载荷、WebView `User-Agent` / `Sec-Ch-Ua` 对齐及 `seed` 驱动的整套设备指纹。
- 🌐 **高级网络能力** — 原生支持代理链、浏览器 TLS 指纹仿真与自定义请求头。

<a id="supported-risk-types"></a>

## 🧩 支持类型

| 类型       | 说明             | 依赖       | 支持 |
| ---------- | ---------------- | ---------- | ---- |
| `ai`       | 静默验证         | 无         | ✅   |
| `canvas`   | 画布互动         | 无         | ✅   |
| `slide`    | 滑块拼图         | `[slide]`  | ✅   |
| `match`    | 3×3 连线         | 无         | ✅   |
| `winlinze` | 五子棋           | 无         | ✅   |
| `svg_seed` | SVG 3×3 图片选择 | `[svg]`    | ✅   |
| `svg_icon` | SVG 2×2 图标选择 | `[svg]`    | ✅   |
| `voice`    | 语音验证         | `[voice]`  | ✅   |
| `icon`     | 方向类图标点选   | `[icon]`   | ✅   |
|            | 相似类图标点选   | `[icon]`   | 🧪   |
| `word`     | 文字点选         | `[word]`   | ✅   |
| `nine`     | 九宫格           | `[nine]`   | 🧪   |
| `phrase`   | 短语语序点选     | `[phrase]` | ✅   |
| `pencil`   | 涂鸦             | 无         | ❌   |
| `space`    | 空间推理         | 无         | ❌   |

`依赖` 列指向下方的[依赖组](#installation)。

- ✅ — 内置求解器，开箱可用。
- 🧪 — 实验性求解器，尚未充分验证。
- ❌ — 没有内置求解器，需通过[自定义求解器](#register-custom-solvers)自行注册。

📊 各题型的实测通过率与耗时见 [基准测试](docs/BENCHMARK.zh-CN.md)。

<a id="installation"></a>

## 📦 安装

推荐使用 `uv`（更快、更现代的 Python 包管理器）：

```bash
uv add "wulu-geetest-bypass[all]"
```

也可以直接使用 `pip`：

```bash
pip install "wulu-geetest-bypass[all]"
```

依赖组（按需安装）：

```bash
# voice 语音验证
uv add "wulu-geetest-bypass[voice]"

# slide 滑块拼图（需要 opencv）
uv add "wulu-geetest-bypass[slide]"

# SVG 动图选择
uv add "wulu-geetest-bypass[svg]"

# icon 图标点选（方向类 / 相似类题目）
uv add "wulu-geetest-bypass[icon]"
gt-pull download icon  # 预热模型

# phrase 短语点选（按语序点四个字）
uv add "wulu-geetest-bypass[phrase]"
gt-pull download phrase  # 预热模型

# 安装全部
uv add "wulu-geetest-bypass[all]"
```

### 命令行

> **0.5.0 新增。** `gt-pull` 命令与 `wulu_geetest_bypass.fetcher` entry point 组在
> 0.4.x 及更早版本中都不存在。升级：`uv add -U wulu-geetest-bypass`。

安装后会带一个 `gt-pull` 命令。需要下载大模型的扩展会通过
`wulu_geetest_bypass.fetcher` 这个 entry point 组注册下载器，主命令会自动发现，
所以一个命令就能覆盖全部扩展：

```bash
gt-pull status                   # 列出已装插件及其缓存资产
gt-pull download <name>          # 下载单个插件（已缓存的文件会跳过）
gt-pull download --all           # 下载全部已注册插件
gt-pull download --all --force   # 强制重新下载
```

模型在首次使用时本来就会自动下载，这个命令是给「提前预热」用的，比如打进镜像。
扩展模型托管在 HuggingFace —— 想走镜像站，就在执行命令前设置 `HF_ENDPOINT`
（例如 `https://hf-mirror.com`）。

扩展作者请注意：把 `pooch.Pooch` 实例（或返回它的零参工厂）注册到同一个 entry point
组即可，你取的名字就是命令行参数名；发现逻辑见
`wulu_geetest_bypass.cli.discover_fetchers`。

## 🚀 快速开始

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

常见场景到这里就够了。重试控制、分步流程、语音模式、自定义求解器与 HTTP 配置见[进阶用法](#advanced-usage)。

<a id="advanced-usage"></a>

## 💡 进阶用法

### 自动重试与单次调用 `resolve()`

`resolve()` 把 `load()` 与 `verify()` 合为一次调用，失败时自动重试：

```python
g = Geetest(captcha_id='your_captcha_id', risk_type='slide')
result = await g.resolve()  # 默认：最多 3 次尝试
result = await g.resolve(retry=5)  # 覆盖尝试次数
```

最终失败时抛出 `VerifyError`，不会返回部分结果。

### 分步流程：`load()` → `verify()`

当需要在两个阶段之间介入（打日志、检查 payload、运行自己的识别逻辑）时，分开调用：

```python
g = Geetest(captcha_id='your_captcha_id', risk_type='slide')
data = (
    await g.load()
)  # 初始化数据：captcha_type, lot_number, payload, process_token, pow_detail, ...
response = await g.verify(data)  # 完整响应：status + data
```

`load()` 返回一个 dict，其字段可直接传给 `verify()`。返回类型见[数据模型](#data-models)。

### 无障碍（语音）模式

部分极验 v4 站点在服务端开启了语音通道（无障碍模式）。当站点支持时，**无论原始风险类型是什么**，都可以通过 `voice=True` 强制切换到语音验证，从而绕过原本的滑块 / 点选行为验证：

```python
# 原本是滑块验证，但该站点支持无障碍模式
g = Geetest(captcha_id='your_captcha_id', risk_type='slide', voice=True)
result = await g.resolve()
```

流程变为：加载语音验证码 → 下载音频 → 离线识别数字 → 提交验证。无需浏览器环境，也无需图像识别。

> **注意**：并非所有站点都开启无障碍通道。若不支持，`load()` 返回的 `show_voice` 字段为 `false`，此时设置 `voice=True` 不生效，仍使用原有的 `risk_type`。

<a id="register-custom-solvers"></a>

### 注册自定义求解器

对于没有内置支持的风险类型，可以通过 `register_solver` 注入自定义求解器：

```python
from wulu_geetest_bypass import Geetest


def solve_icon(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]: ...


Geetest.register_solver('icon', solve_icon)
```

注册后，`generate_w()` 会自动以对应的 payload 字段调用它。**点击/绘制类求解器返回相对验证图片的归一化坐标（取值 `[0, 1]`）**——库内部负责换算到窗口/协议格式（例如 `userresponse` 使用基于图片的百分比 × 10000），并生成点击轨迹（`icon` / `word` / `phrase` 会包含末尾的提交按钮点击）：

| 类型            | 求解器签名                                                                  |
| --------------- | --------------------------------------------------------------------------- |
| `icon`          | `(imgs: bytes, ques: list[bytes][, icon_type: IconType]) -> list[tuple[float, float]]` |
| `word`          | `(imgs: bytes, ques: list[bytes]) -> list[tuple[float, float]]`             |
| `phrase`        | `(imgs: bytes) -> list[tuple[float, float]]`                                |
| `nine`          | `(imgs: bytes, ques: list[bytes], nine_nums: int) -> list[tuple[int, int]]` |
| `pencil`        | `(imgs: bytes) -> list`                                                     |
| `space`         | 未单独内置；极验将 `space` 路由为 `svg_icon`（由 SVG 求解器处理）           |

内置求解器也可以被覆盖，既可直接传入求解器，也可以用装饰器形式：

```python
Geetest.register_solver('slide', my_custom_slide_solver)
```

```python
@Geetest.register_solver('slide')
def my_custom_slide_solver(bg, slice, ypos): ...
```

### Android 原生端（`client_type='android'`）

传入 `client_type='android'` 以及描述宿主应用的 `AndroidConfig`。实例级 `seed`（省略时自动生成）会联动驱动设备预设、WebView `User-Agent` / `Sec-Ch-Ua` 请求头、TLS 仿真、`ce`、`mi.geeid` 与 `GeeToken`：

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

> **注意**：在 `android` 模式下，`User-Agent`、`Sec-Ch-Ua*` 与 `X-Requested-With` 会根据 `seed` 和 `AndroidConfig` 自动生成并覆盖，以保证请求头与 `ce`、`GeeToken` 一致。

### GeeGuard 风控（`WebConfig` / `AndroidConfig`）

`GeeGuard` 同时支持 Web（`g5/gd.js`）与 Android（`GeeToken`），支持同步/异步上下文管理器自动释放连接：

```python
from wulu_geetest_bypass import GeeGuard, Locale, WebConfig

async with GeeGuard(
    'your_app_id',
    WebConfig(page_url='https://example.com/login', locale=Locale.ZH_CN),
) as guard:
    token = await guard.resolve({'scene': 'login'})
```

Android 端只需将 `WebConfig` 替换为 `AndroidConfig(...)`（支持可选 `preset: DevicePreset | None`）；`submit_receipt()` 返回的 `GeeGuardReceipt` 提供 `effective_token`、`gee_token`、`responded_gee_token`、`gee_id`（Android）与 `local_id`（Web）。

### 代理与 HTTP 客户端配置

`Geetest` 通过 `client_options` 将参数透传给 `wreq.Client(**client_options)`，因此代理、自定义请求头与客户端仿真只需在构造时传入字典即可：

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

## 📖 API 参考

### 配置项 — `Geetest(**options)`

| 参数             | 类型                 | 说明                                                                 |
| ---------------- | -------------------- | -------------------------------------------------------------------- |
| `captcha_id`     | `str`                | 验证 ID（必填）                                                      |
| `risk_type`      | `RiskType`           | 风险类型，默认 `'ai'`                                                |
| `client_type`    | `ClientType`         | 客户端类型，`'web'` / `'web_mobile'` / `'android'` / `'ios'`         |
| `lang`           | `Lang`               | 语言，`'zho'` / `'eng'` / `'fra'` / `'deu'` 等共 17 种               |
| `locale`         | `Locale`             | 客户端时区与语言偏好（默认 `Locale.ZH_CN`，内置 `EN_US` / `JA_JP` 等） |
| `tz`             | `TimezoneConfig`     | *已弃用* —— 请改用 `locale`（未传 `locale` 时自动兼容转换）          |
| `voice`          | `bool`               | 启用无障碍语音验证（需要 `[voice]`）                                 |
| `seed`           | `str \| int`         | 指纹随机种子，统一驱动设备预设、UA、TLS 仿真、`ce` 与 `GeeToken`     |
| `android`        | `AndroidConfig`      | 宿主应用信息（`app`、`pkg_name`、`pkg_sign`、`app_version`、`build`、可选 `preset`）；`client_type='android'` 时必填 |
| `client_options` | `wreq.ClientConfig`  | 透传给 `wreq.Client(...)` 的 kwargs 字典（代理、请求头、仿真等）     |
| `pt`             | `Encryption \| None` | 加密协议模式（`0` / `1` / `2`）；省略时自动选择                      |

<a id="data-models"></a>

### 数据模型

`load() -> dict` 返回初始化数据，包含 `captcha_type`、`lot_number`、`payload`、`process_token`、`pow_detail` 等字段，可直接传给 `verify()`。

`verify(data) -> VerifyResponse`：

```python
class VerifyResponse:
    status: str  # "success" / "error"
    data: VerifyData  # VerifyDataSuccess | VerifyDataFail，用 `result` 区分


class VerifyDataSuccess:  # result == "success"
    lot_number: str
    result: str
    fail_count: int
    seccode: Seccode  # 仅成功时才有
    score: str
    payload: str
    process_token: str
    payload_protocol: int


class VerifyDataFail:  # result == "fail" / "forbidden" / "continue" —— 没有 seccode
    lot_number: str
    result: str
    fail_count: int
    score: str
    payload: str
    process_token: str
    payload_protocol: int
```

`resolve(retry=3) -> Seccode`：

```python
class Seccode:
    captcha_id: str
    lot_number: str
    pass_token: str
    gen_time: str
    captcha_output: str
```

| 参数    | 类型  | 说明                                              |
| ------- | ----- | ------------------------------------------------- |
| `retry` | `int` | `fail` 的重试次数，默认 `3`；`forbidden` 立即抛出 |

### 异常

| 异常           | 说明                                                       |
| -------------- | ---------------------------------------------------------- |
| `GeetestError` | 所有自定义异常的基类                                       |
| `VerifyError`  | `/verify` 未返回 `success`，携带 `.result` / `.fail_count` |

`VerifyError.result` 是服务端原始值：`fail`（已判分但不通过 —— 答案错、header 风控或行为分低；可重试）、
`forbidden`（判分前就被拒 —— **IP 限流**，与答案无关；应退避或换出口 IP，不要死循环重试）、
`continue`（要求同一题再走一轮，仅 `match`）。

## ⚖️ 免责声明

本项目仅用于学习与研究目的。使用者应遵守相关法律法规与平台服务条款，严禁任何非法用途。作者不对因使用本项目而产生的任何法律问题承担责任。

## 🤝 支持 & 更新

- 本项目持续跟踪极验 v4 行为验证的变更，并及时更新绕过逻辑与求解器。
- 遇到问题欢迎提交 [Issue](https://github.com/wulu007/geetest-bypass/issues)，也欢迎 PR。
- 如果本项目对你有帮助，欢迎点个 ⭐ Star 支持持续开发。

## 🙏 致谢

方向类 `icon` 求解器使用的 YOLO 模型并非本项目训练。ONNX 模型文件与 `_config.py` 中的方向映射表均来自
[gaogzhen/GeekedTest](https://github.com/gaogzhen/GeekedTest)，遵循 MIT License —— 完整许可文本见
[THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md)。

`phrase` 求解器的语序模型微调自
[uer/chinese_roberta_L-2_H-128](https://huggingface.co/uer/chinese_roberta_L-2_H-128)
（Chinese RoBERTa Miniatures 系列，由 [UER-py](https://github.com/dbiir/UER-py) 基于
CLUECorpusSmall 预训练）。上游模型卡未声明任何许可 —— 详见
[THIRD_PARTY_NOTICES.md](./THIRD_PARTY_NOTICES.md)。

同时感谢 [xKiian/GeekedTest](https://github.com/xKiian/GeekedTest)，gaogzhen/GeekedTest 基于该项目构建。

## 📄 License

本项目基于 MIT License 发布，详见 [LICENSE](./LICENSE)。
