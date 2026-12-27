import json
import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class DeviceInfo:
    """GeeToken `data.dev` 设备信息"""

    app: str  # 应用名称
    pkg_name: str  # 包名
    pkg_sign: str  # 签名 SHA-1
    platform: str = ''  # 平台/品牌 (ro.product.brand)
    model: str = ''  # 设备型号
    os_version: str = ''  # 系统版本
    app_version: str = ''  # 应用版本号 (versionName)
    build: str = ''  # 构建号 (versionCode)
    width: int = 0  # 屏幕宽度 (px)
    height: int = 0  # 屏幕高度 (px)
    boot_time: int = -1  # 开机时长 (失败 -1)
    os: str = 'android'  # 系统类型
    ip: dict[str, str] = field(default_factory=dict)  # 网卡 IPv4/IPv6
    gpa: int = 0  # Google Play 服务可用性
    aum: int = 0  # 音频服务状态 (失败 -100/-101)

    def to_dict(self) -> dict[str, Any]:
        return {
            'app': self.app,
            'ven': self.pkg_name,
            'ps': self.pkg_sign,
            'pla': self.platform,
            'mod': self.model,
            'osv': self.os_version,
            'rel': self.app_version,
            'bui': self.build,
            'w': self.width,
            'h': self.height,
            'bt': self.boot_time,
            'os': self.os,
            'ip': dict(self.ip),
            'gpa': self.gpa,
            'aum': self.aum,
        }


@dataclass(frozen=True, slots=True)
class BatteryInfo:
    """GeeGuard `data.dev` 电池状态组 (`br`/`bs`/`plu`/`hea`/`btv`/`btc`)"""

    level: int = 80  # 电量百分比 (br, 0-100)
    status: int = 3  # 充电状态 (bs, 3=未充电放电中)
    plugged: int = 0  # 供电方式 (plu, 0=未插电)
    health: int = 2  # 健康状态 (hea, 2=良好)
    voltage: int = 4150  # 电池电压 mV (btv)
    capacity: int | float = 5000  # 电池容量 mAh (btc)

    def to_dict(self) -> dict[str, int | float]:
        return {
            'br': self.level,
            'bs': self.status,
            'plu': self.plugged,
            'hea': self.health,
            'btv': self.voltage,
            'btc': self.capacity,
        }


@dataclass
class GuardDeviceInfo(DeviceInfo):
    """GeeGuard (`GGD`) `data.dev` 完整设备信息 (40 键)"""

    pkg_sign_v2: str = ''  # APK v2 签名块证书 SHA-1 (ps2)
    pkg_path: str = ''  # APK 安装路径 (prp)
    battery: BatteryInfo = field(default_factory=BatteryInfo)  # 电池状态组
    country: str = 'CN'  # 国家码 (cou)
    language: str = 'zh'  # 语言码 (lang)
    brightness: int = 50  # 系统屏幕亮度 (bri)
    scaled_density: float = 3.0  # 字体缩放密度 (s)
    sim_operator: str = '46000'  # 运营商 MCC+MNC (op)
    carrier: str = '中国移动'  # 运营商名称 (car)
    radio: str = 'WIFI'  # 网络连接类型/制式 (rad)
    mem_total: str = '11842316'  # /proc/meminfo MemTotal kB (mem)
    total_storage: int = 239_000_000_000  # /storage/emulated/0/ 总字节数 (tsz)
    avail_storage: int = 120_000_000_000  # /storage/emulated/0 可用字节数 (asz)
    loc: dict[str, Any] = field(
        default_factory=lambda: {'st': 0, 'se': '1'}
    )  # 定位占位 (loc)
    is_main: int = 1  # 是否主进程 (ism)
    sim_state: int = 5  # SIM 卡状态 (sim, 5=READY)
    ssid: str = ''  # Wi-Fi SSID (当前版本硬编码空串)
    bssid: str = ''  # Wi-Fi BSSID (当前版本硬编码空串)
    rssi: int = -1  # Wi-Fi RSSI (当前版本硬编码 -1)
    hdt: str = ''  # 鸿蒙设备类型 (ro.build.ohos.devicetype)

    def to_dict(self) -> dict[str, Any]:
        base = super().to_dict()
        bat = self.battery.to_dict()
        return {
            'app': base['app'],
            'ven': base['ven'],
            'ps': base['ps'],
            'ps2': self.pkg_sign_v2 or self.pkg_sign,
            'prp': self.pkg_path,
            'pla': base['pla'],
            'mod': base['mod'],
            'osv': base['osv'],
            'rel': base['rel'],
            'bui': base['bui'],
            'br': bat['br'],
            'bs': bat['bs'],
            'plu': bat['plu'],
            'hea': bat['hea'],
            'btv': bat['btv'],
            'cou': self.country,
            'lang': self.language,
            'w': base['w'],
            'h': base['h'],
            'bt': base['bt'],
            'bri': self.brightness,
            's': self.scaled_density,
            'op': self.sim_operator,
            'car': self.carrier,
            'btc': bat['btc'],
            'rad': self.radio,
            'mem': self.mem_total,
            'tsz': self.total_storage,
            'asz': self.avail_storage,
            'os': base['os'],
            'loc': dict(self.loc),
            'ism': self.is_main,
            'ip': base['ip'],
            'sim': self.sim_state,
            'ssid': self.ssid,
            'bssid': self.bssid,
            'rssi': self.rssi,
            'gpa': base['gpa'],
            'hdt': self.hdt,
            'aum': base['aum'],
        }


