# GeeGuard SDK 与 `libgtcore.so` 逆向分析

基于脱壳后的目标 APK 中 `com.geetest.core` Java 层与原生库 `libgtcore.so`（`arm64-v8a`，SDK 版本 `"2.7.4"`）逆向分析整理，并与行为验 v4 内嵌版本（[`GEETOKEN.zh-CN.md`](./GEETOKEN.zh-CN.md)，`libgtc4core.so` / `GGD_LITE` `v2.7.1.1`）作对照说明。

---

## 1. 产品定位与整体工作流程

### 与行为验 v4 内嵌 `GGD_LITE`（`GeeToken`）的定位差异

| 维度 | `GeeGuard`（`libgtcore.so`） | `GTCaptcha4Client` 内嵌 `GGD_LITE`（`libgtc4core.so`） |
| :--- | :--- | :--- |
| Java 包名 / 核心类 | `com.geetest.core`（`Core`、`GeeGuard`） | `com.geetest.gtc4`（`Core`） |
| 根字段 `lib` / `libVer` | `"GGD"` / `"2.7.4"` | `"GGD_LITE"` / `"2.7.1.1"` |
| `appId` 来源 | 宿主应用在 `register` / `fetchReceipt` 时传入的极验分配 AppID | SDK 内硬编码常量 `"54847f3301740c85982a1d3d566bd24e"` |
| `GeeToken` 上报链路 | 独立 SDK 主动 `POST https://riskct.geetest.com/g2/api/v1/client_report` 换取服务端签发 `respondedGeeToken`，再提交给宿主业务接口 | 仅本地生成 `GeeToken`，通过 JSBridge 写入 `window.extraData['GeeToken']` 随验证码请求头发出 |
| 采集深度 | 完整采集版：`data.dev`（40 个 key）、`data.test`（49 个 key，含子对象、`sub_55FD8` Hook 检测与 Key Attestation）、`data.gid`（16 个 key） | 精简内嵌版：`data.dev`（15 个 key）、`data.test`（13 个 key）、`data.gid`（16 个 key） |
| 对外身份标识 | 业务侧结合极验服务端（如设备指纹 / 深知 pro / 决策引擎等风控产品）使用 | 绑定于单次验证码人机校验会话 |

### Android 端接入与上报流程（`com.geetest.core`）

宿主应用（以 `运动世界.apk` 为例）的调用链分为**初始化注册**与**业务场景回执上报**两步：

1. **初始化注册（`GeeGuard.register`）**：
   - `MyApplication$buildAfterConsentInitializers$4` 在用户同意隐私协议后调用 `GeeGuard.register(context, appId)`，内部转发至 `AbstractC8364w3.f36680a.m43423a(...)`。
   - `GeeGuard.getVersion()` 返回固定版本 `"2.7.4"`。
   - **录屏检测状态初始化（Android 15+）**：`C8373x3.m43423a` 先清空 SharedPreferences `"gt_core"` 中的 `"gt_scr_st"`；若系统为 API >= 35，则通过 `AbstractC8355v3.m43412a` 注册 `WindowManager.addScreenRecordingCallback`，回调触发时将录屏整型状态实时写入 SP `"gt_core"` 的 `"gt_scr_st"` 键，供后续 `data.test.srs` 读取。
   - **可选上报 URL 覆盖**：默认上报地址为 `C8373x3.f36686b = "https://riskct.geetest.com/g2/api/v1/client_report"`；仅当 `register` 传入的 `url` 参数通过 `URLUtil.isValidUrl(url)` 校验时才会覆盖默认值。
   - 若 `register` 传入了 `callbackHandler`，会启动后台线程调用 `submitReceipt(ctx, null, 5000, cb)` 完成首次静默上报。

2. **本地令牌生成（`GeeGuard.fetchReceipt` -> `AbstractC8328s3.m43392a`）**：
   - 构造 `GeeGuardConfiguration`（仅设置 `appId` 与 `content`，其余使用默认值，见第 7 节）并调用 `Core.getData(context.getApplicationContext(), config)`。
   - 从 SP `"gt_core"` 读取 `"gt_gid3"` 写入 `GeeGuardReceipt.geeID`；若按 `"-"` 分割后恰好有 4 段，则取第 2 段 `split[1]` 作为 `geeIDTimestamp`；原生返回的密文写入 `GeeGuardReceipt.geeToken`。

3. **服务端换签上报（`GeeGuard.submitReceipt` -> `AbstractC8328s3.m43393a`）**：
   - 若 `context` 或 `appId` 为空，直接回调 `onCompletion(-200, null)`。
   - 先执行 `fetchReceipt` 取得本地 `receipt`，随后通过 `AbstractC8188c6.m43308a` 向 `riskct.geetest.com` 发起 HTTP `POST`（连接超时 `timeout > 0 ? timeout : 5000` ms，读取超时 `timeout > 0 ? timeout : 3000` ms，网络/IO/超时异常映射为 `-11`..`-14` 或 `-statusCode`）：
     - **请求头**：`"API-Version": "1"`、`"AppID": <appId>`、`"GeeID": <receipt.geeID>`、`"Client-Type": "1"`。
     - **请求体**：原始 UTF-8 编码的 `receipt.geeToken` 字符串。
   - 响应处理：
     - HTTP 状态码不为 `200` 时回调 `onCompletion(-300, receipt)`。
     - 解析响应 JSON：若 `code != 0` 回调 `-501`，JSON 解析异常回调 `-500`；仅当 `code == 0` 时提取 `data.getString("gee_token")` 写入 `receipt.respondedGeeToken` 并回调 `onCompletion(200, receipt)`。
   - **宿主业务调用模式（`DeepKnowUtils`）**：
     - 埋点型调用（`OooO00o` / `OooO0O0`）：传入 `{"attr": ..., "scene": ...}` 作为 `content` 调用 `submitReceipt` 进行行为上报（使用空回调）。
     - 取 Token 调用（`OooO0OO`）：`content` 传 `null` 调用 `submitReceipt`，`200` 时返回 `respondedGeeToken`，服务端返回异常码（`-300` / `-500` / `-501`）时降级回退使用本地 `receipt.geeToken`，参数错误（`-200`）返回 `""`。业务接口（如 `CommonApiManager`、`BaseRunPImpl`）随后将取得的 token 提交给宿主后端（如 `deviceVerify`）做风控校验。

