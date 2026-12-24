# GeeGuard Web SDK（`g5/gd.js` 与 `v1.2.5`）逆向分析

本文基于线上入口加载器 [`gd.js`](../../resources/gd.js)（`v1.0.5`）与 `shatter` 解混淆后的核心脚本 [`geeGuard.v1.2.5.deob.js`](../../resources/geeGuard.v1.2.5.deob.js)（`static_path: /g5/v1/static/v1.2.5`，共 10,126 行）整理。

---

## 1. 产品定位与整体工作流程

### 与行为验 v4 内嵌 `geeGuard`（`module 28`）的区别

| 维度 | 独立 Web GeeGuard（`g5/gd.js` → `v1.2.5`） | `gcaptcha4.js` 内嵌 `geeGuard` |
| :--- | :--- | :--- |
| 引入方式 | 站点主动引入 `<script src="https://static.geetest.com/g5/gd.js">`，调用 `initGeeGuard` / `loadGeeGuard` | 行为验 `/load` 返回 `guard: true && clientType === 'web'` 时由主脚本自动执行 |
| 核心产物 | `{gee_token, local_id, ...}`（`GEE\x00\x03` 加密帧） | `{roe: {aup, sep, egp, auh, rew, snh, res, cdc}}` |
| 上报去向 | `POST https://riskct.geetest.com/g2/api/v1/client_report/{appId}` 换取服务端 `respondedGeeToken` | 合并进验证请求的 `w` 密文（`gee_guard` 字段） |

### Web 端加载与上报链路

1. **配置预加载（`gd.js` → `pre_load`）**：
   - `initGeeGuard` / `loadGeeGuard` 通过 JSONP 请求 `GET https://riskct.geetest.com/g2/api/v1/pre_load`：
     - Query 参数：`client_type`（`"web"` 或 `"h5"`）、`appid`、`callback`。
     - 返回字段（`gd.js` 会转为小驼峰）：`static_path`（如 `"/g5/v1/static/v1.2.5"`）、`js`（如 `"/js/geeGuard.<hash>.js"`）、`g_token`（服务端下发 `"RzEx..."`）、`env`、`isp`、`type` 等。
   - 若 `type === 'bypass'`，直接进入 `offline: true` 短路模式。
2. **核心脚本加载与预采集（`GeeGuard.prepare()`）**：
   - 加载 `staticPath + js` 后，`gd.js` 在调用 `load()` 前先调用可选的 `window.GeeGuard.prepare()`（`geeGuard.v1.2.5.deob.js:9959`）。
   - `v1.2.5` 的采集调度器（`f288`，`L9710`–`L9812`）将采集拆为**预采集（`preloadSources`）**与**实时采集（`realtimeSources`）**两阶段：`r1`–`r19` 与 `t1`/`t2`/`t3`/`t6`/`t8`/`t10`/`t13`/`t16`（共 26 项）会在 `prepare()` 时提前启动并缓存。
3. **入口调用与输出格式（`GeeGuard.load`）**：
   - **`initGeeGuard(cfg, cb)`**（底层传 `type: 'gt'`，`L10033`）：回调 `{status: 'success', data: {offline, gee_token, local_id}}`。
   - **`loadGeeGuard(cfg)`**（Promise 接口，底层传 `type: 'gd'`，`L10048`）：返回 `{status: 'success', data: {offline, respondedGeeToken, geeToken, local_id}}`。
   - **其它 `type`**：返回 `{msg: '模块异常'}`。
   - 默认参数：`deviceTimeout = 2000`、`networkTimeout = 7000`、`protocol = 'https://'`、`apiServers = ['https://riskct.geetest.com']`。
4. **服务端换签上报（`f42` / `v20`）**：
   - **普通上报（`defaultReport`，`L3447`）**：通过 `XMLHttpRequest`（`withCredentials = true`）向 `{protocol}{server}/g2/api/v1/client_report/{encodeURIComponent(appId)}` 发起 `POST`（服务端当前亦兼容无 `/{appId}` 后缀的路径）：
     - **请求头**：`Client-Type: "3"`、`AppID: <appId>`、`API-Version: "1"`、`Content-Type: "application/x-www-form-urlencoded"`。
     - **请求体**：`JSON.stringify(gee_token)`（带 JSON 双引号包裹；实测服务端对带引号与裸字符串均接受并返回 `status: "success", code: 0`）。
     - **响应**：成功时提取 `data.gee_token` 作为 `respondedGeeToken`；全部 `apiServers` 失败时兜底返回 `{offline: true, gee_token, local_id}`。
   - **运营商 UAID 上报（`initUaid`，仅当传入非空 `isp` 时触发）**：依次经历 `uaidReport({gee_token, u_sign})`（`API-Version: "1.1"`、`Content-Type: "application/json"`）→ 运营商 JSONP 握手 → `uaidReport({gee_token, u_query})` 写入 `gt_uid` 后返回。

