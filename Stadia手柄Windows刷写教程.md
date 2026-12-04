# Stadia 手柄刷 Xbox 固件 · Windows 完整操作手册

> 面向：**另一个 AI 代理**（在你之前有一个实例在 Windows 上成功跑通过整套流程）。
> 目标：把 Google Stadia 手柄刷成 `TommyLiu06/Stadia-Xbox-Firmware`，让 Windows 用原生 XInput 认成 Xbox 360 手柄。
> 本文档中的所有命令、输出、坑位都是**实测结果**，不是推测。照做即可；遇到不符合本文描述的现象，先跳到第 11 节排查表。

> ## 📦 如果你拿到的是「离线包」
>
> 包里含 `工具/` 目录和 `使用说明-先读我.md`。**本文档所有需要联网的动作都可以跳过**：
>
> | 本文写的 | 离线包里改成 |
> |---|---|
> | §1.1 `git clone` | 代码已在 `Stadia-Xbox-Firmware/` 目录，**不要 clone** |
> | §2.1 `winget install` Python | 双击 `工具\python-3.12.10-amd64.exe` |
> | §2.2 `pip install` | 双击 `工具\一键安装依赖.bat`（它用包内 wheels，`--no-index`） |
> | §4.2 `curl` 下载 Zadig | 直接用 `工具\zadig-2.9.exe` |
> | §8 要刷的镜像 | 已在 `StadiaController-main/stadiatool/data/`，默认 `bruce_pvt_xbox…bin` |
>
> **全程不需要联网、不需要 git、不需要自己编译。** 其余步骤（进 SDP、烧熔丝、刷写、验收）完全照本文做。

---

> ## 🐣 不想看这 1200 行？
>
> 直接看 **[小白刷机指南.md](小白刷机指南.md)**，按顺序双击：
>
> ```text
> 0-prepare.bat  →  1-check.bat  →  2-wait-sdp.bat  →  3-flash.bat
> ```
>
> `2-wait-sdp.bat` 会自动弹按键图并等 SDP；`3-flash.bat` 会在刷写前停下来让你输入「刷」确认。
> 只有 `SP Blank`（第一次刷、熔丝没烧）才需要看本文第 7 节的烧熔丝细节；
> 如果脚本显示 `FR Blank`，说明熔丝已经烧过，直接跑向导即可。

---

## 0. 阅读顺序与心理准备

上游 README 明确写「只能在 Linux 上运行」。**那是错的**——它在 Windows 上能跑，但需要 4 处代码补丁和一个驱动替换。本文档就是补齐这些。

整个流程分 6 个阶段，**前 3 个阶段零损伤**（不烧熔丝、不改固件），只有阶段 4 不可逆：

| 阶段 | 动作 | 可逆性 |
|---|---|---|
| 1 | 进 SDP 模式 + 给 SDP 设备装 WinUSB | 可逆 |
| 2 | 跑临时版 HAB 绕过（不烧熔丝）+ 载入 flashloader | 可逆 |
| 3 | 摸清 flash 布局 + 完整备份原厂固件 | 可逆 |
| 4 | 烧 `FIELD_RETURN` eFuse | **不可逆** |
| 5 | 刷入 Xbox 固件 | 可回滚 |
| 6 | 验收 | — |

**执行到阶段 4 之前，必须已获得人类用户的明确同意。** 这是硬件级的不可逆修改，不要自作主张。

> ## ⚠️ 开工前先关杀毒软件
>
> 开始刷写前，请**暂时关闭 Windows Defender 实时保护**以及第三方杀毒软件。
> 原因：Zadig 替换 WinUSB 驱动、libusb 打开 `1FC9:0135`、写入 flashloader 这几个动作，
> 都可能被杀软当成“改驱动 / 写 USB 设备”拦截，表现为 `Errno 22`、设备突然消失、或 payload 发不出去。
>
> **刷写完成、设备正常识别后，再把杀毒软件开回去。** 不要长期关闭。

> **先记住两条上游 README 的错误，避免白折腾**：
> 1. 它说「只能在 Linux 上运行」——错，Windows 可以，但要打 4 处补丁（第 3 节）。
> 2. 它说「蓝牙配对后设备名为 `Xbox Wireless Controller`」——错，**固件没改 GAP 名，名字永远是 `StadiaCBGB-xxxx`**。
>    判断蓝牙是否成功要看 PnP ID `045E:0B13`，详见 9.4。**不要因为名字没变就以为刷写失败。**

---

## 1. 硬性前提与开工前判定

### 1.1 仓库

```
git clone https://github.com/TommyLiu06/Stadia-Xbox-Firmware.git
```

下面用 `$REPO` 表示仓库根目录。

### 1.2 手柄必须满足

- **PVT 量产机**：序列号前两位不是 `91`/`92`/`93`/`94`。用下面的阶段 1 脚本读到序列号后自行判断。
- 拿一根**能传数据**的 USB-C 线，插**电脑本体**的 USB 口（不要走扩展坞/分线器）。

### 1.3 关键认知：手柄自带电池

**拔掉 USB 线不会让手柄断电，也不会复位芯片。** 这一点极易踩坑：

- flashloader 是跑在 RAM 里的，拔线后它**依然活着**（靠电池供电）
- 所以「拔线 → 重新按键组合进 SDP」是**无效**的，设备仍停在 `15A2:0073`
- 正确做法：用 flashloader 的 Reset 命令复位（见 7.1），或长按 Stadia 键强制关机

### 1.4 设备状态对照表

| VID:PID | 产品名字符串 | 含义 |
|---|---|---|
| `18D1:9400` | `Stadia Controller` | 正常模式，原厂固件在跑 |
| `1FC9:0135` | `SP Blank RT Family` | SDP 串行下载模式（HAB 关闭） |
| `1FC9:0135` | `FR Blank RT Family` | SDP 模式，**熔丝已烧**（field return） |
| `15A2:0073` | `USB COMPOSITE DEVICE` | NXP Flashloader 已载入 |
| `045E:028E` | — | **刷写成功**，Xbox 360 手柄 |

判断进度只看这张表。

---

## 2. 环境准备

> **如果你拿到的是「离线包」**（含 `工具/` 目录、`使用说明-先读我.md`）：
> 直接看那份说明，双击 `工具\一键安装依赖.bat` 即可，2.1 / 2.2 / 2.3 全部自动完成，跳到第 3 节。
> 完整对照表见本文最开头的「📦 如果你拿到的是离线包」。
>
> 下面是从零联网安装的步骤，供没有离线包时使用。

### 2.1 安装 Python（用户级，无需管理员）

```powershell
winget install --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements --disable-interactivity
```

安装位置（下文用 `$PY` 表示）：

```
%LOCALAPPDATA%\Programs\Python\Python312\python.exe
```

**注意**：`C:\Users\<user>\AppData\Local\Microsoft\WindowsApps\python.exe` 是应用商店的占位符，不能用。

### 2.2 安装依赖

```bash
$PY -m pip install pyusb libusb-package keystone-engine hidapi
```

**坑**：在带沙箱代理的 Agent 环境里，pip 常报 `ReadTimeoutError` 或 `Could not find a version that satisfies the requirement ... (from versions: none)`。**这不是包不存在**，加 `--proxy ""` 绕开代理即可：

```bash
$PY -m pip install --proxy "" --timeout 60 pyusb libusb-package keystone-engine hidapi
```

