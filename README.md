# Stadia 手柄：刷成 Xbox 手柄（Windows + 去死区）

给 Google Stadia 手柄换一套自编固件，让 Windows 直接把它当 Xbox 手柄用，同时修掉原厂的问题。

**去死区已经把有线和蓝牙都覆盖了**——两条链路现在共用同一条摇杆曲线，
都不再有「中心 12% 纹丝不动、一动直接跳到 11.8%」的毛病。

> ## 🐣 小白从这里开始
>
> 不想看命令，直接看 **[小白刷机指南.md](小白刷机指南.md)**，按顺序双击四个文件：
>
> ```text
> 0-prepare.bat  →  1-check.bat  →  2-wait-sdp.bat  →  3-flash.bat
> ```
>
> `2-wait-sdp.bat` 会弹出按键示意图；`3-flash.bat` 会先让你选固件（直接回车 = 默认去死区圆形版），
> 再一步一步问你要不要继续，刷写前会停下来让你输入「刷」确认。
> 全程只有烧熔丝一步不可逆，向导会单独拦停。

> **本仓库是 [上游](https://github.com/TommyLiu06/Stadia-Xbox-Firmware) 的 fork，多做了两件事**
>
> | 增补 | 说明 | 文档 |
> |---|---|---|
> | **Windows 原生刷写** | 上游写明「只能在 Linux 上运行」。这里补齐了 Windows 必需的 4 处代码补丁和一次驱动替换（Zadig → WinUSB），每个坑都记了现象和处理 | [Windows 刷写指南](Stadia手柄Windows刷写教程.md) |
> | **摇杆去死区** | 消除「中心 12% 纹丝不动、一动直接跳到 11.8%」，**有线和蓝牙共用同一条曲线**。默认圆形包络，也可选方形。实机：最小非零幅值 `3870 → 288`，外圈 16 扇区 `1.07~1.14 → 1.002` | [摇杆死区改造](摇杆死区改造.md) |
>
> **刷哪个文件**：`data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin` 就是默认（去死区 + 圆形包络），不用挑。
> `bruce_pvt_xbox_stock.bin` 和 `src/` 保留的是上游原版，只用于对照和回滚。来源与许可见 [NOTICE.md](NOTICE.md)。

> ## 🤖 让 AI 帮你刷
>
> 把本仓库丢给任意 AI 代理，让它先读 **[AGENT.md](AGENT.md)**——那是给代理准备的状态机执行手册，
> 含开工检查清单、SP/FR 分支、每一步的设备 ID 判据、以及必须停下来问人的节点。
> 人类小白从 **[小白刷机指南.md](小白刷机指南.md)** 开始；想直接动手就双击 `0-prepare.bat`。
> 需要看完整技术细节时，再翻 [Stadia手柄Windows刷写教程.md](Stadia手柄Windows刷写教程.md)。

> ## ⚠️ 刷写前先关杀毒软件
>
> 开始前请**暂时关闭 Windows Defender 实时保护和第三方杀毒软件**。
> Zadig 换 WinUSB、libusb 打开 `1FC9:0135`、写 flashloader 都可能被拦截，
> 表现为 `Errno 22`、设备突然消失或 payload 发不出去。刷完再开回去。

> ## 🖼️ 进 SDP：看图 + 自动检测
>
> 文字看不懂就直接看这两张图：
>
> ![按住菜单键的同时插线](img/sdp-menu-plug.png)
>
> ![四个键的位置：菜单 + 助理 + Y + A](img/sdp-keys-labeled.png)
>
> Windows 下推荐让脚本弹图并自动等 SDP：
>
> ```powershell
> .\.venv\Scripts\python.exe sdp_watch.py --wait --open-images
> ```
>
> 退出码 `0` = 已进入 SDP；`1` = 超时没进。加 `--json` 给 AI / 脚本读。

## 特性

| 特性 | 说明 |
|---|---|
| **Xbox 兼容** | 有线走 XUSB（`045E:028E`），蓝牙走 Xbox Series HID。Windows 自带驱动直接认，无需第三方驱动或 Steam Input。按键、摇杆、扳机、双马达沿用原厂采样。 |
| **蓝牙震动修复** | 原厂固件蓝牙下完全无震动（Windows / Android / iOS 都一样）。修复后无线震动恢复，与有线一致。 |
| **1000Hz 回报率** | 有线可切 250 / 500 / 1000 Hz，`Stadia + 方向键上/下` 切换，震动强弱提示档位，关机后保留。 |

前提：PVT 量产机，序列号非 `91`–`94` 开头。刷写会永久烧掉签名熔丝，不可逆；原厂固件可随时刷回。

仓库里另带一个**保持 Stadia 原厂模式**的固件：`StadiaController-main/stadiatool/data/bruce_pvt_stadia_vibration_fix.EXPERIMENTAL-INVALID-SIGNATURE.bin`。设备仍枚举为 `18D1:9400`，有线支持 **250 / 500 / 1000 Hz** 三档（`Guide + 方向上/下` 切换并记住），有线和蓝牙的摇杆都去掉 11.8% 死区跳变，蓝牙震动也一并修好。在向导里选 **3**。

> 这一项的实现参考并采用了 **[rinkehorb/stadia-rate-firmware](https://github.com/rinkehorb/stadia-rate-firmware)**（MIT）的高回报率与摇杆补丁源码，`src-stadia-dz/` 保留其原始许可；详见 `NOTICE.md`。

## 原理

### 1. 原厂蓝牙为什么不震动

震动通路本身没问题——有线和蓝牙最终都调用同一个马达处理函数。问题在固件公布的特征属性：震动输出特征（UUID `0x2A4D`，报告 ID 5）的属性字节是 `0x0A`，即「可读 + 可带响应写入」，缺 **Write Without Response**（`0x04`）。Windows 蓝牙下 `hid_write()` 走的正是无响应写入，报告在主机侧被退回，马达不响。

修复只改一个字节：`0xCB28C` 由 `0x0A` 改为 `0x0E`。不改指令、不重编译，原注册代码读到该字节就会多声明一个属性位。

### 2. 自定义固件怎么刷进去

芯片是 i.MX RT1060，HAB 安全启动只接受 RSA-4096 签名镜像，自编固件写进去也起不来，要先过两关。

**解除签名校验。** SDP 串行下载模式在 HAB 关闭时仍可用，其 USB HID 回调按 `+3` 偏移写报告缓冲区，溢出的 3 字节正好覆盖相邻的 SDP 设备结构指针。借此可在 BootROM 退出前执行未签名代码；永久模式直接烧 `FIELD_RETURN` eFuse，芯片进入 field return 状态，可启动任意未签名镜像。

**写入 Flash。** 用官方 `restricted_ivt_flashloader.bin` 进入 Flashloader，回读 MCU 与 Flash 型号（`17c8` Giga / `17ef` Winbond）选对应 FlexSPI 配置，按 16 KB 扇区擦除后写入 Application A（`0x60040000`），复位启动。

### 3. Xbox 与 1000Hz 怎么实现

不重写整机固件。采样、摇杆校准、马达驱动全部保留，只换对外协议层。

- **USB**：公布 Xbox 360 标识，仍用原端点 `0x83` / `0x03`，把 11 字节 HID 报告编码为 20 字节 XUSB 报告；震动命令回译为报告 ID 5。
- **蓝牙**：换 Xbox Series 的 283 字节 Report Map 与 PnP ID，输入 16 字节、输出 8 字节，同样回译给原厂马达函数。
- **1000Hz**：硬件本身就支持。原厂只是把输入端点 `bInterval` 设为 6（高速 USB 下 4 ms，即 250 Hz）。把 `bInterval` 调小、同时把输入采样周期改为 2 ms 或 1 ms，两者对齐即可。

---

# 操作

> **这一节是上游原文的 Linux 流程，只作参考。**
> Windows 用户请直接用上面的四个 `.bat`（见 [小白刷机指南.md](小白刷机指南.md)），
> 或让 AI 按 [AGENT.md](AGENT.md) 执行；**不需要 `sudo`、不需要 `apt`、不需要 `lsusb`。**
> 下面 Linux 命令里的判据（例如 `SDP load result` 的具体值）以 Windows 向导的实测说明为准。

环境：Linux，命令按 Ubuntu/Debian 写，其他发行版换包管理器。

## 1. 安装依赖

```bash
sudo apt install -y python3 python3-venv python3-pip build-essential pkg-config libudev-dev libusb-1.0-0
```

两个工具各建虚拟环境。

**签名绕过工具**

```bash
cd nxp-sdp-overrun
python3 -m venv .venv
.venv/bin/pip install hidapi keystone-engine
```

装了 `uv` 可跳过这三步，后面用 `sudo uv run main.py --permanent`。

**刷写工具**

```bash
cd ../StadiaController-main/stadiatool
python3 -m venv .venv
.venv/bin/pip install pyusb
```

`pyusb` 依赖系统的 `libusb-1.0.so.0`，上面已装。

## 2. 权限

访问 USB 设备要 root，后面命令统一加 `sudo`。

`nxp-sdp-overrun` 通过 hidraw 打开设备，`stadiatool` 通过 pyusb 做控制传输和端点读写，都需要写 `/dev` 下的设备节点。

`sudo` 会清掉环境变量，**不要写 `sudo python`**（会用系统 python，找不到刚装的依赖），要直接调用虚拟环境解释器：

```bash
sudo .venv/bin/python xxx.py
```

嫌麻烦可以自己配 udev 规则放开这几个 VID 的权限；不配也能走完全程。

## 3. 确认手柄状态（可选）

正常插线、不按键，手柄枚举为 `18d1:9400`：

```bash
cd StadiaController-main/stadiatool
sudo .venv/bin/python stadiatool.py info
```

输出序列号、DVT/PVT 判定、固件版本和电量。序列号 `91`–`94` 开头的话到此为止。

## 4. 进入 SDP 模式

分两步，顺序不能颠倒。

**第一步：按住菜单键不放，同时把 USB 线插上。**

![按住菜单键的同时插线](img/sdp-menu-plug.png)

**第二步：松开菜单键，把下面四个键同时按一下。**

菜单键（`···`，靠近十字键的椭圆键）、助理键（圆形，四色点）、`A`、`Y`。

![四个键在手柄上的位置](img/sdp-keys-on-controller.png)

此时已进入 SDP 模式。**Windows 用户不用 `lsusb`**：在仓库根目录运行
`.\.venv\Scripts\python.exe sdp_watch.py --wait`，看到 `[OK] 已进入 SDP...` 即可；加 `--open-images` 会先把上面两张图弹出来。

Linux 下确认：

```bash
lsusb | grep 1fc9
```

看到 `1fc9:0135` 就对了，`lsusb` 显示 `NXP Semiconductors SP Blank RT Family`：

```
Bus 003 Device 008: ID 1fc9:0135 NXP Semiconductors SP Blank RT Family
```

SDP 模式保持到断电，中途拔线重插不用重按。

## 5. 永久解开签名校验

```bash
cd ../nxp-sdp-overrun
sudo .venv/bin/python main.py --permanent
```

程序打印 `THIS ACTION IS IRREVERSIBLE...`，输入大写 `REOPEN` 回车。

成功输出：

```
Writing payload...
Exploit written. "FR Blank RT Family" USB product string means success.
```

确认产品名已变：

```bash
lsusb -v -d 1fc9:0135 2>/dev/null | grep -i -E 'iProduct|FR Blank'
```

`SP Blank` → `FR Blank` 即成功，芯片进入 field return 状态。

**不可逆。** eFuse 烧掉无法恢复，但原厂签名镜像照常启动，随时可刷回官方固件。

## 6. 刷入 Xbox 固件

**不要拔线、不要断电**，在同一 SDP 会话继续。

```bash
cd ../StadiaController-main/stadiatool

# 送 flashloader 进芯片，手柄重新枚举为 15a2:0073
sudo .venv/bin/python stadiatool.py flashloader

# 擦除并写入固件
sudo .venv/bin/python stadiatool.py flash_firmware data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

`flashloader` 成功标志：

```
flashloader image is 100672 bytes
SDP load result: 0x00000000
```

> **`SDP load result` 的值不能当作成败判据。** 在 Windows/WinUSB 下实测常返回 `0x88888888`，
> 这是已知的「假失败」，固件其实已经写入内存。**以设备 ID 为准**：设备重新枚举成 `15A2:0073`
> 就说明 flashloader 已经在跑；仍是 `1FC9:0135` 才是真的失败。

`flash_firmware` 完整输出：

```
Detecting MCU type...
MCU: 6c0000 (106XA0)
Detecting Flash type...
Flash: 17ef (Winbond-16m)
Setting up flash
Clearing GPR flags
Flashing to Application A at 0x60040000...
Resetting device
Done!
```

Flash 为 `17c8`（Giga）或 `17ef`（Winbond）都正常，工具自动选 FCB 配置。

完成后手柄自动复位。拔线重插。

## 7. 验证

**有线**

```bash
lsusb | grep 045e
```

应显示 `045e:028e Microsoft Corp. Xbox 360 Controller`。固件面向 Windows XInput，最终验收在 Windows：设备管理器出现「Xbox 360 控制器」，`joy.cpl` 中按键与双马达正常，游戏无需 Steam Input 即可识别。

**蓝牙**

必须先删除旧配对，否则沿用缓存的 Stadia 配置：

1. 系统蓝牙设置中删除 `Stadia Controller`
2. 手柄长按 `Stadia + Y` 进配对模式，重新配对
3. 配对后设备名**仍是 `StadiaCBGB-xxxx`**（固件只换了 Report Map 和 PnP ID，没改 GAP 名称）

不删旧配对的表现：能连上但按键错乱、震动失效。

## 8. 日常使用

| 组合键 | 作用 |
|---|---|
| `Stadia + 方向键上/下` | USB 回报率 250 / 500 / 1000 Hz，震动强弱提示 |

档位写入设置区，关机后保留。

## 9. 回滚

流程同上，只换文件名：

```bash
sudo .venv/bin/python stadiatool.py flash_firmware data/bruce_pvt_a_prod_signed.bin
```

eFuse 已烧也不影响启动。

---

## 出问题怎么办

| 现象 | 处理 |
|---|---|
| 找不到 `1fc9:0135` | 菜单键没按住就插线、四键没同时按、或线只能充电；拔线从头重来 |
| `PermissionError` / `open failed` | 忘了加 sudo |
| 加了 sudo 报 `ModuleNotFoundError` | 写成了 `sudo python`，改为 `sudo .venv/bin/python` |
| `Device not in OEM mode` | 手柄处于 SDP 模式，先断电回正常模式 |
| `Not in SDP mode` | 上一步解锁后设备已复位，重新按四键进 SDP |
| `Not in flashloader` | 漏了 `flashloader` 步骤，或中途设备重置 |
| 刷完不识别 | 拔线等 5 秒再插；换 USB 口和线；确认刷的是 `bruce_pvt_xbox` |
| 蓝牙连上没反应 | 删旧配对重新配对 |

## 相关文件

| 路径 | 说明 |
|---|---|
| `src/` | 固件可编译源码，见 `src/README.md` |
| `小白刷机指南.md` | 给第一次刷机的人看的图文步骤，按顺序双击 bat 即可 |
| `sdp_watch.py` | SDP 状态检测 / 等待脚本：`--wait` 轮询、`--open-images` 弹按键图、`--json` 机器可读 |
| `flash_wizard.py` | 一键向导：选固件 → 检测 → 进 SDP → flashloader → 查 App B → 确认 → 刷写 → 验收 |
| `stadia_stick_check.py` | Stadia 模式（`18D1:9400`）下读 HID 摇杆，量化验证死区是否消除 |
| `stadia_rate_check.py` | 实测有线/蓝牙真实回报率与间隔分布（验证 250/500/1000 Hz 档位） |
| `src-stadia-dz/` | 第 3 项固件源码（1000 Hz + 去死区），来自 rinkehorb/stadia-rate-firmware（MIT） |
| `requirements.txt` | pyusb / libusb-package / keystone-engine / hidapi |
| `0-prepare.bat` | 建 venv、装依赖、自检 |
| `1-check.bat` | 检测一次手柄状态 |
| `2-wait-sdp.bat` | 弹图并等待进入 SDP |
| `3-flash.bat` | 启动一键向导 |
| `img/` | 教程配图与视频封面 |
| `nxp-sdp-overrun/` | HAB 绕过工具（SDP 缓冲区溢出） |
| `StadiaController-main/stadiatool/` | 刷写工具，`data/` 为固件与 flashloader |