@dataclass
class RiskInfo:
    """GeeToken `data.test` 风险检测"""

    root: list[str] = field(default_factory=list)  # Root 文件与特征列表
    runtime_risk: list[str] = field(
        default_factory=list
    )  # FakeLocation / Frida gmain 线程检测 (rrt)
    debug: int = 0  # 调试器检测
    emulator: int = 0  # 模拟器检测
    sys_anomaly: int = 0  # 系统/环境特征异常检测
    virtual_app: int = 0  # 多开/容器检测
    tamper: int = 0  # 篡改/注入特征检测
    read_only: int = 0  # 系统设置/只读状态检测
    compat: int = 0  # 低版本兼容与环境检测
    accessibility: list[str] = field(default_factory=list)  # 已启用的无障碍服务列表
    proxy: int = 0  # 网络代理检测
    vpn: int = 0  # VPN/虚拟网络检测
    boot_id: str = ''  # 内核启动 ID

    def to_dict(self) -> dict[str, Any]:
        return {
            'r': list(self.root),
            'rrt': list(self.runtime_risk),
            'd': self.debug,
            'e': self.emulator,
            's': self.sys_anomaly,
            'va': self.virtual_app,
            't': self.tamper,
            'ro': self.read_only,
            'c': self.compat,
            'as': list(self.accessibility),
            'p': self.proxy,
            'v': self.vpn,
            'bid': self.boot_id,
        }