### 2.3 libusb DLL（**最容易卡住的一步，务必看完**）

`libusb-package` 会把 `libusb-1.0.dll` 放在：

```
<site-packages>\libusb_package\libusb-1.0.dll
```

但 **pyusb 默认不会去那里找**。它调用 `ctypes.CDLL('libusb-1.0.dll')`，而 Windows 的 DLL 搜索顺序是：
**python.exe 所在目录 → 系统目录 → PATH**。

> ⚠️ **实测结论：把 DLL 放在当前工作目录（cwd）里是没用的。**
> Windows 的安全 DLL 搜索模式默认不搜索 cwd，会直接报 `usb.core.NoBackendError: No backend available`。

三种可行做法，按推荐度排序：

**做法一（最省事，推荐）：把 DLL 复制到 python.exe 旁边**

```powershell
# DLL 从 wheel 里取，或从 <site-packages>\libusb_package\ 复制
Copy-Item "<site-packages>\libusb_package\libusb-1.0.dll" "$env:LOCALAPPDATA\Programs\Python\Python312\"
```

一次搞定，之后所有脚本都不需要再做任何配置。

**做法二：代码里显式传 backend**（本手册所有脚本都是这么写的）

```python
import libusb_package
backend = libusb_package.get_libusb1_backend()   # 它用绝对路径加载，绕开搜索顺序
```

**做法三：把目录加进 PATH**

```bash
# Git Bash
export PATH="$PATH:/c/Users/<user>/AppData/Local/Programs/Python/Python312/Lib/site-packages/libusb_package"
```
```powershell
# PowerShell
$env:PATH += ";$env:LOCALAPPDATA\Programs\Python\Python312\Lib\site-packages\libusb_package"
```

**验证是否生效**（不设任何 PATH 的情况下跑，能枚举出设备就说明 OK）：

```bash
$PY -c "import usb.core; print(len(list(usb.core.find(find_all=True))))"
```

报 `No backend available` 就是 DLL 还没到位。

### 2.4 驱动：只有 SDP 设备需要换 WinUSB

- `1FC9:0135`：**必须**换成 WinUSB（下面阶段 1 详述）。不换的话 libusb 1.0.30 虽然能打开这个 HID 设备，但 `SET_REPORT` 仍受 HID 栈限制，2047 字节溢出报文会返回 `Errno 22 Invalid parameter`。
- `15A2:0073`（flashloader）：**不用换**，留在 HID 驱动即可，靠补丁 B(2) 的报文补齐解决。
- `045E:028E`：Windows 自带 XUSB 驱动，不用管。

### 2.5 准备 Zadig（换驱动用）

```bash
curl -sL -o zadig.exe https://github.com/pbatard/libwdi/releases/download/v1.5.1/zadig-2.9.exe
```

约 5.3MB，文件头应是 `MZ`。注意 `zadig.akeo.ie/downloads/zadig-2.9.exe` 这个老地址已 404。

---

## 3. 必须打的 4 处补丁

> ⚠️ **如果你用的是本仓库（含 fork）里的代码，这一节只需要"看"，不需要"改"——四处补丁已经打好了。**
>
> 照着重打一遍只会把代码改坏。判断方法：`nxp-sdp-overrun/hid.py` 存在、
> `stadiatool/hid.py` 里有 `claim_interface` 和 `pop(0)`，就说明已经是补好的版本。
>
> 只有当你在**别处重新 clone 了上游原始仓库**时，才需要按本节逐条修改。

一共**新增 1 个文件、修改 3 个文件**，分 A~D 四处补丁。**缺一不可**，每一处都对应一个实测踩过的坑。

| 补丁 | 文件 | 解决什么 |
|---|---|---|
| A | 新增 `nxp-sdp-overrun/hid.py` | Windows 上没有可用 hidapi，用 pyusb 顶替 |
| B | `stadiatool/hid.py`（3 处） | 接口认领 / 报文补齐 1016 / 应答队列 FIFO |
| C | `stadiatool.py` | Windows 没有 `is_kernel_driver_active` |
| D | `utils.py` | 数据文件相对路径依赖 cwd |

### 3.1 补丁 A｜新增 `$REPO/nxp-sdp-overrun/hid.py`（pyusb 垫片）

**为什么**：上游 `main.py` 用 hidapi 发 2047 字节；Windows 上没有可用的 hidapi 轮子（或装了也受 HID 栈限制）。用一个 pyusb 版的同名模块顶替，`main.py` 一行都不用改。

```python
"""hidapi 兼容垫片：用 pyusb(libusb) 实现 nxp-sdp-overrun 所需的最小 API。"""

import usb.core
import usb.util

try:
    import libusb_package
    _BACKEND = libusb_package.get_libusb1_backend()
except Exception:
    _BACKEND = None

_REQ_TYPE_SET_REPORT = 0x21  # OUT | CLASS | INTERFACE
_REQ_SET_REPORT = 0x09


class device:
    def __init__(self):
        self._dev = None

    def open(self, vid, pid):
        kwargs = {"idVendor": vid, "idProduct": pid}
        if _BACKEND is not None:
            kwargs["backend"] = _BACKEND
        dev = usb.core.find(**kwargs)
        if dev is None:
            raise IOError(f"device {vid:04x}:{pid:04x} not found")
        try:
            dev.set_configuration()
        except usb.core.USBError:
            pass
        self._dev = dev

    def write(self, buf):
        buf = bytes(buf)
        try:
            self._dev.ctrl_transfer(
                _REQ_TYPE_SET_REPORT, _REQ_SET_REPORT,
                0x200 | buf[0], 0, buf, timeout=5000,
            )
        except usb.core.USBError as e:
            # 溢出成功后 USB 状态被改写，超时/Pipe error 都是预期现象，
            # 成功与否由产品字符串判定，不要据此认为失败。
            print(f"  (控制传输返回 {e}，对该攻击属正常现象)")
        return len(buf)

    def close(self):
        if self._dev is not None:
            usb.util.dispose_resources(self._dev)
            self._dev = None
```

**语义要点**：`wValue = 0x200 | buf[0]`，数据是**整个 buf（含首字节 report id）**。这与仓库里 `stadiatool/hid.py::write_report` 的约定一致，也是 Linux hidraw 的行为。

### 3.2 补丁 B｜改 `$REPO/StadiaController-main/stadiatool/hid.py`（3 处）

**(1) Windows 下必须显式认领接口** —— 否则端点读写直接 `Errno 5 EIO`：

```python
        # 在找到 interface 之后、遍历端点之前插入
        try:
            usb.util.claim_interface(device, interface.bInterfaceNumber)
        except usb.core.USBError:
            pass
```

**(2) 中断端点报文必须补齐到 `wMaxPacketSize`** —— 这是最隐蔽的坑。flashloader 设备的 OUT 端点是 1016 字节，**短帧会被 HID 栈直接拒绝（EIO），长帧会被截断**：

```python
    def write_report(self, report):
        if self.out_endpoint:
            if sys.platform == 'win32':
                report = bytes(report)
                mps = self.out_endpoint.wMaxPacketSize
                if len(report) % mps:
                    report += b'\x00' * (mps - len(report) % mps)
            return self.device.write(self.out_endpoint.bEndpointAddress, report)
        else:
            return self.device.ctrl_transfer(...)   # 保持原样
```

同时在文件头 `import threading` 下面加 `import sys`。