---

## 2. `libgtcore.so` 结构与保护

- **SO 基本信息**：`arm64-v8a` ELF 动态库，`Core` 类静态代码块通过 `System.loadLibrary("gtcore")` 加载。
- **JNI 动态注册（`JNI_OnLoad` at `0x55a9c`）**：
  - 无导出 `Java_*` 符号。`JNI_OnLoad` 通过 `GetEnv(..., 65542)`（JNI 1.6）获取环境后查找类 `com/geetest/core/Core`（`.data` `0x123d20`），通过 `RegisterNatives`（`off_123C58`，2 项）绑定 2 个 `getData` 重载：
    - `sub_559B4`（`0x559b4`）：`getData(Landroid/content/Context;Lcom/geetest/core/GeeGuardConfiguration;)Ljava/lang/String;`
    - `sub_55A28`（`0x55a28`）：`getData(Landroid/content/Context;)Ljava/lang/String;`（向底层传 `config = 0`）
- **核心执行链路**（`sub_559B4` / `sub_55A28`）：
  1. `sub_53A04(env, context, config)`：解析 `GeeGuardConfiguration`、采集 `data.dev` / `data.test` / `data.gid`，使用内置 cJSON 序列化为无空格紧凑 JSON 字符串（`sub_D7510`）。
  2. `sub_113E0(env)`：调用一次毫秒时间戳辅助（`System.currentTimeMillis()`，返回值在 `sub_559B4` / `sub_55A28` 中未再使用）。
  3. `sub_52A4C(json_str)`：完成摘要拼接、PKCS#7 填充、AES-256-CBC 加密、二进制封包及标准 Base64 编码，随后通过 JNI `NewStringUTF` 返回并释放临时缓冲区。
- **混淆与保护机制**：
  - **控制流平坦化 + 不透明谓词**：几乎所有业务与算法函数均经过 OLLVM 改造，主干为 `while (1)` 状态分发器，伴随全局变量不透明谓词（如 `.bss` `0x127150` / `0x127154` 参与的 `((x - 1) * x)` 与 `y < 10` 恒真/恒假分支）。
  - **`.init_array` 运行时字符串解密**：17 个非空 `.datadiv_decode*` 初始化函数（如 `0x30b00`、`0x4e038`、`0x538f4`、`0x54a40`、`0x55ce0`、`0x455e0`、`0xf1850`、`0xf77e0`、`0x10f3ac` 等）在 SO 加载阶段以标量位运算和 NEON `BSL`/`BIT`/`BIF`/`EOR`/`MVN` 原地解密 `.data` 段（`vaddr 0x11eb60..0x124eb8`）中的所有 Java 类名、方法签名、系统属性、文件路径与 JSON key。
  - **残留构建路径**：`.data` `0x124de0` 保留了源码路径 `/Users/eterocell/Git/work/gt-core-android/core/src/main/cpp/gee_popen.cpp`。
  - **未引用死代码**：二进制中仍编译进 `sub_F58A0`（读取 `/sdcard/Mob/comm/dbs/.duid` 等并尝试构建 `sdu`/`sse`/`sva`/`saa`/`si`/`soa`/`ssim`/`sim`/`smac`）、`sub_F5294`（读取系统设置 `bd_setting_i`）、`sub_FAC7C`（`LocationManager.getLastKnownLocation` 定位采集，仅被 0 引用的 `sub_FBCD0 -> sub_FBA78` 调用）以及 `sub_2EDBC`（扫描 `off_119FE0` 中 28 项 `/data/local/tmp/re.frida.server`、`shizuku`、`scrcpy`、`minicap` 等路径），在当前 `v2.7.4` 活跃路径中均未被调用。

---

## 3. `GeeToken` 加密与封包格式（`sub_52A4C`）

与 `libgtc4core.so`（`sub_53DD4`，见 [`crypto.py`](../../src/wulu_geetest_bypass/geetoken/crypto.py)）**完全一致**：`libgtcore.so` `v2.7.4` 沿用了相同的密钥、AES 算法、`"GEE\x00\x05"` 包头以及**双半段 IV 生成逻辑**（`8 字节随机小写 hex + 8 字节 SHA-256(json) 前 4 字节小写 hex`）。

### 加密参数