@dataclass
class GuardRiskInfo:
    """GeeGuard (`GGD`) `data.test` 完整风险检测"""

    ir: int = 0  # 综合 Root/Hook/环境异常标记
    edp: list[str] = field(default_factory=list)  # 命中的异常分类短标签
    ka: dict[str, str] = field(default_factory=lambda: {'st': '-2'})  # Key Attestation
    iam: int = 0  # 模拟位置 (mock_location)
    idse: int = 0  # 开发者模式 (development_settings_enabled)
    iod: int = 0  # USB 调试 (adb_enabled)
    idv: int = 0  # FLAG_DEBUGGABLE 调试标记
    ads: str = 'stopped'  # init.svc.adbd 服务状态
    dtp: int = 0  # TracerPid 调试检测
    idc: int = 0  # Debug.isDebuggerConnected()
    xpd: int = 0  # Xposed 类探测
    sub: int = 0  # Substrate 检测
    slp: int = 0  # Hook/注入状态标志
    smp: list[str] = field(default_factory=list)  # /proc/{pid}/maps 注入特征库
    sh: str = ''  # libgtcore.so 代码段完整性哈希
    nhdp: list[str] = field(default_factory=list)  # 原生 libc/dl Hook 检测
    fi: dict[str, Any] = field(default_factory=dict)  # Frida 注入环境探测
    ghdp: list[str] = field(default_factory=list)  # GOT/MAPS Hook 检测
    rtp: list[str] = field(default_factory=list)  # 作弊/Hook 包名扫描 (API <= 29)
    rrt: list[str] = field(default_factory=list)  # FakeLocation / Frida gmain 线程
    rrs: list[str] = field(default_factory=list)  # 云真机/投屏控制服务
    rmp: list[str] = field(default_factory=list)  # /proc/self/mountpoints 模拟器特征
    pm: list[str] = field(default_factory=list)  # /proc/{pid}/maps 映射行数
    sp: list[str] = field(default_factory=list)  # maps fd readlink 重定向检测
    ro: list[str] = field(default_factory=list)  # 容器与 addon.d 检测
    sfp: list[str] = field(default_factory=list)  # QEMU/VBox/模拟器文件路径扫描
    iss: int = 0  # 固定占位返回值
    py: dict[str, str] = field(default_factory=dict)  # HTTP 代理 (host/port)
    onv: int = 0  # VPN 连接状态
    gas: list[str] = field(default_factory=list)  # 已启用无障碍服务列表
    lauf: str = ''  # 默认桌面安装时间 (UTC %Y-%m-%d %H:%M:%S)
    lauv: str = ''  # 默认桌面 versionName
    laun: str = ''  # 默认桌面名称
    lau: str = ''  # 默认桌面包名
    pat: str = ''  # 应用私有目录 (/data/user/0/<pkg>/files)
    sen: list[str] = field(default_factory=list)  # 原生传感器列表
    sou: str = ''  # /proc/asound/card0/id
    suv: str = ''  # su -v 输出
    mua: str = 'Android-Mms/2.0'  # TelephonyManager.getMmsUserAgent()
    brl: dict[str, str] = field(default_factory=dict)  # 硬件与系统校验子对象 (11 键)
    sb: int = 50  # 屏幕亮度 (screen_brightness)
    build: dict[str, str] = field(default_factory=dict)  # 系统属性子对象 (17 键)
    nnp: int = 0  # prctl(PR_GET_NO_NEW_PRIVS)
    srs: int = -101  # 录屏状态 (Android 15+ 为 0, 低版本 -101)
    boot_id: str = ''  # /proc/sys/kernel/random/boot_id
    sdi: str = ''  # /sys/block/mmcblk0/device/cid
    sat: dict[str, str] = field(default_factory=dict)  # 关键目录 stat 时间戳与 inode
    fit: str = '0'  # firstInstallTime / 1000
    lut: str = '0'  # lastUpdateTime / 1000

    def to_dict(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            'ir': self.ir,
            'edp': list(self.edp),
            'ka': dict(self.ka),
            'iam': self.iam,
            'idse': self.idse,
            'iod': self.iod,
            'idv': self.idv,
            'ads': self.ads,
            'dtp': self.dtp,
            'idc': self.idc,
            'xpd': self.xpd,
            'sub': self.sub,
            'slp': self.slp,
            'smp': list(self.smp),
            'sh': self.sh,
            'nhdp': list(self.nhdp),
            'fi': dict(self.fi),
            'ghdp': list(self.ghdp),
            'rtp': list(self.rtp),
            'rrt': list(self.rrt),
            'rrs': list(self.rrs),
            'rmp': list(self.rmp),
            'pm': list(self.pm),
            'sp': list(self.sp),
            'ro': list(self.ro),
            'sfp': list(self.sfp),
            'iss': self.iss,
            'py': dict(self.py),
            'onv': self.onv,
            'gas': list(self.gas),
        }
        if self.lauf:
            result['lauf'] = self.lauf
        if self.lauv:
            result['lauv'] = self.lauv
        if self.laun:
            result['laun'] = self.laun
        result.update(
            {
                'lau': self.lau,
                'pat': self.pat,
                'sen': list(self.sen),
                'sou': self.sou,
                'suv': self.suv,
                'mua': self.mua,
                'brl': dict(self.brl),
                'sb': self.sb,
                'build': dict(self.build),
                'nnp': self.nnp,
                'srs': self.srs,
                'bid': self.boot_id,
                'sdi': self.sdi,
                'sat': dict(self.sat),
                'fit': self.fit,
                'lut': self.lut,
            }
        )
        return result