---

## 2. `GeeToken`（`GEE\x00\x03`）与 `local_id` 加密格式

### `gee_token` 线格式（`f204`，`L9846`）

```text
urlsafe_b64encode( b'GEE\x00\x03' || AES-256-CBC(payload_json) || RSA-1024(aes_key) )
```

- **包头魔数**：5 字节 `[71, 69, 69, 0, 3]`（`b'GEE\x00\x03'`）。
- **AES-256-CBC**：
  - 密钥：从 61 字符集 `0-9A-Za-y`（`f25`，不含 `'z'`）随机抽取 32 个 ASCII 字符。
  - IV：固定 16 字节 ASCII `'0000000000000000'`（即 `0x30 * 16`）。
  - 填充：PKCS#7（16 字节块对齐）。
  - 明文：`JSON.stringify(payload)`（无空格紧凑格式，保留键序）。
- **RSA-1024**：
  - 使用与 `gcaptcha4.js`（[`crypto.py`](../../src/wulu_geetest_bypass/crypto.py) `RSA_N_HEX`）相同的 1024 位模数和指数 `e = 0x10001`，对 32 字节 AES 密钥做 PKCS#1 v1.5 填充后加密输出 128 字节大端块。
  - 注：SDK 内部 `f148` 从下标 127 反向写入填充数组，使 PKCS#1 v1.5 填充段 `PS` 为随机非零字节的等价序列，与标准正向 `PKCS1_v1_5` 语义等价。

### `gt_local_id` 生成与存储（`f29`–`f31` / `f203`）

1. **`local_id` 铸造**：对 `random_key(32) + str(ts_ms)` 计算 MurmurHash3 x64 128-bit，将两个 64 位小端半段各自字节反转后拼接为 32 位小写 hex（`h1 || h2`）。
2. **本地持久化（`gt_local_id`）**：明文 `local_id` 使用 3DES-ECB + PKCS#7 加密后做 Base64 编码，写入 cookie / localStorage / sessionStorage / IndexedDB / WebSQL / `window.name`；密钥为 `'gt_local_id'` 截断 24 字节后右侧补 `'0'`（即 `b'gt_local_id0000000000000'`）。
3. **跨端区分**：

| 维度 | Web (`g5/gd.js`) | Android (`GGD v2.7.4`) |
| :--- | :--- | :--- |
| `Client-Type` 请求头 / `ct` | `"3"` | `"1"` |
| 包头魔数 | `GEE\x00\x03` | `GEE\x00\x05` |
| 加密体制 | AES-256-CBC（随机 32 字符 key + 固定 IV）+ RSA-1024 封壳 | AES-256-CBC（固定 key + 随机/SHA-256 双半段 IV） |

---

## 3. `payload` 结构与 `_gct` 自校验键

### 顶层结构（`f205`，`L9859`）

```text
v, [uid], appId, local_id, env, ct, gToken, ts, sign, tu, du, <gct_key>
```

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `v` | `int` | 固定为 `2` |
| `uid` | `str`（可选） | 来自持久化 `gt_uid`；为 `undefined` 时被 `JSON.stringify` 自动省略 |
| `appId` | `str` | 站点传入的 AppID |
| `local_id` | `str` | 32 位 hex 设备标识 |
| `env` | `dict` | 采集结果对象（忽略返回 `undefined` 的键） |
| `ct` | `str` | 固定为 `"3"` |
| `gToken` | `str` | 来自 `pre_load` 的 `g_token`，离线或未传入时为 `""` |
| `ts` | `int` | 毫秒级时间戳 |
| `sign` | `str` | `customInfo !== ""` 时为 `SHA256(customInfo)` 小写 hex，否则为 `""` |
| `tu` | `dict` | 阶段耗时 `{et, st, lt, kt}`（采集总耗时 / 静态脚本耗时 / `pre_load` 耗时 / 读取 `gt_local_id` 耗时，单位 ms） |
| `du` | `dict` | 各采集项耗时状态字典，`v1.2.5` 格式为 `{key: [elapsed_ms, status]}`（`status = 0` 表示 `SUCCESS`） |
| `<gct_key>` | `str` | 由 `window._gct` 写入的自校验键，截取前 10 位 |

### `_gct` 自指源码哈希（`L644` / `L9912`）

`f205` 构造对象 `{lang: {}, ep: {}}` 传入 `window._gct`：

```js
p.dmis = djb2(r.toString() + djb2(djb2.toString())) + "";
```

- 键名与哈希值绑定于具体构建文本（与空白/换行/代码变换强相关）：
  - 旧版构建键名为 `u8qh`。
  - 线上 `v1.2.5`（`geeGuard.381df10c05b90995add744d8962cbf0a.js`）键名为 **`dmis`**，计算值为 **`"1786369547"`**。