- **算法**：AES-256-CBC（密钥扩展 `sub_FEA58`，加密主循环 `sub_10246C`）+ PKCS#7 填充（`sub_1107F4`，16 字节对齐，填充值 `16 - (len & 0xF)`）。
- **密钥（32 字节）**：位于 `.rodata` `ymmword_5807`（`0x5807`），经 `sub_C88C` 按 `(~b & 0x6E | b & 0x91)`（等价于 `b ^ 0x6E`）解码还原为同一 32 字节 ASCII 密钥：
  ```text
  WS1nbWQfMJ1merhqY5RsFZIxrJ/54JE=
  ```
- **IV（16 字节，双半段结构）**：
  - **前 8 字节（`iv[0..7]`）**：`sub_C6C8(buf, 8)` 解码 `.rodata` `xmmword_57A0`（`^ 0x6E` 得 `"0123456789abcdef"`），以 `srandom(time(nullptr))` 初始化伪随机数并在该字符集中抽取 8 个随机小写十六进制字符。
  - **后 8 字节（`iv[8..15]`）**：对明文 `json_str` 计算完整 32 字节 SHA-256 摘要（`sub_10AE00` / `sub_10AED0` / `sub_10D3D4` / `sub_10DA5C`），取前 4 字节（`digest[0..3]`）经 `sub_53850` 按 `"%.2x"` 格式化为 8 位小写十六进制字符（即 `sha256(json_str).hexdigest()[:8]`），与随机前 8 字节拼接成 16 字节 AES IV（同时也作为包内 JSON 摘要校验段）。

### 二进制封包结构 -> 标准 Base64（`sub_1039C4`）

| 偏移 | 长度 | 内容 |
| :--- | :--- | :--- |
| `0..3` | 3 字节 | 魔数头 `b"GEE"`（`0x47 0x45 0x45`；`aF_0` `0x123b50` 初始为加密字节，加载时由 `0x538f4` 原地异或 `0x66` 解密为 `"GEE"`） |
| `3..5` | 2 字节 | 版本/格式标识 `b"\x00\x05"`（代码以小端 `uint16 = 1280` 写入 `[3..5]`） |
| `5..21` | 16 字节 | IV（`8B 随机小写 hex` + `8B SHA256(json) 前 4 字节小写 hex`） |
| `21..25` | 4 字节 | 密文长度（大端序 `uint32`） |
| `25..` | N 字节 | AES-256-CBC 密文 |

最终由 `sub_1039C4` 做标准 Base64 编码（使用 `=` 补齐）生成 `GeeToken`。

---

## 4. `data.dev` 构造逻辑（`sub_53A04` / `sub_F0CC8`）

### 外层开关

在 `sub_53A04` 中，`data.dev` 受配置对象开关控制：

- **生成 `data.dev`**：当传入了 `GeeGuardConfiguration` 对象且 `isDevInfo() == true` 时，创建 `dev` 对象并调用 `sub_F0CC8` 采集全部 40 个字段。
- **跳过该字段**：当调用单参 `Core.getData(Context)`（`config == 0`）或 `isDevInfo() == false` 时，不生成 `dev` 键。

### `sub_F0CC8` 40 个字段明细

相比 `GGD_LITE` 的 15 个字段，完整版新增了安装包路径、包体内部签名、电池状态组、蜂窝/网络制式、磁盘空间、鸿蒙设备类型以及部分固定占位字段（含空 Wi-Fi 与默认关闭的定位字段）：

