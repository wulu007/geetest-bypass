# Android SDK 与 GeeToken 逆向备忘

基于 `geetest_captcha_android_v1.8.14_20260804.aar`（`libgtc4core.so` arm64-v8a）分析整理。

---

## 1. Android 端整体工作方式

Android 行为验 v4 并非纯原生重写，而是 **WebView 混合架构**：

1. **弹窗容器**：`GTCaptcha4Client` 拉起 `Dialog`（`com.geetest.captcha.l`）与 `GTC4WebView`，加载本地页面：
   `file:///android_asset/gt4-index.html?data=<URL编码后的JSON>`
2. **配置透传**：`data` 参数中由 `com.geetest.captcha.d` 注入 `clientType: "android"`、`clientVersion: "1.8.13"`、`captchaId`、`challenge`、`geeid`、`packageName` 等，页面通过 `location.href` 解析后合并进 `config`，调用本地 `assets/gt4.js`（`v4.2.1`）。
3. **远端挑战脚本复用**：`gt4.js` 向 `/load` 发起 JSONP 请求（携带 `client_type=android`），拉取远端 `static_path + js`（如 `/v4/static/v1.9.10-be7fe1/js/gcaptcha4.js`）。核心交互、轨迹收集与 `w` 加密与 Web 端复用同一套 `gcaptcha4.js`。
4. **Native 风控注入（`GeeToken`）**：
   - `gt4-index.html` 加载时通过 `window.JSInterface.gt4Notify({"type": "get"})` 通知原生层（`com.geetest.captcha.m0`）。
   - 原生层（`com.geetest.captcha.b`）反射调用 `GeeGuard.getData()` -> `Core.getData()` -> `libgtc4core.so`，其中 `appId` 硬编码为 `54847f3301740c85982a1d3d566bd24e`。
   - 原生层通过 `WebView.evaluateJavascript("javascript:jsBridge.callback('postNativeMessage', '<GeeToken>')")` 将结果写入 `window.extraData['GeeToken']`（限制 `< 4KB`）。
   - 远端 `gcaptcha4.js` 检测到 `extraData.GeeToken` 后，会在请求头中携带 `headers: { GeeToken: ... }`。

---

## 2. `libgtc4core.so` 结构与保护

- **JNI 注册**：无导出 `Java_*` 符号，在 `JNI_OnLoad`（`0x565d0`）通过 `RegisterNatives` 为 `com/geetest/gtc4/Core` 注册 2 个 `getData` 重载：
  - `sub_564E8`（`0x564e8`）：`getData(Context, GeeGuardConfiguration)`
  - `sub_5655C`（`0x5655c`）：`getData(Context)`
- **混淆特征**：标准 OLLVM 控制流平坦化（`while (1)` + 状态机）+ 简单不透明谓词（如 `((x - 1) * x) & 1 == 0`），无 VMP。
- **字符串解密**：`.init_array` 中的 `.datadiv_decode*` 函数（如 `0xe7e0`、`0x547d4`、`0xef998`）在加载时原地异或/位运算解密 `.data` 段字符串。
- **核心三步曲**（`sub_564E8` / `sub_5655C`）：
  1. `sub_548D0(env, context, config)`：采集数据并序列化为无空格 JSON（内置 cJSON）。
  2. `sub_10FF0(env)`：环境检测。
  3. `sub_53DD4(json_str)`：AES-256-CBC 加密、封包并 Base64 编码输出 `GeeToken`。

---

## 3. `GeeToken` 加密与封包格式（`sub_53DD4`）

### 加密参数

- **算法**：AES-256-CBC + PKCS#7 填充（16 字节对齐）
- **密钥（32 字节）**：由 `.rodata`（`0x54e7`）经 `sub_C574`（逐字节 `^ 0x6E`）还原：
  ```text
  WS1nbWQfMJ1merhqY5RsFZIxrJ/54JE=
  ```
- **IV（16 字节，双半段结构）**：
  - **前 8 字节**：`sub_C3B8` 生成 8 个随机小写十六进制字符（写入 `iv[0..7]`）。
  - **后 8 字节**：`sub_107068` / `sub_107138` / `sub_1095E0` / `sub_109C34` 计算明文 `json_str` 的 SHA-256 摘要，取前 4 字节经 `sub_54730`（`%02x`）转为 8 位小写十六进制字符（即 `sha256(json_str).hexdigest()[:8]`），写入 `iv[8..15]`，见 [`crypto.py`](../../src/wulu_geetest_bypass/geetoken/crypto.py)。