@dataclass
class GidInfo:
    """GeeToken `data.gid` 设备指纹"""

    m: str = ''  # 持久化参数 (gt_m)
    model: str = ''  # 设备型号 (ro.product.model)
    d: str = ''  # 综合设备标识
    d_uuid: str = ''  # 降级随机 UUID 拼接串
    gid: str = ''  # 完整设备标识 (G02-...)
    sign: str = ''  # 指纹签名 (摘要 hex 末 16 位)
    fp: str = ''  # 设备指纹 (64 位小写 SHA-256)
    fp_kind: str = ''  # 指纹生成级别 (1/2/3)
    ver: str = '3.0.0'  # 指纹协议版本
    ts: str = ''  # 指纹首次生成时间戳 (秒)
    name: str = 'geeid'  # 模块名称
    oaid: str = ''  # 匿名设备标识符
    uid: str = ''  # 持久化用户标识
    sot: str = ''  # 设备特征摘要 (Utils.d)
    mid: str = ''  # Widevine DRM 设备 ID (Base64)
    vmds: str = ''  # VBMeta 摘要前 16 字节

    def to_dict(self) -> dict[str, Any]:
        return {
            'm': self.m,
            'm_m': self.model,
            'd': self.d,
            'd_u': self.d_uuid,
            '3.0': self.gid,
            'sign': self.sign,
            'fp': self.fp,
            'fp_k': self.fp_kind,
            'ver': self.ver,
            'ts': self.ts,
            'name': self.name,
            'oaid': self.oaid,
            'uid': self.uid,
            'sot': self.sot,
            'mid': self.mid,
            'vmds': self.vmds,
        }


@dataclass
class GeeToken:
    """GeeToken 根载荷结构"""

    gid: GidInfo = field(default_factory=GidInfo)  # 设备指纹
    test: RiskInfo | GuardRiskInfo = field(default_factory=RiskInfo)  # 风险检测
    dev: DeviceInfo | None = None  # 设备信息 (关闭 isDevInfo 时为 None)
    app_id: str | None = '54847f3301740c85982a1d3d566bd24e'  # 极验应用 ID
    lib_ver: str = '2.7.1.1'  # 原生库版本号
    sign: str = ''  # 外部传入 content 的 SHA-256 hex
    lib: str = 'GGD_LITE'  # 原生库标识
    ct: str = '1'  # 客户端类型常量
    crt: str = '5'  # 运行时常量
    level: int = 10  # 采集等级
    ts: int = field(default_factory=lambda: int(time.time() * 1000))  # 生成时间戳 (ms)
    et: int = 0  # 采集耗时 (ms)
    extra_info: dict[str, Any] = field(default_factory=dict)  # 平铺到根对象的扩展字段

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {}
        if self.dev is not None:
            data['dev'] = self.dev.to_dict()
        data['test'] = self.test.to_dict()
        data['gid'] = self.gid.to_dict()

        root: dict[str, Any] = {'data': data}
        if self.app_id is not None:
            root['appId'] = self.app_id
        root.update(
            {
                'libVer': self.lib_ver,
                'sign': self.sign,
                'lib': self.lib,
                'ct': self.ct,
                'crt': self.crt,
                'level': self.level,
                'ts': self.ts,
                'et': self.et,
            }
        )
        if self.extra_info:
            root.update(self.extra_info)
        return root

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(',', ':'), ensure_ascii=False)