| 短命名 | 类型 | 来源函数 / 逻辑 | 兜底 / 默认值 |
| :--- | :--- | :--- | :--- |
| `app` | `str` | `sub_46E54`：应用名称（`getApplicationLabel`），经 URL 编码 | `""` |
| `ven` | `str` | `sub_46508`：`Context.getPackageName()` | `""` |
| `ps` | `str` | `sub_46798`：反射调用 `com.geetest.core.Utils.getSignature(context)` 返回签名证书 SHA-1 小写 hex | `""` |
| `ps2` | `str` | `sub_46A34` 获取 `getPackageResourcePath()` 后调用 `sub_10E19C` 原生解析 APK ZIP EOCD（`0x06054b50`）与 `"APK Sig Block 42"`（v2 Block ID `0x7109871a`），提取证书经 `sub_10AC44` 计算 40 位 SHA-1 hex | `""` |
| `prp` | `str` | `sub_46A34`：`Context.getPackageResourcePath()`（当前 APK 路径） | `""` |
| `pla` | `str` | `sub_46CA0("ro.product.brand")` | `""` |
| `mod` | `str` | `sub_46CA0("ro.product.model")` | `""` |
| `osv` | `str` | `sub_46CA0("ro.build.version.release")` | `""` |
| `rel` | `str` | `sub_4758C`：`PackageInfo.versionName` | `""` |
| `bui` | `str` | `sub_472C8` + `sub_16AA0`：`PackageInfo.versionCode` 转字符串 | `""` |
| `br` | `int` | `sub_4781C` 监听 `android.intent.action.BATTERY_CHANGED` 粘性广播：当 `level != -1` 且 `scale != -1` 时按 `100 * level / scale` 计算电量百分比 | `-1` |
| `bs` | `int` | 同广播：`Intent.getIntExtra("status", ...)` | `-1` |
| `plu` | `int` | 同广播：`Intent.getIntExtra("plugged", ...)` | `-1` |
| `hea` | `int` | 同广播：`Intent.getIntExtra("health", ...)` | `-1` |
| `btv` | `int` | 同广播：`Intent.getIntExtra("voltage", ...)` | `-1` |
| `cou` | `str` | `sub_48168("getCountry")`：`Locale.getDefault().getCountry()` | `""` |
| `lang` | `str` | `sub_48168("getLanguage")`：`Locale.getDefault().getLanguage()` | `""` |
| `w` | `int` | `sub_485DC("widthPixels")`：通过 `WindowManager.getDefaultDisplay().getRealMetrics()` 获取屏幕物理宽度 | — |
| `h` | `int` | `sub_485DC("heightPixels")`：物理高度 | — |
| `bt` | `int` | `sub_49290`：`android.os.SystemClock.elapsedRealtime()`（ms） | `-1` |
| `bri` | `int` | `sub_12F88("screen_brightness")`：读取系统亮度 | — |
| `s` | `float` | `sub_4944C("scaledDensity")`：`DisplayMetrics.scaledDensity` | — |
| `op` | `str` | `sub_49CA8`：调用 `TelephonyManager.getSimOperator()`；仅当 `sub_49CA8` 返回 `-1` 时兜底为空串 | `""` |
| `car` | `str` | `sub_49CA8`：调用 `TelephonyManager.getSimOperatorName()`；仅当 `sub_49CA8` 返回 `-1` 时兜底为空串 | `""` |
| `btc` | `float` | `sub_4B1E8`：反射 `com.android.internal.os.PowerProfile(context).getBatteryCapacity()`（mAh） | `0` |
| `rad` | `str` | `sub_4BED4`：获取系统连接类型与移动网络制式（涵盖 20 种 radio 类型分支） | — |
| `mem` | `str` | `sub_22DDC`：读取 `/proc/meminfo` 中 `MemTotal:` 数值并格式化为十进制字符串（单位 kB） | `""` |
| `tsz` | `int` | `sub_4D660`：`statfs("/storage/emulated/0/")` 计算 `f_blocks * f_bsize`（字节） | `0` |
| `asz` | `int` | `sub_4D744`：`statfs("/storage/emulated/0")` 计算 `f_bfree * f_bsize`（字节） | `0` |
| `os` | `str` | 硬编码常量 | `"android"` |
| `loc` | `dict` | `sub_FAC18`：在当前版本直接写死 `{"st": 0, "se": "1"}`（未调用同文件的 `sub_FAC7C` 定位收集函数） | `{"st": 0, "se": "1"}` |
| `ism` | `int` | `sub_23400`：读取 `/proc/{pid}/cmdline` 并与 `packageName` 比对是否为主进程 | — |
| `ip` | `dict` | `sub_4B70C`：`dlopen` `/apex/com.android.runtime/lib64/bionic/libc.so`（失败回退 `/system/lib64/libc.so`），调用 `getifaddrs` 遍历 `IFF_UP` 且网卡名含 `wlan`/`rmnet`/`ccmni`/`clat`/`tun`/`dummy` 的接口，IPv4 写 `ip[ifname]`，IPv6 写 `ip[ifname + "/ipv6"]` | `{}` |
| `sim` | `int` | `sub_4D3AC`：`TelephonyManager.getSimState()` | `0` / `1` |
| `ssid` | `str` | 硬编码写入空串（虽 `.data` 中存在 `getSSID`/`getBSSID`/`getRssi` 字符串但主路径未启用） | `""` |
| `bssid` | `str` | 同上 | `""` |
| `rssi` | `int` | 硬编码常量 | `-1` |
| `gpa` | `int` | `sub_4D82C`：`PackageManager.getPackageInfo("com.android.vending", 0)` 判断 Google Play 商店是否存在 | `0`（存在为 `1`） |
| `hdt` | `str` | `sub_46CA0("ro.build.ohos.devicetype")`（鸿蒙设备类型属性） | `""` |
| `aum` | `int` | `sub_4DE80`：`AudioManager.getMode()` | `-100` / `-101` |

---

## 5. `data.test` 风控检测逻辑（`sub_44FEC` / `sub_45478`）

### 存在性规则

- **无外层开关**：在 `sub_53A04` 中无条件创建并依次调用 `sub_44FEC` 与 `sub_45478` 填充，不受 `isDevInfo()`、`isAlInfo()` 或 `getLevel()` 影响。
- **全面安全画像**：除传统 Root/模拟器/代理检测外，还纳入了 **Android Hardware Key Attestation（`ka`）**、**108 项模拟器与虚拟化文件路径扫描（`sfp`）**、**87 项作弊包名（`rtp`）**、**Docker/模拟器挂载检测（`ro`/`rmp`）**、**STF/scrcpy 远程控制服务（`rrs`）**、**Android 15 录屏状态（`srs`）**、**`libandroid.so` 原生传感器列表（`sen`）** 以及 **内核 `PR_GET_NO_NEW_PRIVS`（`nnp`）**。

### 字段明细

#### 第一部分：`sub_44FEC`（基础调试、注入、硬件与系统属性）