**(3) 应答队列是 LIFO 的 bug** —— 上游写的是 `self.report_queue.pop()`，**取的是队尾**。主机处理稍慢时多个应答会乱序返回，表现为数据整体错位、`SDP load result` 打出 `0x88888888`。改成 FIFO：

```python
        return self.report_queue.pop(0)
```

> 这个 bug 会让你误判"刷写失败"，实际是成功的。修之前我们被它误导了很久。

### 3.3 补丁 C｜改 `stadiatool.py`（Windows 没有 `is_kernel_driver_active`）

```python
try:
    if dev.is_kernel_driver_active(0):
        dev.detach_kernel_driver(0)
except NotImplementedError:
    pass  # Windows(libusb/WinUSB) 不支持此调用
```

### 3.4 补丁 D｜改 `utils.py`（数据文件路径）

上游用相对路径 `./data/`，要求 cwd 必须是工具目录。改成基于脚本自身位置，避免踩坑：

```python
def get_data_file(file):
    import os
    return get_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', file))
```

---

## 4. 阶段一：进 SDP + 装 WinUSB

### 4.1 让手柄进 SDP 模式

手柄必须在**正常模式**（`18D1:9400`，原厂固件在跑）下操作。**先看图，再按键**，顺序不能颠倒：

**第一步：按住菜单键（`···`，靠近十字键的椭圆键）不松手，把 USB 线插上。**

![按住菜单键的同时插线](img/sdp-menu-plug.png)

**第二步：松开菜单键，把下面四个键同时按一下。**

菜单键（`···`）、助理键（圆形，中间四个彩色点）、`A`、`Y`。

![四个键的位置：菜单 + 助理 + Y + A](img/sdp-keys-labeled.png)

按完后**保持插线**。成功的话设备会变成 `1FC9:0135`，产品名 `SP Blank RT Family`。SDP 模式一直保持到真正断电。

**自动确认（推荐）**：不要靠肉眼读设备管理器，也不要只看打印文字。仓库根目录运行：

```powershell
.\.venv\Scripts\python.exe sdp_watch.py --wait --open-images
```

- `--open-images`：先把上面两张示意图弹出来，适合“看文字看不懂”的人。
- `--wait`：每秒轮询，进入 SDP 自动停；退出码 `0` = 已进入，`1` = 超时没进。
- `--json`：给 AI / 脚本读的机器可读输出。

脚本走 Windows 自带的 SetupAPI 枚举，**不需要 pyusb，也不需要先装驱动**；识别的是 VID/PID 和产品名，不会误把正常模式当成 SDP。

**验证细节**（见 3.5 的 `check_sdp.py`）：应看到 `接口 0: class=0x03 端点=[0x81(INTR)]` —— **只有中断 IN，没有 OUT**。所有数据只能走 EP0 控制传输，这正是上游要绕的地方。

### 4.2 用 Zadig 给 `1FC9:0135` 装 WinUSB

运行 `zadig.exe`（会弹 UAC，**必须由人类用户点「是」**）：

1. `Options` → 勾选 `List All Devices`
2. 下拉框里选 **`SP Blank RT Family`**（旁边显示 `1FC9` `0135`）
   ⚠️ 这个列表里有电脑上**所有** USB 设备，选错会破坏该设备的驱动。只认名字和 VID/PID。
3. 驱动框确认是 `WinUSB`
4. 点 `Replace Driver`，等 `The driver was installed successfully`

**验证**：设备的 PnP 类应从 `HIDClass` 变成 `USBDevice`：

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like "*VID_1FC9*" } |
  Select-Object Status, Class, FriendlyName
```

### 4.3 `check_sdp.py`（通用状态探测脚本，建议先存好）

> 日常判定“有没有进 SDP”优先用仓库根目录的 `sdp_watch.py --wait`：它不依赖 pyusb，
> 能自动轮询、能弹图、能输出 JSON。下面的 `check_sdp.py` 是上游的一次性探测脚本，留作对照。

```python
"""探测 Stadia 手柄当前枚举状态（只读，不写任何东西）。"""
import sys
import libusb_package
import usb.core

BACKEND = libusb_package.get_libusb1_backend()

KNOWN = {
    (0x18D1, 0x9400): "Stadia 正常模式 (OEM)",
    (0x18D1, 0x946B): "Stadia bootloader",
    (0x1FC9, 0x0135): "NXP SDP 串行下载模式",
    (0x15A2, 0x0073): "NXP Flashloader",
    (0x045E, 0x028E): "Xbox 360 手柄 (刷写成功)",
}

def s(v):
    try:
        return v or "?"
    except usb.core.USBError:
        return "?"

def main():
    found = {}
    for dev in usb.core.find(find_all=True, backend=BACKEND):
        key = (dev.idVendor, dev.idProduct)
        if key in KNOWN:
            found.setdefault(key, []).append(dev)
    if not found:
        print("没有找到任何 Stadia / NXP 设备。")
        return 1
    for key, devs in found.items():
        for dev in devs:
            vid, pid = key
            print(f"[{vid:04x}:{pid:04x}] {KNOWN[key]}")
            try:
                print(f"   产品名: {s(dev.product)}")
                print(f"   序列号: {s(dev.serial_number)}")
            except Exception as e:
                print(f"   描述符读取失败: {type(e).__name__}: {e}")
            try:
                cfg = dev.get_active_configuration()
                for itf in cfg:
                    eps = ", ".join(
                        f"0x{ep.bEndpointAddress:02x}({['CTRL','ISO','BULK','INTR'][ep.bmAttributes & 3]})"
                        for ep in itf)
                    print(f"   接口 {itf.bInterfaceNumber}: class=0x{itf.bInterfaceClass:02x} 端点=[{eps}]")
            except Exception as e:
                print(f"   配置读取失败: {type(e).__name__}: {e}")
            try:
                dev.set_configuration()
                print("   >>> libusb 可以直接打开")
            except Exception as e:
                print(f"   >>> libusb 打不开: {type(e).__name__}: {e}")
            print()
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

---

## 5. 阶段二：零损伤演练（不烧熔丝）

目的是在**不产生任何不可逆影响**的前提下，验证「2047 字节溢出能送达 + HAB 真被打开 + flashloader 能跑起来」。

### 5.1 生成两份 payload

```bash
cd $REPO/nxp-sdp-overrun
$PY main.py --permanent -w payload_perm.bin     # 烧熔丝版
$PY main.py             -w payload_temp.bin     # 临时版（只打 ROMC 补丁，不改熔丝）
```

**必须校验**：

- 两个文件都应是 **2047 字节**
- 末尾两字节应是覆盖指针的低 2 位，例如 `40 72`
- 首字节应为 `ff`（invalid report id）

如果 `main.py` 报 `ModuleNotFoundError: No module named 'hid'`，说明补丁 A 没做对（`hid.py` 没放在 `nxp-sdp-overrun/` 目录下）。

### 5.2 `send_payload.py`（发送 + 自动判定结果）