- 其后 `v1442` 对该键名字符编码十位/个位查 `gg` 方向表（`n/s/e/es/en/w/wn/ws`），但在当前 `v1.2.5` 中对应方向均未执行变更，最终写入 `payload[gct_key] = value.slice(0, 10)`。

---

## 4. `env` 采集矩阵（`v1.2.5` 共 79 项：`G` 43 + `R` 19 + `T` 17）

- **键存在规则**：`du` 记录所有已调度采集点（79 项）；`env` 会过滤值为 `undefined` 的键（如 Chromium 下的 `g11`、`g12`、`g28` 缺失，实际发出 76 项）。
- **工厂式采集点**：`g6`、`g14`、`g18`、`g20` 采用两级闭包返回，调度器会在同步与 Promise 分支解包后再次无参调用取得最终值。

### 4.1 `G` 组：环境指纹（43 项：`g1`–`g37`, `t38`, `g39`–`g43`，无 `g38`）

| 分类 | 键 | 采集源与说明 |
| :--- | :--- | :--- |
| **硬件与系统能力（7）** | `g1`, `g2`, `g7`, `g8`, `g11`, `g12`, `g39` | `hardwareConcurrency` (`g1`)、`deviceMemory` (`g2`)、触控 `{mtp, te, ts}` (`g7`)、`platform` (`g8`)、`oscpu` (`g11`, Chromium 为 `undefined`)、`cpuClass` (`g12`, `undefined`)、`performance.memory.jsHeapSizeLimit` (`g39`) |
| **屏幕与媒体偏好（10）** | `g3`, `g4`, `g5`, `g6`, `g25`, `g26`, `g27`, `g28`, `g29`, `g30` | `[width, height]` 按字符串降序排序 (`g3`)、`colorDepth` (`g4`)、`dynamic-range: high` (`g5`)、工作区四周装饰边距 `[top, right, bottom, left]` 取整到 10 (`g6`)、`color-gamut` (`g25`)、`prefers-contrast` (`g26`)、`forced-colors` (`g27`)、`inverted-colors` (`g28`)、`monochrome` 位深 (`g29`)、`prefers-reduced-motion` (`g30`) |
| **图形/音频/字体渲染（11）** | `g14`, `g15`, `g16`, `g17`, `g18`, `g19`, `g20`, `g21`, `g24`, `g40`, `g41` | Canvas 2D 双渲染 + `isPointInPath` murmur3 (`g14`)、WebGL 上下文/参数/精度/扩展 murmur3 (`g15`)、WebGL 旋转三角形 `toDataURL` murmur3 (`g16`)、WebGL 显卡/驱动信息 `{v1..v6}` (`g17`)、`OfflineAudioContext` 采样特征 (`g18`)、52 种字体探测命中列表 (`g19`)、7 组字体栈 bbox murmur3 (`g20`)、36 个 CSS 系统色 murmur3 (`g21`)、Emoji+MathML bbox murmur3 (`g24`)、MathML `∏` `{bbox, font}` (`g40`)、Emoji 块 `{bbox, font}` (`g41`) |
| **浏览器特性与存储（9）** | `g9`, `g10`, `g22`, `g31`, `g32`, `g33`, `g34`, `g35`, `g36` | `navigator.vendor` (`g9`)、`plugins[].name` (`g10`)、`speechSynthesis.getVoices()` murmur3 (`g22`)、浏览器特有全局对象列表如 `['chrome']` (`g31`)、`localStorage` (`g32`)、`sessionStorage` (`g33`)、`indexedDB` (`g34`)、`openDatabase` (`g35`)、`ApplePaySession.canMakePayments()` (`g36`) |
| **JS 引擎与数值/CSS（4）** | `g13`, `g37`, `t38`, `g42` | `Float32Array([Infinity-Infinity])` 字节 (`g13`)、24 项 `Math` 结果 murmur3 (`g37`)、50,000 次 `performance.now()` 非零间隔 `[max, min]` (`t38`)、`calc(1px * sin(...))` 回显 (`g42`) |
| **本地化与时区（2）** | `g23`, `g43` | `Intl.DateTimeFormat` 时区 (`g23`)、`navigator.language` 与 `navigator.languages` 二维数组 (`g43`, `v1.2.5` 新增) |

### 4.2 `R` 组：反自动化与篡改检测（19 项：`r1`–`r19`）