| 字段 | 类型 | 对应函数 | 检测内容与实现机制 | 默认 / 兜底值 |
| :--- | :--- | :--- | :--- | :--- |
| `ir` | `int` | `sub_253D4` | 综合 Root/Hook/环境异常标记（扫描 40 条 su/Magisk 路径 + 30 个 Root/Hook 应用 `/data/data/` 目录、`/proc/self/mounts` 6 项特征关键字、Bootloader 锁定状态 `ro.boot.flash.locked`、`persist.logd.size*`、`/proc/{pid}/attr/prev` 与 `getenforce`） | `0` |
| `edp` | `list[str]` | `sub_253D4` | 与 `ir` 同步记录命中的异常分类短标签（`"su"`、`"rm"`、`"mo"`、`"bl"`、`"lsp"`、`"se"`、`"gk"`） | `[]` |
| `ka` | `dict` | `sub_26928` | 反射调用 `com.geetest.core.Utils.c(context)`（JADX 反编译名 `m43281c`）生成 EC `secp256r1` Key Attestation（别名前缀 `"com.geetest.core.attestation."`，挑战值 `new Date().toString()`）；按 `"\|"` 拆为 4 段写入 `bl`（Bootloader 是否锁定 `"1"`/`"0"`）、`vb`（`verifiedBootState`）、`rct`（是否 Google 根证书）、`csn`（证书序列号），状态 `st="0"` | 失败或异常时 `{"st": "-8"}` 等负码 |
| `iam` | `int` | `sub_27344` | 系统 API `<= 22` 时检查 `Settings.Secure.getInt("mock_location")` | `0` |
| `idse` | `int` | `sub_2749C` | `Settings.Global.getInt("development_settings_enabled") > 0`（开发者模式） | `0` |
| `iod` | `int` | `sub_2754C` | `Settings.Global.getInt("adb_enabled") > 0`（USB 调试开关） | `0` |
| `idv` | `int` | `sub_275FC` | `(ApplicationInfo.flags & FLAG_DEBUGGABLE) != 0`（注意实际按位逻辑检查调试标记） | `0` |
| `ads` | `str` | `sub_46CA0("init.svc.adbd")` | 读取 `adbd` 服务状态属性（如 `"running"` / `"stopped"`） | `""` |
| `dtp` | `int` | `sub_E0CC` | 执行 `"cat /proc/{pid}/status \| grep TracerPid"`，解析并判断是否非 0 且非自身进程 | `0` |
| `idc` | `int` | `sub_27174` | `android.os.Debug.isDebuggerConnected()` | `0` |
| `xpd` | `int` | `sub_55FD8` | Xposed 类探测（`Class.forName("de.robv.android.xposed.XC_MethodHook")` / `"XposedHelpers"`） | `0` |
| `sub` | `int` | `sub_55FD8` | Substrate 检测（`libsubstrate-dvm.so` / `MSJavaHookMethod`） | `0` |
| `slp` | `int` | `sub_55FD8` | Hook/注入状态标志 | `0` |
| `smp` | `list[str]` | `sub_55FD8` | 扫描 `/proc/{pid}/maps` 中的 `frida`、`substrate`、`XposedBridge`、`libriru`、`libsandhook`、`libwhale`、`libxposed`、`edxp.jar`、`fasthook`、`libfakeloc`、`cydia` 等注入特征库 | `[]` |
| `sh` | `str` | `sub_55FD8` | `libgtcore.so` 代码段（`r-xp`）完整性哈希 | `""` |
| `nhdp` | `list[str]` | `sub_55FD8` | 原生关键 libc/dl 函数 Hook 检测（`dlopen`、`dladdr`、`dlsym`、`fopen`、`fgets`、`fread`、`fseek`、`syscall`、`access`、`opendir`、`readlinkat`、`readlink`、`popen`、`ioctl`） | `[]` |
| `fi` | `dict` | `sub_55FD8` | Frida 注入环境探测明细对象 | `{}` |
| `ghdp` | `list[str]` | `sub_55FD8` | GOT/MAPS Hook 检测命中列表 | `[]` |
| `rtp` | `list[str]` | `sub_2E904` | 当系统 API `<= 29` 时遍历 `off_1199C8` 中 87 个 Hook/多开/伪定位/自动点击器包名（`Xposed`、`Substrate`、`VirtualApp`、`AutoJS`、`FakeLocation`、`MT管理器`、`Scrcpy`、`UiAutomator` 等），最多收集 3 项 | `[]` |
| `rrt` | `list[str]` | `sub_2E7F8` | 调用 `sub_2DFBC`（`service list \| grep -Ei 'fakelocation\|service_mock_\|service_fl_'`）命中追加 `"fl"`；调用 `sub_2E5A4`（检查 `/proc/{pid}/task/.../status \| grep gmain` Frida 默认线程）命中追加 `"fr"` | `[]` |
| `rrs` | `list[str]` | `sub_2E114` | 执行 `service list` 匹配云真机/投屏控制服务：`minicap`、`minitouch`、`stfservice`、`stfagent` | `[]` |
| `rmp` | `list[str]` | `sub_2E34C` | 读取 `/proc/self/mountpoints`，匹配 12 种模拟器共享目录/特征文件（如 `Sharefolder`、`tiantian.conf`、`/data/share1`、`mumu_hardware.conf`、`BstSharedFolder`、`vboxsf`、`ld.conf` 等） | `[]` |
| `pm` | `list[str]` | `sub_2DEF8` | 执行 `"cat /proc/{pid}/maps \| wc -l"` 记录进程内存映射行数 | `[""]` / `[]` |
| `sp` | `list[str]` | `sub_2F440` | 调用 `sub_2F004` 打开 `/proc/{pid}/maps`，通过 `readlink("/proc/{pid}/fd/{fd}")` 校验真实路径是否一致（捕获路径重定向/IO Hook），不一致时追加标签 | `[]` |
| `ro` | `list[str]` | `sub_2F5CC` | 容器与刷机脚本检测：依次检查 `/proc/mounts` 含 `docker`（`"m"`）、`/proc/self/mountstats` 含 `docker`（`"ms"`）、`/proc/self/mountinfo` 含 `docker`（`"mi"`）、或存在 `/system/addon.d`（`"li"`），命中首项即返回 | `[]` |
| `sfp` | `list[str]` | `sub_2EBA4` | 遍历 `off_119C80` 中 108 个 QEMU/VBox/模拟器特征文件路径（`/sys/devices/virtual/misc/qemu_pipe`..`/init.vbox2345_x86.rc`），最多收集 3 项（注：同侧紧邻的 `off_119FE0` 28 项 Frida/Shizuku/Scrcpy 路径位于未引用的 `sub_2EDBC`） | `[]` |
| `iss` | `int` | `sub_2733C` | 固定占位返回值 | `0` |
| `py` | `dict` | `sub_4A138` | 读取 `System.getProperty("http.proxyHost")` 与 `"http.proxyPort"`，过滤空值/`"0"`/`"-1"` 后分别写入 `host`、`port` | `{}` |
| `onv` | `int` | `sub_4A374` | 通过 `ConnectivityManager` 检测 VPN 连接状态 | `0` |
| `gas` | `list[str]` | `sub_2AD5C` | 通过 `AccessibilityManager.getEnabledAccessibilityServiceList` 获取已启用的无障碍服务，最多记录 3 个 | `[]` |
| `lau` | `str` | `sub_278E0` + `sub_28B00` | 解析默认桌面 `Intent(MAIN)` + `CATEGORY_HOME` 的包名，同时 `sub_28B00` 直接在 `test` 对象写入桌面安装时间 `lauf`（UTC `%Y-%m-%d %H:%M:%S`）、版本 `lauv`（`versionName`）及名称 `laun`（`loadLabel`） | `""`（失败时 `lauf`/`lauv`/`laun` 省略） |
| `pat` | `str` | `sub_22140` | `Context.getFilesDir().getAbsolutePath()`（应用私有目录路径，用于检测多开容器） | `""` |
| `sen` | `list[str]` | `sub_2FF5C` | `dlopen("/system/lib64/libandroid.so")`，调用 `ASensorManager_getInstance` 与 `ASensorManager_getDefaultSensor` 枚举传感器类型 `1..6`，记录 Vendor 与 Name | `[]` |
| `mua` | `str` | `sub_2D2D8` | API `> 18` 时调用 `TelephonyManager.getMmsUserAgent()` | `""` |
| `brl` | `dict` | `sub_213BC` | 硬件与系统校验子对象（11 字段）：`man`（`ro.product.manufacturer`）、`pla`（`Build.BRAND`）、`mod`（`Build.MODEL`）、`osv`（`Build$VERSION.RELEASE`）、`api`（`ro.build.version.sdk`）、`pro`（`ro.product.name`）、`abl`（`ro.product.cpu.abilist`）、`cai`（常量 `"arm64-v8a"`）、`soc`（`ro.board.platform`）、`fp`（`ro.build.fingerprint`）、`cn`（`/sys/devices/system/cpu/present` 内容） | 各字段默认 `""` |
| `sb` | `int` | `sub_12F88` | `Settings.System` 读取 `"screen_brightness"` | — |
| `build` | `dict` | `sub_2DC48` | 系统属性子对象（17 字段）：`gss`（`gsm.sim.state`）、`gvb`（`gsm.version.baseband`）、`gvri`（`gsm.version.ril-impl`）、`nh`（`net.hostname`）、`rbdu`（`ro.build.date.utc`）、`rbd`（`ro.build.date`）、`rbdi`（`ro.build.display.id`）、`rbh`（`ro.build.host`）、`rbi`（`ro.build.id`）、`rpb`（`ro.product.board`）、`gnt`（`gsm.network.type`）、`rcgc`（`ro.com.google.clientidbase`）、`gon`（`gsm.operator.numeric`）、`rh`（`ro.hardware`）、`rmvr`（`ro.mediatek.version.release`）、`rhbd`（`ro.huawei.build.date`）、`rchvh`（`ro.config.hw_vassistant_honor`） | 各字段默认 `""` |
| `suv` | `str` | `sub_219A4` | （由 `sub_44FEC` 调用）先查 SP `"gt_m"`，未命中则执行 `"su -v"` 并缓存 | `""` |
| `sou` | `str` | `sub_22B9C` | （由 `sub_44FEC` 调用）先查 SP `"gt_m"`，未命中则读取 `/proc/asound/card0/id` 并缓存 | `""` |
| `nnp` | `int` | `sub_2F9C0` | （由 `sub_44FEC` 末尾调用）解析 `uname(&name).release` 内核版本；Linux `>= 3.5` 时调用 `prctl(39 /* PR_GET_NO_NEW_PRIVS */)`，不支持则返回 `-1`..`-3` | `-1`..`-3` |
| `srs` | `int` | `sub_2FD54` | （由 `sub_44FEC` 末尾调用）读取 SP `"gt_core"` 中的 `"gt_scr_st"`（Android 15 录屏状态回调写入） | `-101`（或 `ctx` 无效 `-100`） |