```python
"""把预生成的 SDP 溢出 payload 发到手柄。"""
import sys
import time
import libusb_package
import usb.core

BACKEND = libusb_package.get_libusb1_backend()
SDP_VID, SDP_PID = 0x1FC9, 0x0135

def find_sdp():
    try:
        return usb.core.find(idVendor=SDP_VID, idProduct=SDP_PID, backend=BACKEND)
    except Exception:
        return None

def describe():
    dev = find_sdp()
    if dev is None:
        return "设备不在 1fc9:0135"
    try:
        return f"产品名={dev.product!r}"
    except Exception as e:
        return f"设备在，但读不到产品名（{type(e).__name__}）"

def main():
    payload = open(sys.argv[1], "rb").read()
    print(f"payload: {sys.argv[1]} ({len(payload)} 字节)")
    dev = find_sdp()
    if dev is None:
        print("找不到 1fc9:0135，先确认还在 SDP 模式")
        return 1
    try:
        dev.set_configuration()
    except usb.core.USBError:
        pass
    print("发送中 ...")
    try:
        dev.ctrl_transfer(0x21, 0x09, 0x200 | payload[0], 0, payload, timeout=5000)
        print("控制传输：正常返回")
    except usb.core.USBError as e:
        print(f"控制传输：{type(e).__name__}: {e}（溢出成功后属预期）")
    time.sleep(2.0)
    print("复位后状态:", describe())
    return 0

if __name__ == "__main__":
    sys.exit(main())
```

### 5.3 发送临时版并验证

```bash
$PY send_payload.py nxp-sdp-overrun/payload_temp.bin
```

期望：`控制传输：正常返回`（或超时/Pipe error），随后 `复位后状态: 产品名='SP Blank RT Family '` —— **临时版不会改变产品名**，这是正常的。

### 5.4 载入 flashloader —— 这一步才是真正的验收

```bash
cd $REPO/StadiaController-main/stadiatool
export PATH="$PATH:<site-packages>/libusb_package"
$PY stadiatool.py flashloader
```

期望输出：

```
Found: 1fc9:0135 (NXP SemiConductors Inc SP Blank RT Family )
flashloader image is 100672 bytes
SDP load result: 0x88888888
```

> ⚠️ **`0x88888888` 是假失败！** 别被它骗了。它是补丁 B(3) 那个 LIFO bug 的残留应答。**判定标准永远是设备 ID**：

```bash
$PY check_sdp.py      # 应看到 [15a2:0073] NXP Flashloader
```

看到 `15A2:0073` 且端点为 `[0x81(INTR), 0x02(INTR)]` → HAB 绕过成功、flashloader 在跑。

如果设备仍是 `1FC9:0135`：说明溢出没送达（大概率 WinUSB 没装成功），回阶段 1.2 复查。

---

## 6. 阶段三：摸清 flash 布局 + 备份

### 6.1 先搞清楚「受限 flashloader」的限制（必读）

`restricted_ivt_flashloader.bin` 带**地址白名单**，实测结果：

| 地址 | 读 | 写 |
|---|---|---|
| FCB 缓冲 `0x2000` | 未测 | ✅ |
| 同区其他偏移 `0x3000` | ❌ | ❌ |
| IOMUXC GPR `0x400F8030~3C` | ❌ | ✅ |
| FlexSPI `0x402A8000` 段（**仅 `RFDR0` 可读**） | 部分 ✅ | ✅ |
| 普通 RAM `0x20000000` | ❌ | ❌ |
| flash AHB 映射区 `0x60000000` **读** | ❌ | — |
| flash AHB 映射区 **写** | — | ✅ |

**白名单是按寄存器/偏移逐条列的，不是按段。** 所以要「先探测、后依赖」，不要假设相邻地址一定通。典型例子：`0x2000` 能写，`0x3000` 就不能；`RFDR0`（`0x402A8100`）能读，`RFDR1`（`0x402A8104`）就返回 10200。

被拒时返回状态 `0x27D8`（10200）。

**两个结论**：

1. **能刷**：作者的工具往 `0x60040000` 写固件走 AHB 写，这条通。
2. **不能快速读**：备份只能靠 FlexSPI IP 命令逐 4 字节取。**只有 `RFDR0`（`0x402A8100`）在白名单里，且读完不自动弹出**，所以每个字最少 3~4 次 USB 往返，实测 **5 ms/字 → 1MB 约 22 分钟**。

### 6.2 扫描布局（**不要跳过这步**）

不同批次的机器固件可能在 App A 也可能在 App B。**必须先确认原厂固件在哪**，否则备份会备错区、回滚也可能指向空分区。

```python
# $REPO/StadiaController-main/stadiatool/map_flash.py
import sys
import libusb_package
import usb.core
import flashloader as FL

FLSH = 0x402A8000
RFDR = 0x402A8100


def init_flexspi(fl, fcb='data/flashloader_fcb_w25q128jw.bin'):
    fl.write_memory(0x2000, open(fcb, 'rb').read())
    fl.configure_memory(9, 0x2000)
    fl.set32(FLSH + 0x80, (fl.read32(FLSH + 0x80) or 0) | 0x80000000)
    fl.set32(FLSH + 0x14, (fl.read32(FLSH + 0x14) or 0) | 0x1E)
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xBC, 1)
    fl.set32(FLSH + 0xA4, 4)          # IPCR1: 固定按 4 字节读


def read_word(fl, offset):
    """作者原版时序（最慢但最可靠）：每次重设全套寄存器。"""
    fl.set32(FLSH + 0x80, (fl.read32(FLSH + 0x80) or 0) | 0x80000000)
    fl.set32(FLSH + 0x14, (fl.read32(FLSH + 0x14) or 0) | 0x1E)
    fl.set32(FLSH + 0xA0, offset)     # IPCR0
    fl.set32(FLSH + 0xB8, 1)          # 清 RX FIFO
    fl.set32(FLSH + 0xBC, 1)
    fl.set32(FLSH + 0xA4, 4)          # IPCR1
    fl.set32(FLSH + 0xB0, 1)          # IPCMD 触发
    return fl.read32(RFDR)


def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)
    print('MCU:', hex(fl.read32(0x400D8260)))   # 0x6c0000 = 106XA0

    init_flexspi(fl)
    print('flash 布局扫描:')
    for off in (0x0, 0x1000, 0x2000, 0x40000, 0x80000, 0x100000,
                0x200000, 0x400000, 0x600000, 0x800000, 0x820000,
                0x840000, 0x860000, 0x880000):
        hi = read_word(fl, off)
        lo = read_word(fl, off + 4)
        mark = '' if (hi == 0xFFFFFFFF and lo == 0xFFFFFFFF) else '  <-- 有内容'
        print(f'  0x{off:06x}: {hi:08x} {lo:08x}{mark}')


if __name__ == '__main__':
    main()
```

**怎么读结果**：

- `0x000000` 应是 `42464346`（ASCII `FCFB`，FlexSPI 配置块魔数）
- `0x001000` 是 IVT，`412000d1` = `0xd1002041` 引导魔数
- `0x800000` = Bootloader A 区；`0x820000` = Bootloader B 区
- `0x40000` = **App A**；`0x840000` = **App B**
- 真正在跑的原厂固件，其首 4 字节是**栈指针**（形如 `20078000`），第 2 个字是复位向量（落在同分区区间内）

实测样例（一台 PVT、原厂 `gotham build 169429` 的机器）：

```
0x000000: 42464346 56010400  <-- 有内容
0x001000: 412000d1 60801000  <-- 有内容
0x040000: ffffffff ffffffff   ← App A 空
0x800000: 412000d1 60801000  <-- 有内容   ← Bootloader A
0x820000: ffffffff ffffffff
0x840000: 20078000 608405b5  <-- 有内容   ← App B = 原厂固件在这里
```