| 分类 | 键 | 检测逻辑与干净 Chromium 值 |
| :--- | :--- | :--- |
| **自动化与调试器（6）** | `r1`, `r2`, `r3`, `r4`, `r10`, `r12` | `/HeadlessChrome/` 与 `webdriver` (`r1: []`)、Selenium/ChromeDriver 标记及弹窗改写 (`r2: []`)、PhantomJS (`r3: false`)、`__nightmare` (`r4: false`)、DevTools `Error.stack`+`console.debug` (`r10: false`)、无痕/存储配额 (`r12: false`) |
| **原型篡改与沙箱（6）** | `r5`, `r6`, `r7`, `r8`, `r15`, `r18` | iframe `setTimeout` 一致性 (`r5: false`)、保留位 (`r6: []`)、DOM/`document.all`/VM2 探针 (`r7: []`)、CSS/DOM 样式回显 (`r8: ['1','1','border-box border-box',1]`)、Canvas `getImageData` 篡改 (`r15: []`)、`eval.toString().length` (`r18: 33`) |
| **能力与 Cookie（2）** | `r9`, `r14` | `v1.2.5` 将 `r9` 升级为 WebGL/Worker/Audio 能力对象 `{wa, w1, w2, mts, dri}`（`mts` 为 `MAX_TEXTURE_SIZE`）；`r14` 为 `SameSite=Strict` Cookie 读写 (`true`) |
| **浏览器身份（3）** | `r11`, `r17`, `r19` | `navigator.userAgent` 原文 (`r11`)、`{ps, pf, hp}` (`r17`, Chromium 无 `oc`)、`ua-parser-js` 解析对象 `{browser, device, engine, os}` (`r19`) |
| **页面与窗口几何（2）** | `r13`, `r16` | `location.host + location.pathname` (`r13`)、窗口内外尺寸 `{ow, oh, iw, ih}` (`r16`) |

### 4.3 `T` 组：`v1.2.5` 新增防伪造探针与镜像校验（17 项：`t1`–`t14`, `t16`, `t17`, `t19`）

| 键 | 对应源码 / 逻辑 | 检测与防伪造目的 |
| :--- | :--- | :--- |
| `t1` | `f170`（`L6945`） | 在隐藏 iframe 中对照检测 16 项自动化标识（`wm/wf/hu/da/dc/sc/cd/sm/ha/di/pu/pm/nm/fm/pt/wi`），干净时为 `[0]` |
| `t2` | `f165`（`L6734`） | 结构化环境真实性：`wi`（`window instanceof Window`）、`dm`（DOM 读写）、`np`（全局命名元素）、`da`（`document.all`）、`v2`（VM2 标记）、`js`（样式回显） |
| `t3` | `f162`（`L6690`） | 利用同源 iframe 的 `Function.prototype.toString` 校验 `ft/userAgent/userAgentData/platform/languages/plugins/ev/ci` 是否被劫持，干净为 `[0]` |
| `t4` | `f152`（`L6280`） | **9 项一致性交叉验证**：`ab`（`AudioBuffer` 通道读写）、`dr`（`getBoundingClientRect` vs `getClientRects`）、`pg`（`PluginArray`/`MimeTypeArray` 原型链计数）、`dp`（`devicePixelRatio` vs `matchMedia(resolution)`）、`tz`（`Intl` 偏移 vs `-Date.getTimezoneOffset()`）、`sh`（`navigator`/`screen` 自有属性与 iframe 对照位掩码）、`uc`（UA 与 `userAgentData` 版本对齐）、`wg`（WebGL1/WebGL2 参数 hash）、`lc`（`language` 与 `languages`） |
| `t5` | `f176`（`L7267`） | Chromium/Edge 特性位图探测（`cb: "73-v1"`, `st`, `pr/ck/er` 压缩位串） |
| `t6` | `v1348`（`L9422`） | `Navigator.prototype` 自有属性计数及 `onLine` / `webdriver` / `getGamepads` 描述符位置 |
| `t7` | `f130` + `f131`（`L5824`） | Canvas 2D 双重防噪声校验：`rd`（`isPointInPath` + `toDataURL` 两次对比与 hash）与 `px`（`crypto.getRandomValues` 随机像素写读验证） |
| `t8` | `f182`（`L7376`） | 捕获阶段点击事件统计 `[0, startedAt, clickCount, untrustedClickCount]` |
| `t9` | `f142`（`L6072`） | `navigator.userAgentData` 品牌列表与 `getHighEntropyValues`（架构、位数、平台版本、`fullVersionList` 等） |
| `t10` | `f127` + `f126`（`L5616`） | 跨引擎 DevTools / 异步堆栈特征探测（Chromium 下正常为 `[0, 0, 0, 0]`） |
| `t11`, `t13`, `t14`, `t16`, `t17`, `t19` | `r*` 镜像 / 复用（`L9338` / `L9506`） | 与 `r11`、`r13`、`r14`、`r16`、`r17`、`r19` 共享/复用采集源，防止仅篡改 `r*` 字段 |
| `t12` | `f83`（`L4837`） | 与 `r12` 共用带记忆化缓存的无痕/存储探测（`snapshot()` 在双键均启用时互相补齐） |