#### 第二部分：`sub_45478`（标识符、目录 `stat` 时间戳与安装时间）

| 字段 | 类型 | 对应函数 | 采集内容与说明 | 默认 / 兜底值 |
| :--- | :--- | :--- | :--- | :--- |
| `bid` | `str` | `sub_21824` | 先读 `/proc/sys/kernel/random/boot_id`（`sub_D168`），失败时通过 `sub_D778` 执行 `"cat /proc/sys/kernel/random/boot_id"` | `""` |
| `sdi` | `str` | `sub_23704` | 先查 SP `"gt_m"` 缓存键 `"sdi"`，未命中则读取 `/sys/block/mmcblk0/device/cid` 并回写 SP `"gt_m"` | `""` |
| `sat` | `dict` | `sub_21768` | 对关键系统/存储目录调用 `stat()`，格式化纳秒级时间戳与 inode 号（`sub_E45C` 写 `"<nsec>\|<ino>\|m"`，`sub_E5CC` 写 `"<nsec>\|<ino>\|a"`）：<br>• `c` -> `/cust/app`<br>• `r` -> `/root`<br>• `b` -> `/proc/sys/kernel/random/boot_id`<br>• `s` -> `/storage/emulated/`<br>• `ma` -> `/mnt/sdcard/`<br>• `sam` -> `/sdcard/Android/`（`sub_E45C`）<br>• `saa` -> `/sdcard/Android/`（`sub_E5CC`） | 不存在时跳过对应子键 |
| `fit` | `str` | `sub_23944` | `PackageInfo.firstInstallTime / 1000`（秒级时间戳字符串） | `"0"` |
| `lut` | `str` | `sub_23944` | `PackageInfo.lastUpdateTime / 1000`（秒级时间戳字符串） | `"0"` |