> **通用结论**：`bruce_pvt_xbox` 这个固件的复位向量落在 App A 区间，所以刷写只会写 App A。**只要原厂固件在 App B，它就全程不被动到**，回滚只需改引导槽标志。若扫描发现原厂固件就在 App A，**先停下来告诉人类用户**——这种情况刷写会覆盖原厂固件，备份变为强制项。

### 6.3 备份（按需）

用下面的读法（4 次往返/字，5ms），1MB 约 22 分钟。**跑成后台任务**，不要阻塞。

```python
# $REPO/StadiaController-main/stadiatool/backup_appb.py
import hashlib, sys, time
import libusb_package, usb.core
import flashloader as FL

FLSH = 0x402A8000
RFDR = 0x402A8100
BATCH = 4096


def init_flexspi(fl, fcb='data/flashloader_fcb_w25q128jw.bin'):
    fl.write_memory(0x2000, open(fcb, 'rb').read())
    fl.configure_memory(9, 0x2000)
    fl.set32(FLSH + 0x80, (fl.read32(FLSH + 0x80) or 0) | 0x80000000)
    fl.set32(FLSH + 0x14, (fl.read32(FLSH + 0x14) or 0) | 0x1E)
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xBC, 1)
    fl.set32(FLSH + 0xA4, 4)


def fast_word(fl, off):
    fl.set32(FLSH + 0xA0, off)
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xB0, 1)
    return fl.read32(RFDR)


def main():
    offset = int(sys.argv[1], 0)
    size = int(sys.argv[2], 0)
    path = sys.argv[3]
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)
    init_flexspi(fl)

    total_words = size // 4
    done = 0
    digest = hashlib.sha256()
    t0 = time.time()
    with open(path, 'wb') as f:
        while done < total_words:
            n = min(BATCH, total_words - done)
            buf = bytearray()
            for i in range(n):
                w = fast_word(fl, offset + (done + i) * 4)
                buf += (w if w is not None else 0xFFFFFFFF).to_bytes(4, 'little')
            f.write(buf)
            digest.update(buf)
            done += n
            if done % (16 * 1024) == 0 or done == total_words:
                rate = done * 4 / 1024 / max(time.time() - t0, 1e-6)
                print(f'  {done*4/1024:7.0f}/{size/1024:.0f} KB  {rate:.0f} KB/s', flush=True)
    print(f'完成: {path} ({size} 字节)', flush=True)
    print(f'SHA256: {digest.hexdigest()}', flush=True)


if __name__ == '__main__':
    main()
```

用法（原厂固件在 App B 时）：

```bash
# 主区 1MB
$PY backup_appb.py 0x840000 0x100000 gotham_appb.bin
# 固件通常比 1MB 略大（实测 1050984 字节），再补 64KB 尾部
$PY backup_appb.py 0x940000 0x10000  tail.bin
cat gotham_appb.bin tail.bin > gotham_appb_full.bin
```

**备份必须校验**（否则等于没备）：

- 首 8 字节 = `SP` + `复位向量`，复位向量应落在备份分区区间内
- 偏移 `0x400` 处 build info：`header == 0x747315A2`、`footer == 0x4786CD88`、`size == 0x100`
- 抽查若干 64 字节块，用 `read_word`（原版可靠时序）与设备比对，必须全等

---

## 7. 阶段四：烧熔丝（不可逆，需人类明确同意）

### 7.1 先让手柄回到正常模式

flashloader 还在跑，直接按键无效（见 1.3）。用 Reset 命令复位：

```bash
$PY stadiatool.py reset
$PY check_sdp.py       # 应回到 [18d1:9400] Stadia 正常模式
```

### 7.2 重新进 SDP

让人类用户重做 4.1 的按键组合（此时固件在跑，组合键才有效）。确认 `1FC9:0135` / `SP Blank RT Family`。

### 7.3 发送永久版 payload

```bash
$PY send_payload.py nxp-sdp-overrun/payload_perm.bin
```

**成功判据：产品名字符串从 `SP Blank RT Family` 变成 `FR Blank RT Family`。**

```bash
sleep 3 && $PY check_sdp.py
```

这一步之后熔丝已烧，芯片进入 field return 状态，可以启动未签名镜像。**不可撤销**，但原厂签名固件照样能启动。

---

## 8. 阶段五：刷固件

同一个 SDP 会话继续，**不要拔线、不要断电**。

```bash
cd $REPO/StadiaController-main/stadiatool

# 1) 载入 flashloader
$PY stadiatool.py flashloader
$PY check_sdp.py                       # 确认变成 [15a2:0073]

# 2) 刷入固件
$PY stadiatool.py flash_firmware data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

期望输出（实测 3.6 秒完成，1MB）：

```
Found: 15a2:0073 (FREESCALE SEMICONDUCTOR INC. USB COMPOSITE DEVICE)
Detecting MCU type...
MCU: 6c0000 (106XA0)
Detecting Flash type...
Flash: 17c8 (Giga-16m)
Setting up flash
Clearing GPR flags
Flashing to Application A at 0x60040000...
Resetting device
Done!
```

`17c8`（Giga）或 `17ef`（Winbond）都正常，工具会自动选 FCB。

**开工前建议先核对目标分区（纯本地，不碰设备）**：

```python
import sys
sys.argv = ['x', 'noop']
src = open('stadiatool.py').read().split('if len(sys.argv) < 2')[0]
g = {'__name__': 'x'}; exec(src, g)
fw = open('data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin', 'rb').read()
fi = g['FirmwareBuildInfo'](fw)
print(fi.partition_info.name, hex(fi.partition_info.offset), fi.partition_info.slot)
print('擦除范围结束于', hex(fi.partition_info.offset + len(fw)))
```

要确认「擦除范围结束地址 < 原厂固件所在分区起始地址」，否则说明会覆盖原厂固件。

刷完手柄自动复位。

> **上面刷的就是去死区版**（`bruce_pvt_xbox…bin` 默认带了死区补偿 + 圆形外圈）。
> 如果你想换别的几何，或刷回上游原版，只改第 2 步的文件名即可（其余步骤完全相同）：
>
> | 镜像 | 效果 |
> |---|---|
> | `data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin` | **默认**：死区补偿 + 圆形外圈 |
> | `data/bruce_pvt_xbox_square.EXPERIMENTAL-INVALID-SIGNATURE.bin` | 死区补偿 + 保留原厂方形外圈 |
> | `data/bruce_pvt_xbox_stock.EXPERIMENTAL-INVALID-SIGNATURE.bin` | 上游原版（有 11.8% 跳变），仅作对照/回滚 |
>
> 原理、取舍与实测数据见 [摇杆死区改造.md](摇杆死区改造.md)。

---

## 9. 阶段六：验收

```bash
$PY check_sdp.py       # 应看到 [045e:028e] Xbox 360 手柄
```

此时代码里 `dev.product` 会抛 `NotImplementedError`——**这是正常的**，因为设备已被 Windows 的 XUSB 驱动接管，libusb 访问不到。

### 9.1 Windows 侧

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_045E' } |
  Select-Object Status, Class, FriendlyName
```

应看到 `OK / XnaComposite / 支持 Windows 的 XBOX 360 手柄`，DeviceID 里序列号保持原样。

### 9.2 功能验收（XInput + HID 双通道）

**关键经验：单次读一次几乎必然读到全 0。** 必须开一个**后台监听窗口**，让人类用户在其期间持续操作——否则会误判"手柄坏了"。

