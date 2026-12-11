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


@dataclass
class RiskInfo:
    """GeeToken `data.test` 风险检测"""

    root: list[str] = field(default_factory=list)  # Root 文件与特征列表
    root_remount: list[str] = field(
        default_factory=list
    )  # Root/重挂载/可写目录特征列表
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
            'rrt': list(self.root_remount),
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
    test: RiskInfo = field(default_factory=RiskInfo)  # 风险检测
    dev: DeviceInfo | None = None  # 设备信息 (关闭 isDevInfo 时为 None)
    app_id: str = '54847f3301740c85982a1d3d566bd24e'  # 极验应用 ID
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

        root: dict[str, Any] = {
            'data': data,
            'appId': self.app_id,
            'libVer': self.lib_ver,
            'sign': self.sign,
            'lib': self.lib,
            'ct': self.ct,
            'crt': self.crt,
            'level': self.level,
            'ts': self.ts,
            'et': self.et,
        }
        if self.extra_info:
            root.update(self.extra_info)
        return root

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(',', ':'), ensure_ascii=False)