---

## 6. `data.gid` 设备指纹（`sub_F3280` / `sub_F32D4`）

`sub_53A04` 无条件调用 `sub_F3280` -> `sub_F32D4` 构造 `data.gid`，共 **16 个字段**，整体结构、三级降级逻辑及持久化键与 `libgtc4core.so` 保持一致（内部包名改为 `com/geetest/core/*`）。

### `fp` 三级降级生成策略

首次生成时会先检查 SP `"gt_core"` 中的持久化键 `"gt_ts2"`；若为空，则取当前 Unix 秒级时间戳（`"%ld"`）写入 `"gt_ts2"`。随后读取 `"gt_fp2"`，若仍为空，按以下三级优先级生成 64 位小写 SHA-256 指纹并由 `sub_F4030` 持久化至 `"gt_fp2"`（同时将命中级别写入 `"gt_fp_k2"`）：

- **一级（`fp_k = "1"`）**：`sub_23FE8` 采集 `"gt_m"` 后若其非空，读取 `"ro.product.model"` 拼接 `gt_m + "#" + model`（读不到属性时仅用 `gt_m`），经 `sub_F4030` 计算 SHA-256 写入 `"gt_fp2"`。
- **二级（`fp_k = "2"`）**：调用 `sub_EE018` 获取跨重装持久标识 `d` 后若 `gt_fp2` 仍为空且 `len(d) > 30`，对 `d` 计算 SHA-256 写入 `"gt_fp2"`。
- **三级（`fp_k = "3"`）**：若 `gt_fp2` 依然为空，读取 `"gt_d_u"`（为空时调用 `sub_1087C` 生成 `32 位无横杠小写 UUID hex + 毫秒时间戳` 并持久化到 `"gt_d_u"`），再对其计算 SHA-256 写入 `"gt_fp2"`。

### `3.0`（`geeid`）与 `sign` 算法（`sub_F4258`）

读取持久化键 `"gt_gid3"` 和 `"gt_sign"`；若为空，则调用 `sub_F4258(fp, ts, sign_buf)` 计算并写入 SP `"gt_core"`：

1. 拼接 `"G02" + fp + ts`，计算 32 字节 SHA-256 原始摘要 `digest` 与 64 位小写 hex 字符串。
2. 取 `digest` 末尾 6 字节（偏移 `26..31`，即 `(char *)&v22 + 10`）调用 `sub_1039C4` 做标准 Base64 编码，得到 8 字符校验尾缀 `b64_tail`。
3. 拼接 `"G02-" + ts + "-" + fp + "-" + b64_tail` 写入 `"gt_gid3"`（即 `data.gid["3.0"]`）。
4. 取 64 位 hex 字符串末尾 16 个字符（偏移 `48..63`）写入 `"gt_sign"`（即 `data.gid["sign"]`）。

### `sub_F32D4` 16 个字段明细