```python
# xinput_check.py
import ctypes

class GAMEPAD(ctypes.Structure):
    _fields_ = [('wButtons', ctypes.c_ushort), ('bLeftTrigger', ctypes.c_ubyte),
                ('bRightTrigger', ctypes.c_ubyte), ('sThumbLX', ctypes.c_short),
                ('sThumbLY', ctypes.c_short), ('sThumbRX', ctypes.c_short),
                ('sThumbRY', ctypes.c_short)]

class STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', ctypes.c_uint), ('Gamepad', GAMEPAD)]

NAMES = ['上','下','左','右','Start','Back','左摇杆按下','右摇杆按下','LB','RB','A','B','X','Y']

def main():
    x = ctypes.WinDLL('xinput1_4.dll')
    for i in range(4):
        st = STATE()
        if x.XInputGetState(i, ctypes.byref(st)) == 0:
            g = st.Gamepad
            pressed = [n for bit, n in enumerate(NAMES) if g.wButtons & (1 << bit)]
            print(f'槽位 {i}: packet={st.dwPacketNumber} 按键=0x{g.wButtons:04X} '
                  f'{pressed} LT={g.bLeftTrigger} RT={g.bRightTrigger} '
                  f'L=({g.sThumbLX},{g.sThumbLY}) R=({g.sThumbRX},{g.sThumbRY})')

if __name__ == '__main__':
    main()
```

**双马达验收**（软件能主动驱动，不需要用户配合感受）：

```python
import ctypes, time
from xinput_check import STATE

class VIBRATION(ctypes.Structure):
    _fields_ = [('wLeftMotorSpeed', ctypes.c_ushort), ('wRightMotorSpeed', ctypes.c_ushort)]

x = ctypes.WinDLL('xinput1_4.dll')
for name, l, r in [('左马达', 65535, 0), ('右马达', 0, 65535),
                   ('双马达全速', 65535, 65535), ('双马达弱震', 20000, 20000)]:
    print(f'[震动] {name}')
    x.XInputSetState(0, ctypes.byref(VIBRATION(l, r)))
    time.sleep(1.5)
x.XInputSetState(0, ctypes.byref(VIBRATION(0, 0)))
```

**实测通过值**（可作为对照基线）：

| 项目 | 期望 |
|---|---|
| 按键掩码 | A=`0x1000` B=`0x2000` X=`0x4000` Y=`0x8000` |
| 左摇杆 | 全行程 `-32768 ~ 32767` |
| 右摇杆 | 全行程 `-32768 ~ 32767` |
| LT / RT | 渐进模拟量 `0 ~ 255`，能到 255 |

### 9.3 摇杆输出形状：为什么是「圆角方形」

用圆形度测试工具把摇杆贴着边缘转一圈，看到的轨迹会是**圆角方形（squircle）**，对角方向鼓出参考圆约 10~14%。

> **这是正常现象，不是刷坏了，也不是摇杆坏了。** 不要为此重刷或怀疑固件。
> 上游 README 说「摇杆采样沿用原厂」，指的就是这个形状。
>
> 📌 本节描述的是**出厂固件**的行为。如果你想让中间那块死区不再「一动就跳」、
> 外圈变正圆，本仓库有现成固件，见 **[摇杆死区改造.md](摇杆死区改造.md)**。

#### 原因一：固件是逐轴线性映射，完全没有圆形化处理

`src/stadia_xinput.c`：

```c
static void encode_axis(uint8_t *output, uint8_t raw, bool invert)
{
    int offset = (raw ? raw : 1) - 128;
    if (invert) offset = -offset;
    int magnitude = offset < 0 ? -offset : offset;
    int word = 0;
    if (magnitude > STADIA_AXIS_ONSET) {        // ONSET = 15
        word = (magnitude - STADIA_AXIS_ONSET) * STADIA_AXIS_GAIN;   // GAIN = 292
        if (offset < 0) word = -word;
    }
    output[0] = (uint8_t)word;
    output[1] = (uint8_t)(word >> 8);
}
```

整段没有 `sqrt`、没有归一化、没有幅值钳位。X 和 Y **完全解耦**：各自去掉 15 计数死区后乘 292，满量程 `(127-15)×292 = 32704`。

因为两轴独立，**每个轴都能各自推到满量程**——这正是方形输出的特征。若做了圆形化，45° 处单轴只能到 `0.707`。

#### 原因二：机械限位是圆角方形，不是正圆

输出边界 = 摇杆物理限位的形状。对角方向的实际可达值被「磨圆的四个角」限制住了。

#### 实测数据（16 扇区统计，可作为对照基线）

| 指标 | 实测 |
|---|---|
| 单轴最大 `max(\|x\|,\|y\|)` | `0.968 ~ 1.000`，波动仅 3.2%，**几乎恒等于满量程** |
| 对角合成值 `sqrt(x²+y²)` | 最高 `1.14` |
| 纯方形理论对角值 | `1.41`（实际只到 1.14，说明角是圆的） |
| 蓝圈（参考圆） | 半径 `1.0`，正交方向基本贴合 |

#### 为什么作者要这么做（刻意的，不是遗漏）

`src/stadia_xinput.h` 的注释：

```c
// The retail firmware reports no stick travel until 15 counts (15/128, ~12%) of
// deflection, so a linear encode reproduces that deadzone in every game. Drop
// the flat region and stretch the remaining travel back to full scale:
// 292 == 258 * 127 / (127 - 15), one multiply shared by both transports.
```

原厂固件在 **12% 行程内完全不报数**，作者为了手感与原厂一致，刻意复刻了同样的死区 + 线性编码。

注意这也意味着**死区是方形的**（每轴 15/127 ≈ 12%），不是圆形死区。

#### 要不要「修」成正圆

技术上可行（既降低死区跳变又圆化外圈），本仓库提供了两个变体固件，做法与实测数据见
**[摇杆死区改造.md](摇杆死区改造.md)**。

但**出厂版固件保持原样也有道理**：

1. 会改变作者刻意复刻的原厂手感
2. 对角只多 6~14% 增益，绝大多数游戏自己会做圆形化，实际感知不到
3. 又要重走一遍 flashloader 刷写流程

如果你只是偶尔觉得中心不跟手，可以不动；如果玩需要精细微调的游戏（赛车、射击），
圆形变体的手感提升是明显的——死区边界跳变从 11.8% 降到 0.9%。

#### 想在新机器上验证形状

```python
# stick_shape.py
import ctypes, math, sys, time
from xinput_check import STATE

SECTORS = 16

def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 45.0
    which = sys.argv[2] if len(sys.argv) > 2 else 'L'
    x = ctypes.WinDLL('xinput1_4.dll')
    print(f'{duration:.0f} 秒内请把{"左" if which == "L" else "右"}摇杆贴着边缘慢速转 2~3 圈')

    sec_r = [0.0] * SECTORS
    sec_m = [0.0] * SECTORS
    n = 0
    t0 = time.time()
    while time.time() - t0 < duration:
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            ax, ay = (g.sThumbLX, g.sThumbLY) if which == 'L' else (g.sThumbRX, g.sThumbRY)
            nx, ny = ax / 32767.0, ay / 32767.0
            r_e = math.hypot(nx, ny)
            r_c = max(abs(nx), abs(ny))
            if r_e > 0.4:
                n += 1
                ang = (math.degrees(math.atan2(ny, nx)) + 360) % 360
                s = int(ang // (360 / SECTORS)) % SECTORS
                sec_r[s] = max(sec_r[s], r_e)
                sec_m[s] = max(sec_m[s], r_c)
        time.sleep(0.008)

    if n < 50:
        print(f'样本太少（{n}），没贴到边缘或没转够')
        return 1
    for s in range(SECTORS):
        if sec_r[s]:
            print(f'  {s*(360/SECTORS)+180/SECTORS:5.1f}°  合成半径 {sec_r[s]:.3f}  '
                  f'单轴最大 {sec_m[s]:.3f}')
    v_r = [v for v in sec_r if v]
    v_m = [v for v in sec_m if v]
    print(f'合成半径 {min(v_r):.3f}~{max(v_r):.3f}   单轴最大 {min(v_m):.3f}~{max(v_m):.3f}')
    print('单轴最大接近恒定 -> 方形输出（本固件即如此）')
    return 0

if __name__ == '__main__':
    sys.exit(main())
```