### 二进制封包结构 -> 标准 Base64（`sub_FFD68`）

| 偏移 | 长度 | 内容 |
| :--- | :--- | :--- |
| `0..3` | 3 字节 | 魔数头 `b'GEE'`（`0x47 0x45 0x45`） |
| `3..5` | 2 字节 | 版本标识 `b'\x00\x05'` |
| `5..21` | 16 字节 | IV（`8B 随机小写 hex` + `8B SHA256(json) 前 4 字节小写 hex`） |
| `21..25` | 4 字节 | 密文长度（大端序 `uint32`） |
| `25..` | N 字节 | AES-256-CBC 密文 |

---

## 4. `data.dev` 构造逻辑（`sub_548D0` / `sub_EF6EC`）

### 外层开关

在 `sub_548D0` 中，是否生成设备信息由配置开关决定：

- **生成 `data.dev`**：传入了配置对象且开启设备信息采集（`isDevInfo() == true`）时，调用 `sub_EF6EC` 采集并挂载。
- **跳过该字段**：使用单参接口 `Core.getData(Context)` 或关闭采集（`isDevInfo() == false`）时，直接跳过，结果中不含 `dev` 字段。

### `sub_EF6EC` 15 个字段明细

对应 Python 模型见 [`DeviceInfo`](../../src/wulu_geetest_bypass/geetoken/model.py)。进入 `sub_EF6EC` 后外层 15 个 key 均会写入：

| 短命名 | `DeviceInfo` 属性 | 来源与说明 | 取不到时的兜底值 |
| :--- | :--- | :--- | :--- |
| `app` | `app` | `sub_47CB4`：应用名称，经 `sub_166A0` 调用 `java.net.URLEncoder.encode(name, "utf-8")` 编码（空格转 `+`，中文等非 ASCII 字符转 `%XX`） | `""` |
| `ven` | `pkg_name` | `sub_47374`：`Context.getPackageName()` | `""` |
| `ps` | `pkg_sign` | `sub_47604`：APK 签名证书 SHA-1 | `""` |
| `pla` | `platform` | `sub_47B00`：`__system_property_get("ro.product.brand")` | `""` |
| `mod` | `model` | `sub_47B00`：`__system_property_get("ro.product.model")` | `""` |
| `osv` | `os_version` | `sub_47B00`：`__system_property_get("ro.build.version.release")` | `""` |
| `rel` | `app_version` | `sub_4837C`：`versionName` | `""` |
| `bui` | `build` | `sub_480E0` + `sub_165B4`：`versionCode` 转字符串 | `""` |
| `w` | `width` | `sub_49224`：屏幕宽度（px） | - |
| `h` | `height` | `sub_49224`：屏幕高度（px） | - |
| `bt` | `boot_time` | `sub_4A238`：JNI 调系统静态方法获取开机时长（ms） | `-1` |
| `os` | `os` | 硬编码常量 | `"android"` |
| `ip` | `ip` | `sub_4C838`：见下方说明 | `{}` |
| `gpa` | `gpa` | `sub_4E888`：Google Play 服务可用性 | `0`（可用为 `1`） |
| `aum` | `aum` | `sub_4EF94`：AudioManager 状态 | `-100` / `-101` |

#### `ip` 子对象的条件写入规则（`sub_4C838`）

1. 动态加载 `getifaddrs` 与 `freeifaddrs` 遍历系统网卡链表。
2. 仅保留**处于启动状态（`IFF_UP`）**且**网卡名命中白名单**（如 `wlan0` 等）的接口。
3. 按协议族写入对应地址：
   - IPv4（`AF_INET`）：写入 `ip[ifname]`
   - IPv6（`AF_INET6`）：写入 `ip[ifname + "/ipv6"]`
4. 若获取失败或没有符合条件的网卡，则退化为空对象 `{}`。

---

## 5. `data.test` 构造逻辑（`sub_44178` / `sub_212F8`）

### 存在性规则