| 字段 | 类型 | 来源与说明 | 兜底值 |
| :--- | :--- | :--- | :--- |
| `m` | `str` | 先调用 `sub_23FE8`（维护 `"gt_m"`）后读取 SP `"gt_core"` 中的 `"gt_m"` | `""` |
| `m_m` | `str` | `sub_46CA0("ro.product.model")` | `""` |
| `d` | `str` | `sub_EE018`：跨重装持久化设备标识 | `""` |
| `d_u` | `str` | 持久化键 `"gt_d_u"`（触发三级降级时生成并写入） | `""` |
| `3.0` | `str` | 持久化键 `"gt_gid3"`，格式 `G02-{ts}-{fp}-{b64_tail}` | `""` |
| `sign` | `str` | 持久化键 `"gt_sign"`，`SHA256("G02" + fp + ts)` hex 末 16 位 | `""` |
| `fp` | `str` | 持久化键 `"gt_fp2"`，64 位小写 SHA-256 指纹 | `""` |
| `fp_k` | `str` | 持久化键 `"gt_fp_k2"`，指纹生成级别 `"1"` / `"2"` / `"3"` | `""` |
| `ver` | `str` | 硬编码常量 | `"3.0.0"` |
| `ts` | `str` | 持久化键 `"gt_ts2"`（首次生成指纹时的 10 位 Unix 秒级时间戳字符串） | — |
| `name` | `str` | 硬编码常量 | `"geeid"` |
| `oaid` | `str` | `sub_F461C`：反射调用 `com.geetest.core.OaidHelper.getOaid(context)` | `""` |
| `uid` | `str` | 读取 SP `"gt_core"` 中的 `"gt_ggwid_obj"`（当前 SO 仅读取该键） | `""` |
| `sot` | `str` | `sub_F4894`：反射调用 `com.geetest.core.Utils.d(context)`（JADX 反编译名 `m43282d`，绑定 `com.tencent.soter.soterserver.ISoterService`，1 秒超时） | `""` |
| `mid` | `str` | `sub_F4B58`：启动后台 `pthread`（`sub_F724C`）并配合 `pthread_cond_timedwait`（最多等待 2 秒），在子线程内 `dlopen("/system/lib64/libmediandk.so")` 获取 Widevine（UUID `edef8ba9-79d6-4ace-a3c8-27dcd51d21ed`）`deviceUniqueId` 并 Base64 编码；超时则 `pthread_detach` 并兜底为空串 | `""` |
| `vmds` | `str` | `sub_46CA0("ro.boot.vbmeta.digest")`：Android AVB 2.0 校验摘要，最多截取前 16 字节 | `""` |

---

## 7. 外层根字段与配置项行为差异（`sub_53A04`）

### `GeeGuardConfiguration` 实际生效情况

Java 层 `GeeGuardConfiguration.Builder` 暴露了 7 个配置项，但逆向 `sub_53A04` 发现 Native `v2.7.4` 仅让其中 4 个真正影响输出，其余 3 个虽通过 JNI 读取但未接入任何逻辑分支：

| 配置 Getter | Java 默认值 | Native `sub_53A04` 实际处理 |
| :--- | :--- | :--- |
| `getAppId()` | `null` | **生效**：非空时写入根字段 `appId` |
| `isDevInfo()` | `true` | **生效**：`true` 时生成 `data.dev`，`false` 或未传 `config` 时省略 `dev` |
| `getContent()` | `null` | **生效**：传入 `sub_E8FC` 计算 `SHA256(content)` 写入根字段 `sign` |
| `getOuterInfo()` | `null` | **生效**：由 `sub_15B18` 遍历 `HashMap`，将 `JSONObject`（先 `toString()` 再经 `sub_16FC4` `cJSON_Parse`）、`String`、`Integer` 值直接平铺合并到根 JSON 中 |
| `getExtraInfo()` | `null` | **未生效**：JNI 读取后未传入任何构造函数（与 `GGD_LITE` 使用 `extraInfo` 的设计刚好相反） |
| `isAlInfo()` | `false` | **未生效**：JNI 读取返回值被丢弃 |
| `getLevel()` | `1` | **未生效**：JNI 读取返回值未使用，根字段 `level` 始终固定为 `10` |

### 根 JSON 字段明细

| 字段 | 类型 | 说明 / 固定值 |
| :--- | :--- | :--- |
| `data` | `dict` | 包含 `dev`（可选）、`test`、`gid` |
| `appId` | `str` | 宿主传入的应用 ID（单参 `getData(Context)` 无此字段） |
| `libVer` | `str` | 原生风控核版本号（固定 `"2.7.4"`） |
| `lib` | `str` | 原生库标识（固定 `"GGD"`） |
| `ct` | `str` | 客户端类型常量（固定 `"1"`） |
| `crt` | `str` | 运行时常量（固定 `"5"`） |
| `level` | `int` | 采集等级常量（固定 `10`） |
| `ts` | `int` | `sub_113E0`：13 位毫秒级整数时间戳（失败兜底 `-1`） |
| `et` | `int` | 本次原生采集耗时（`clock_gettime(1)` 毫秒差值） |
| `sign` | `str` | `sub_E8FC`：传入 `content` 时为 `SHA256(content)` 的 64 位小写 hex；未传入或空时为 `""` |
| *`<outerInfo keys>`* | `any` | 若配置了 `outerInfo`，其合法条目直接平铺合并至根 JSON 顶层 |

---

## 8. 真机采样解密基准验证

已使用本地真机（`Redmi` / `Xiaomi`，`GGD v2.7.4`）采集的 `GeeToken`（`3593` 字节，`GEE\x00\x05`）完成解密与签名回环校验（原始脱敏/本地样本保存在 `.gitignore` 忽略的 `resources/geetoken/sample.json`，不入库）：

- **IV 双半段校验**：前 8 字节为随机小写 hex，后 8 字节与 `SHA256(plaintext)[:8]` 完全一致。
- **`gid.sign` 校验**：本地 `sign_gid(fp, ts)` 生成的 `G02-...` 与 `sign` 与真机样本完全一致。
- **字段数量核对**：`root` 10 键、`data.dev` 40 键、`data.test` 49 键（`brl` 11 键、`build` 17 键、`sat` 4 键）、`data.gid` 16 键，与本文档第 3 节字段表一一对应。