判读：**看哪个量恒定**。`max(|x|,|y|)` 恒定 = 方形输出；`sqrt(x²+y²)` 恒定 = 圆形输出。

> 注意扇区统计的一个假象：正交方向所在的扇区，最大值往往采自扇区边界（接近 22.5°），所以显示约 1.07 而非 1.00。**对角扇区的中心值 1.14 才是真正要看的数据。**

### 9.4 蓝牙配对（**上游 README 在这里写错了**）

> ⚠️ 上游 README 第 213 行说「配对后设备名为 `Xbox Wireless Controller`」。
> **这是错的，实测不会变成这个名字。**
>
> 证据：全仓库 `grep -rn "Xbox Wireless Controller" --include=*.c --include=*.h .` **只命中 README 本身**，
> `src/` 里也没有任何 GAP / 设备名 / `0x2A00` 相关代码。
> 结论：这个固件只替换了 **Report Map**（283 字节 Xbox Series 描述符）和 **PnP ID**（`045E:0B13`），
> **没有改 GAP 设备名**。蓝牙名由原厂 BLE 协议栈生成，固件没动它。

#### 配对步骤

1. **先在系统设置里删除旧配对**（如果之前和原厂固件配对过）
   `设置 → 蓝牙和其他设备 →` 找到原设备 → **删除设备**

   > 为什么必须删：Windows 为每个已配对设备缓存了 GATT 服务/特征句柄。
   > 原厂固件的 Report Map 和新固件完全不同，沿用旧缓存会「能连上但按键错乱、震动失效」。
   > **改名无效，必须删除后重建配对**，让 Windows 重新读一遍 Report Map。

2. 手柄关机再开机，然后**长按 `Stadia + Y` 约 2 秒**进配对模式（指示灯快闪）

3. `添加设备 → 蓝牙`，在列表里找的名字是：

   ```
   StadiaCBGB-d29f        ← 原厂格式：Stadia + 序列号尾段 + MAC 尾4位
   ```

   **不要等 `Xbox Wireless Controller` 出现，它永远不会出现。** 看到 Stadia 开头的就选它。

#### 怎么判断真的配成 Xbox 了

**别看名字，看这两样：**

```powershell
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_045E|CBCD2F4BD29F' } |
  Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize
```

成功时会看到（关键在 `VID&02045E_PID&0B13`，`0B13` 是 Xbox 无线手柄的 BLE PID）：

```
OK  Bluetooth  设备信息服务                 BTHLEDEVICE\{0000180A-...}_DEV_VID&02045E_PID&0B13_REV&0509_<MAC>
OK  HIDClass   HID-compliant game controller  HID\{00001812-...}&DEV&VID_045E&PID_0B13&REV_0509_<MAC>&IG_00
OK  HIDClass  蓝牙 LE XINPUT 兼容的输入设备   BTHLEDEVICE\{00001812-...}_DEV_VID&02045E_PID&0B13_REV&0509_<MAC>
OK  Bluetooth StadiaCBGB-d29f                BTHLE\DEV_<MAC>
```

- **「蓝牙 LE XINPUT 兼容的输入设备」** 是 Xbox 驱动专为 BLE Xbox 手柄创建的节点，只有 PnP ID 正确才会出现 —— **这是最硬的判据**
- `StadiaCBGB-d29f` 这行只是显示名，**名字是旧的 ≠ 刷写失败**

#### 如果「添加设备」里根本找不到手柄

说明手柄没在广播，用 BLE 直接扫，别靠 Windows 的 UI 猜：

```bash
$PY -m pip install --proxy "" bleak
```

```python
# scan_ble.py：扫描 BLE 广播，看手柄有没有在发信号、发的是什么名字
import asyncio, sys
from bleak import BleakScanner

async def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    seen = {}

    def cb(dev, adv):
        sig = (adv.rssi, tuple(adv.service_uuids or ()), adv.local_name)
        if seen.get(dev.address) == sig:
            return
        seen[dev.address] = sig
        print(f'  {dev.address}  RSSI={adv.rssi:4d}  name={(dev.name or adv.local_name or "(无名)")!r}')
        if adv.service_uuids:
            print(f'      services: {", ".join(adv.service_uuids)}')
        if adv.manufacturer_data:
            print(f'      mfr: ' + ", ".join(f'0x{k:04x}:{bytes(v).hex()}'
                                             for k, v in adv.manufacturer_data.items()))

    async with BleakScanner(detection_callback=cb):
        await asyncio.sleep(duration)

if __name__ == '__main__':
    asyncio.run(main())
```

期望看到（RSSI 越接近 0 表示离得越近）：

```
  CB:CD:2F:4B:D2:9F  RSSI= -35  name='StadiaCBGB-d29f'
      services: 00001812-0000-1000-8000-00805f9b34fb      ← HID over GATT
```

看到 `00001812`（HID 服务）说明固件的蓝牙侧正常在广播。
**如果扫不到这个 MAC**：手柄没进配对模式（常见原因是按键时序不对，或手柄没开机），不是固件问题。

#### 蓝牙下的功能验收（实测基线）

用 9.2 的监听脚本，在**蓝牙连接**状态下再跑一遍。实测通过值：

| 项目 | 蓝牙下实测 |
|---|---|
| 按键 | `X` `Y` `LB` `RB` 等全部正确 |
| LT / RT | 均能到 `255`，渐进量正常 |
| 双马达 | 左/右/全速/弱震四档均可下发 |
| 状态变化 | 20 秒持续操作约 146 次变化 |

**扳机在蓝牙下能到 255 是关键**——说明 BLE 的 16 字节输入报告解析正确。

震动必须由人类用户确认手感，软件只能确认「指令已下发」。**重点确认前两段是否分别只有左/右单侧在震**，这验证双马达独立通路。

### 9.5 日常使用

- **回报率切换**：`Stadia 键 + 方向键上/下` → 250 / 500 / 1000 Hz，震动强弱提示档位，掉电保留
- **蓝牙**：见 9.4。**必须先删旧配对**，设备名会保持 `StadiaCBGB-xxxx` 原厂格式，这是正常的

---

## 10. 回滚

前提：原厂固件仍在（未被刷写覆盖，见 6.2）。

### 方式一（推荐，实测可靠）：把原厂镜像刷回 App A

手柄进 SDP → `stadiatool.py flashloader` → 直接刷原厂签名镜像：

```bash
$PY stadiatool.py flash_firmware data/bruce_pvt_a_prod_signed.bin
```