- **无外层开关**：在 `sub_548D0` 中无条件创建并挂载，不受配置开关影响。
- **字段全量写入**：以下 13 个字段均会写入，不会因检测失败而缺 key（数组默认 `[]`，数值默认 `0`，`bid` 默认 `""`）。

### 字段明细

| 短命名 | 类型 | 对应函数 | 检测内容 | 默认/兜底值 |
| :--- | :--- | :--- | :--- | :--- |
| `r` | `list[str]` | `sub_2D958` | Root 文件与特征检测 | `[]` |
| `rrt` | `list[str]` | `sub_2D848` | FakeLocation 服务 / Frida `gmain` 线程检测（`sub_2D010` / `sub_2D5F4`） | `[]` |
| `d` | `int` | `sub_24CA8` | 调试器检测（`TracerPid`、`ro.debuggable` 等） | `0` |
| `e` | `int` | `sub_44178` | 模拟器检测（包名、系统属性与特征文件） | `0` |
| `s` | `int` | `sub_44178` | 系统/环境特征异常检测 | `0` |
| `va` | `int` | `sub_44178` | 多开 / VirtualApp 容器检测 | `0` |
| `t` | `int` | `sub_44178` | 篡改 / 注入特征检测 | `0` |
| `ro` | `int` | `sub_26A94` | 系统设置/只读状态检测 | `0` |
| `c` | `int` | `sub_26C84` | 低版本兼容与环境检测（含 API `<= 22` 判断） | `0` |
| `as` | `list[str]` | `sub_2A854` | 已启用的无障碍服务列表 | `[]` |
| `p` | `int` | `sub_4B4C4` | 网络代理检测（`ConnectivityManager`） | `0`（有代理为 `1`） |
| `v` | `int` | `sub_56B28` | VPN / 虚拟网络检测 | `0` |
| `bid` | `str` | `sub_212F8` | 读取 `/proc/sys/kernel/random/boot_id` | `""` |

---

## 6. `data.gid` 设备指纹（`sub_F04C8` / `sub_F051C`）

`sub_548D0` 会无条件调用 `sub_F04C8` -> `sub_F051C` 生成 `data.gid`，共包含 16 个字段，并借助 SharedPreferences 持久化关键状态。

### `fp` 三级降级生成策略

首次生成时会先读取持久化键 `gt_ts2`；若为空，则取当前 Unix 秒级时间戳写入 `gt_ts2`。随后按以下优先级尝试生成 64 位小写 SHA-256 指纹并持久化到 `gt_fp2`（同时将来源编号写入 `gt_fp_k2`）：

- **一级（`fp_k = "1"`）**：当 `gt_fp2` 为空且历史持久化键 `gt_m` 非空时，拼接 `gt_m + "#" + ro.product.model`（属性读取失败则仅用 `gt_m`），经 `sub_F1288` 计算 SHA-256 写入 `gt_fp2`。
- **二级（`fp_k = "2"`）**：采集 `d`（`sub_EC97C`）后若 `gt_fp2` 仍为空且 `len(d) > 30`，调用 `sub_F1288` 计算 `SHA256(d)` 写入 `gt_fp2`。
- **三级（`fp_k = "3"`）**：若 `gt_fp2` 依然为空，则读取持久化键 `gt_d_u`（为空时调用 `sub_10428` 生成 `32 位无横杠小写 UUID hex + 13 位毫秒级时间戳` 并持久化），再计算 `SHA256(gt_d_u)` 写入 `gt_fp2`。

### `3.0`（`gid`）与 `sign` 算法（`sub_F14C0`）

读取持久化键 `gt_gid3` 和 `gt_sign`；若 `gt_gid3` 为空，则调用 `sub_F14C0(fp, ts)` 生成并持久化：

1. 计算 `digest = SHA256("G02" + fp + ts)`（32 字节原始摘要与 64 位小写 hex）。
2. 取 `digest` 末尾 6 字节（偏移 `26..31`）做标准 Base64 编码，得到 8 字符校验尾缀。
3. 拼接 `G02-{ts}-{fp}-{b64_tail}` 写入 `gt_gid3`（挂载在 `data.gid["3.0"]`）。
4. 取 64 位 hex 摘要的末尾 16 个字符（偏移 `48..63`）写入 `gt_sign`（即 `sign`）。

### `sub_F051C` 16 个字段明细