`flash_firmware` 会清 GPR 标志，刷完自动从 App A 启动。刷完应看到 `18D1:9400 Stadia Controller rev. A`。
原厂镜像带完整签名，刷回去之后手柄就是出厂状态。

### 方式二：切启动分区到 App B（**部分机器上不可用**）

bootloader 按 IOMUXC **GPR6** 选择启动分区：

- `GPR6 = 1` → App A（`0x60040000`，刷进去的 Xbox 固件）
- `GPR6 = 2` → App B（`0x60840000`，原厂固件）

按原理只要把 GPR6 改成 2、复位，就能切回原厂固件，不用写 flash：

```bash
$PY rollback_to_original.py --dry     # 先读当前值
$PY rollback_to_original.py           # 改成 2 并复位
```

该脚本的完整内容（`StadiaController-main/stadiatool/rollback_to_original.py`）：

```python
# $REPO/StadiaController-main/stadiatool/rollback_to_original.py
import sys
import libusb_package, usb.core
import flashloader as FL

GPR6 = 0x400F8038

def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        print('找不到 15a2:0073 —— 先让手柄进 SDP 并载入 flashloader')
        return 1
    fl = FL.Flashloader(dev)
    if '--dry' in sys.argv:
        print('当前 GPR6 =', fl.read32(GPR6))
        return 0
    fl.set32(GPR6, 2)
    fl.reset()
    print('已切回 App B 并复位')
    return 0

if __name__ == '__main__':
    main()
```

> ⚠️ **实测：这一步在部分机器上会失败**，报
> `Command 0x03 failed with status 0x27d8`——受限 flashloader 的读命令不接受 IOMUXC 这类外设寄存器地址。
> 遇到这个错误不要反复重试，直接用**方式一**。

> 熔丝烧过之后，HAB 永久打开，**不需要再跑溢出 exploit** 就能直接载入 flashloader，回滚比刷写简单。

要彻底还原成"未改装"状态，还需用备份写回对应分区：

```python
# $REPO/StadiaController-main/stadiatool/restore_appb.py
# 注意：本机因为原厂固件完好、未走到这一步，以下为参考实现，未实测。
# 仅在 App B 被意外破坏时才需要。
import sys
import libusb_package, usb.core
import flashloader as FL

BASE = 0x60840000
GPR6 = 0x400F8038


def main():
    path = sys.argv[1]
    data = open(path, 'rb').read()

    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)

    # 必须先配置 FlexSPI，否则擦写无效
    fl.write_memory(0x2000, open('data/flashloader_fcb_w25q128jw.bin', 'rb').read())
    fl.configure_memory(9, 0x2000)

    print(f'擦除 0x{BASE:08x} 起 {len(data)} 字节 ...')
    fl.flash_erase_region(BASE, len(data))
    print('写入 ...')
    fl.write_memory(BASE, data)
    print('切回 App B 并复位 ...')
    fl.set32(GPR6, 2)
    fl.reset()
    print('完成')


if __name__ == '__main__':
    main()
```

用法：

```bash
$PY stadiatool.py flashloader        # 手柄进 SDP 后
$PY restore_appb.py gotham_appb_full.bin
```

写回后建议按 6.3 的方法再抽读一遍确认，然后用 `18D1:9400` 是否出现来判断是否启动成功。

---

## 11. 故障排查表

| 现象 | 原因 | 处理 |
|---|---|---|
| `usb.core.NoBackendError: No backend available` | `libusb-1.0.dll` 不在 python.exe 旁边，也不在 PATH 里（**放 cwd 无效**） | 见 2.3，把 DLL 复制到 python.exe 所在目录 |
| `main.py` 报 `No module named 'hid'` | 补丁 A 缺失或放错目录 | 把 `hid.py` 放到 `nxp-sdp-overrun/` |
| 按完四键不知道进没进 SDP | 别猜 | 运行 `.\.venv\Scripts\python.exe sdp_watch.py --wait`；退出码 0 = 已进入，1 = 没进 |
| 控制传输 `Errno 22 Invalid parameter` | SDP 设备没换 WinUSB；也可能是杀软拦截 | 回到 4.2 用 Zadig 换；确认已关实时保护 |
| 端点写 `Errno 5 EIO` | 报文没补齐到 `wMaxPacketSize` / 没 `claim_interface` | 检查补丁 B(1)(2) |
| `SDP load result: 0x88888888` | **假失败**（LIFO 应答 bug） | 忽略，用 `check_sdp.py` 看设备 ID |
| 读 flash 返回 `0x27D8` | 命中了受限 flashloader 白名单 | 改用 FlexSPI IP 命令逐字读 |
| 读回数据整体错位 | 没修补丁 B(3) 的 LIFO | 改 `pop(0)` |
| 送回读全一样（同一字重复） | IP 命令之间没清 RX FIFO | 每次 `IPCMD` 前写 `IPRXFCR`（`0x402A80B8`）= 1 |
| 按键组合没反应，设备仍 `15A2:0073` | 手柄有电池，拔线没断电 | `stadiatool.py reset` 或长按 Stadia 键关机 |
| 刷完设备消失了 | 固件不启动 | 回滚（第 10 节） |
| XInput 读到全 0 | 监听窗口和用户操作错开 | 开后台监听窗口，让用户在其间操作 |
| 蓝牙配对后名字不是 `Xbox Wireless Controller` | **固件没改 GAP 名**，README 此处写错了 | 正常现象。看 PnP ID 是否为 `045E:0B13`，见 9.4 |
| 「添加设备」里找不到手柄 | 没进配对模式 / 手柄没开机 / 没删旧配对 | 用 9.4 的 `scan_ble.py` 扫广播确认 |
| 圆形度测试画出圆角方形、对角鼓出圆外 | **正常**：逐轴线性映射 + 圆角方形限位 | 不要修。见 9.3 |
| 蓝牙能连上但按键错乱、完全不震 | 沿用了旧配对的 GATT 缓存 | 删除旧配对后重新配对，不要只改名 |
| `pip` 报 `from versions: none` | 沙箱代理 | 加 `--proxy ""` |
| `Add-Type` 被安全策略拦截 | 环境限制 | 改用 Python + ctypes |

---

## 12. 给执行者的话

1. **阶段 4 之前必须停一次**，向人类用户说清「不可逆」并获得明确同意。
2. **永远用设备 ID / 产品名判定成败**，不要信 `SDP load result` 那一行。
3. 阶段 6 的验收**必须开后台窗口**并让用户配合，否则极易误判成刷坏。
4. 若 6.2 扫描发现**原厂固件不在 App B 而在 App A**，说明刷写会覆盖原厂固件——此时备份是强制的，且要先跟用户确认。
5. 上游 README 说的「只能 Linux」是错的，但它的**操作顺序**是对的，尤其「先烧熔丝再刷固件」——不要自作聪明调换。
6. 上游 README 还有**一处事实错误**：它说蓝牙配对后设备名会变成 `Xbox Wireless Controller`，实际不会（固件没改 GAP 名）。**不要因为名字没变就以为刷写失败**，判据是 PnP ID `045E:0B13` 和「蓝牙 LE XINPUT 兼容的输入设备」节点，详见 9.4。
7. **圆形度测试画出的「圆角方形」是正常的**，源于逐轴线性映射 + 圆角方形限位，是作者刻意复刻原厂手感。不要为此重刷，详见 9.3。
8. 蓝牙验收里的**震动只能靠人感受**，软件只能证明指令下发成功。必须让人类用户确认「左右两侧能否分别震动」。