| 字段 | 类型 | 来源与说明 | 取不到时的兜底值 |
| :--- | :--- | :--- | :--- |
| `m` | `str` | 持久化键 `gt_m`（当前 `libgtc4core.so` 与 `classes.jar` 均只读不写，属历史/外部 SDK 遗留迁移键） | `""` |
| `m_m` | `str` | `sub_47B00`：读取 `ro.product.model` | `""` |
| `d` | `str` | `sub_EC97C`：跨重装持久化设备标识（含本地缓存、外部隐藏文件 `sub_EB994`/`sub_EC03C` 及 JPEG `0xFF 0xD9` 尾部隐写 `sub_EC4AC` 等探测） | `""` |
| `d_u` | `str` | 持久化键 `gt_d_u`（触发三级降级时生成：`32 位无横杠小写 UUID hex + 13 位毫秒级时间戳`） | `""` |
| `3.0` | `str` | 持久化键 `gt_gid3`，格式 `G02-{ts}-{fp}-{b64_tail}`（注意 JSON 键名为 `"3.0"`） | `""` |
| `sign` | `str` | 持久化键 `gt_sign`，`SHA256("G02" + fp + ts)` hex 末 16 位 | `""` |
| `fp` | `str` | 持久化键 `gt_fp2`，64 位小写 SHA-256 指纹 | `""` |
| `fp_k` | `str` | 持久化键 `gt_fp_k2`，指纹生成级别 `"1"` / `"2"` / `"3"` | `""` |
| `ver` | `str` | 固定版本常量 | `"3.0.0"` |
| `ts` | `str` | 持久化键 `gt_ts2`（首次生成指纹时的 Unix 秒级时间戳） | — |
| `name` | `str` | 固定标识常量 | `"geeid"` |
| `oaid` | `str` | `sub_F1878`：反射调用 `com.geetest.gtc4.OaidHelper.getOaid(context)` | `""` |
| `uid` | `str` | 持久化键 `gt_ggwid_obj`（当前 SO 与 Java 层均只读不写，对应 GeeGuard ID 持久化对象） | `""` |
| `sot` | `str` | `sub_F1AFC`：反射调用 `com.geetest.gtc4.Utils.d(context)`，绑定 `com.tencent.soter.soterserver`（`ISoterService`，1 秒超时）获取腾讯 SOTER 设备 ID | `""` |
| `mid` | `str` | `sub_F1DC0`：`dlopen("/system/lib64/libmediandk.so")` 调用 `AMediaDrm_createByUUID`（Widevine `edef8ba9-79d6-4ace-a3c8-27dcd51d21ed`）+ `AMediaDrm_getPropertyByteArray("deviceUniqueId")` + `AMediaDrm_release`，取原始字节做 Base64 编码 | `""` |
| `vmds` | `str` | `sub_47B00`：读取 Android AVB 2.0 校验属性 `ro.boot.vbmeta.digest`，最多截取前 16 字节 | `""` |

---

## 7. 外层根字段明细（`sub_548D0`）

对应 Python 模型见 [`GeeToken`](../../src/wulu_geetest_bypass/geetoken/model.py)。除 `data`（含 `dev` / `test` / `gid`）外，根 JSON 对象还包含以下字段：

| 字段 | 类型 | 说明 / 固定值 |
| :--- | :--- | :--- |
| `appId` | `str` | 极验 SDK 内置应用标识（固定 `"54847f3301740c85982a1d3d566bd24e"`） |
| `libVer` | `str` | 原生风控核版本号（固定 `"2.7.1.1"`） |
| `lib` | `str` | 原生库标识（固定 `"GGD_LITE"`） |
| `ct` | `str` | 客户端类型常量（Android 固定 `"1"`） |
| `crt` | `str` | 运行时常量（固定 `"5"`） |
| `level` | `int` | 采集等级常量（固定 `10`） |
| `ts` | `int` | 13 位毫秒级整数时间戳（注意与 `data.gid.ts` 的 10 位秒级字符串区分） |
| `et` | `int` | 本次采集耗时（ms） |
| `sign` | `str` | `sub_E4E0`：传入 `content` 时为 `SHA256(content)` 的 64 位小写 hex；未传入时为 `""` |
| `extraInfo` | `—` | `sub_15640`：可选扩展 Map，其键值对（整型、浮点、布尔、字符串）直接平铺合并到根 JSON 中 |
