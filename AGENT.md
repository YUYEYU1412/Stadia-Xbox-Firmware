# AGENT.md —— 给 AI 代理的执行入口

> 你的任务：在这台 **Windows** 机器上，把 Google Stadia 手柄刷成 **Xbox 360 手柄**，
> 并且使用**去死区固件**（消除中心死区导致的 11.8% 硬跳变）。
>
> 人类操作手册是 `Stadia手柄Windows刷写教程.md`（1200+ 行）。本文只讲**你必须先知道的那几件**，
> 然后你再去读手册对应章节。**不要跳过本文直接照手册从头做。**

---

## 0. 一句话路径

```
装 Python 与依赖（手册第 2 节，可跳过 2.3）
  → 手柄进 SDP + Zadig 换 WinUSB（第 4 节）
  → 发临时 payload + 载入 flashloader（第 5 节，零损伤）
  → 备份（第 6 节，可选但建议）
  → 【停下问人类】烧熔丝（第 7 节，不可逆）
  → 刷 data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin（第 8 节，就是默认那个）
  → 验收（第 9 节）
```

**⚠️ 跳过手册第 3 节。** 那节讲的是「如何给 Windows 打 4 个补丁」，**本仓库的补丁已经打好了**，
照着再改一遍会把代码改坏。第 3 节只用来看「改了哪 4 处、为什么」。

---

## 1. 开刷前必须先问人类的三件事

不要自作主张，逐条问清：

1. **手柄是 PVT 量产机吗？** 序列号前两位不能是 `91`/`92`/`93`/`94`。
   读到序列号（手册 1.2）再判断；不是就不要刷。
2. **接受"烧熔丝不可逆"吗？** 第 7 节会永久烧 `FIELD_RETURN` eFuse。烧完无法撤销，
   但原厂签名固件仍可刷回。**必须拿到明确同意才继续。**
3. **能配合按物理按键吗？** 进 SDP 模式要人类按住键插线。你做不到，必须请人类操作。

---

## 2. 三个最容易把事办砸的地方

### 2.1 手柄自带电池，拔 USB 线 ≠ 断电

flashloader 跑在 RAM 里，靠电池会一直活着。所以「拔线 → 重新按组合键」**无效**，
设备会一直停在 `15A2:0073`。正确做法：

```bash
python stadiatool.py reset      # 让它回到正常模式，再重新进 SDP
```

### 2.2 永远用「设备 ID」判定成败，不要读打印文字

`stadiatool.py flashloader` 会打印 `SDP load result: 0x88888888`。
**这是假失败**（上游应答队列用了 LIFO，取到的是上一次的残留应答；本仓库已改为 FIFO）。

判据只有这一张表：

| VID:PID | 产品名 | 含义 |
|---|---|---|
| `18D1:9400` | `Stadia Controller` | 正常模式 |
| `1FC9:0135` | `SP Blank RT Family` | SDP 模式（熔丝未烧） |
| `1FC9:0135` | **`FR Blank RT Family`** | SDP 模式，**熔丝已烧**（可直接载入 flashloader） |
| `15A2:0073` | `USB COMPOSITE DEVICE` | Flashloader 在跑 |
| `045E:028E` | — | **刷写成功** |

### 2.3 `libusb-1.0.dll` 放在当前目录里没用

Windows 的 DLL 搜索不查 cwd，会报 `usb.core.NoBackendError: No backend available`。
**必须放到 `python.exe` 同目录**：

```powershell
Copy-Item "<site-packages>\libusb_package\libusb-1.0.dll" "$env:LOCALAPPDATA\Programs\Python\Python312\"
```

本仓库的脚本都走 `libusb_package.get_libusb1_backend()`（绝对路径加载），只有 `stadiatool.py` 依赖这个位置。

---

## 3. 环境（Windows 专属坑）

**先判断环境来源，别急着自己装：**

| 你手上是什么 | 怎么装依赖 |
|---|---|
| **离线包**（有 `工具/` 目录和 `使用说明-先读我.md`） | 让人类双击 `工具\一键安装依赖.bat`，**不要 pip install**。它用 `--no-index --find-links=wheels` 装好全部依赖，并把 `libusb-1.0.dll` 放到 `python.exe` 旁边。Python 本体也在 `工具\python-3.12.10-amd64.exe` |
| 只有仓库（能联网） | 走下面这条命令 |

```bash
# 仅当没有离线包、且能联网时用；包名存在却报 "from versions: none" 是沙箱代理问题
python -m pip install --proxy "" --timeout 60 pyusb libusb-package keystone-engine hidapi
```

> **离线包里没有任何东西需要下载**：5 个固件镜像、两份 SDP payload、flashloader、
> Zadig、Python 安装包、16 个 wheels 全都在包内。装完直接刷即可。
> 只有「自己重新编译固件」才需要另装 `ziglang==0.15.2`。

- Python 用 3.12；`WindowsApps\python.exe` 是商店占位符，不能用。
- `1FC9:0135` 需要能被 libusb 直接打开，否则 2047 字节的溢出报文会以 `Errno 22` 失败。
  **先跑 `check_sdp.py`，看它最后一行怎么说**：

  | 产品名 | 含义 | 要做什么 |
  |---|---|---|
  | `SP Blank RT Family` | 熔丝**未**烧 | **必须**用 Zadig 换 WinUSB（会弹 UAC，交给人类点） |
  | `FR Blank RT Family` | 熔丝**已**烧 | libusb 通常能直接打开，**不用动 Zadig** |

  只有看到 `libusb 打不开` / `Errno 22` 时才需要上 Zadig。

  > ⚠️ **Zadig 的高危点**：它的下拉列表里是这台电脑上**所有** USB 设备，选错会把那个设备的驱动替换掉。
  > 必须先 `Options → List All Devices`，然后**只认名字 + VID `1FC9` + PID `0135`**，
  > 其他任何设备都不要碰。这一步最好让人类自己点。

- `15A2:0073` **不用**换驱动，留在 HID 即可。

---

## 3.5 没有网络时用离线包

如果这台机器上不了 GitHub，用 Release 里的 `Stadia-controller-offline-flash-pack-v1.0.0.zip`：
含 Python 安装包、Zadig、16 个离线 wheels、已打补丁的工具、5 个固件镜像和 4 份文档。
解压后先看 `使用说明-先读我.md`，双击 `工具\一键安装依赖.bat` 即可完成环境配置。

---

## 4. 要刷哪个文件

```
StadiaController-main/stadiatool/data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

这个文件名就是**默认**：去死区 + 圆形外圈。不用挑，直接刷它。

| 文件 | 用途 |
|---|---|
| `bruce_pvt_xbox…bin` | **默认**：去死区 + 圆形外圈 |
| `bruce_pvt_xbox_square…bin` | 去死区 + 保留原厂方形外圈（手感偏好不同才换） |
| `bruce_pvt_xbox_stock…bin` | 上游原版（有死区跳变），仅作对比/回滚 |
| `bruce_pvt_a_prod_signed.bin` | 官方原厂镜像，**回滚用** |

刷写命令（在第 8 节，手柄进 SDP 并载入 flashloader 之后）：

```bash
cd StadiaController-main/stadiatool
python stadiatool.py flashloader
python stadiatool.py flash_firmware data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

期望最后一行 `Done!`，随后设备应变成 `045E:028E`。

---

## 5. 怎么证明"死区真的没了"

刷完让人类摇杆，然后跑：

```bash
python verify_dz.py 20      # 会先等你摇起来，再采集 20 秒
```

> ⚠️ **有线、蓝牙必须各测一遍。** USB 与蓝牙是两段独立的轴编码（`stadia_xinput.c` 写 XUSB，
> `bruce_direct.c` 写 Series 报文）。只改前者会出现「有线好了、蓝牙还在跳」——
> 本仓库第一版就踩过这个坑。`verify_dz.py` 用 XInput 读，两种连接都能测。

| 指标 | 出厂固件 | 去死区版 |
|---|---|---|
| 最小非零幅值 | **3870（11.8%）** | **288（0.9%）** |
| 小于 3870 的样本 | 不可能出现 | 应有几十个以上 |
| 外圈各方向最大幅值之比 | 1.07 ~ 1.14 | **≈1.00**（圆形） |

**核心判据**：出厂固件物理上不可能输出小于 3870 的非零值。抓到就算成功。

> 注意：死区本身（15 个原始计数）**无法消除**，那是硬件采样层没有数据。
> 改造的是「跳变」和「形状」。详见 `摇杆死区改造.md`。

---

## 6. 失败了怎么办

| 现象 | 处理 |
|---|---|
| 刷完设备消失 / 不启动 | 回滚：进 SDP → flashloader → 刷 `bruce_pvt_a_prod_signed.bin`（第 10 节） |
| 想回到上游原版 | 同上，刷 `bruce_pvt_xbox_stock…bin` |
| 组合键没反应 | 手柄有电池，先 `stadiatool.py reset`（见 2.1） |
| 卡在某处 | 手册第 11 节有 16 条排查项 |

**熔丝烧过之后，HAB 永久打开**，以后进 SDP 不用再跑溢出脚本，直接 `flashloader` 即可——回滚比首次刷写简单。

---

## 7. 你可以自己判断的 / 必须问人的

**可以自己做**：读设备状态、跑脚本、比对哈希、构建固件、写文件。

**必须问人**：
- 同意烧熔丝（第 7 节）
- 按住按键插线进 SDP
- Zadig 的 UAC 弹窗
- 摇杆配合验收
- 震动是否真的有感（软件只能证明指令下发）

---

## 8. 想改固件本身

`src/` 是上游原始源码（可逐字节复现 `bruce_pvt_xbox_stock…bin`，即上游原版），
`src-dz-circle/` 与 `src-dz-square/` 只改 `stadia_xinput.c` 一个文件；前者构建出来的就是默认那个镜像。

```bash
pip install -r src-dz-circle/requirements.txt      # ziglang==0.15.2，版本必须锁死
cd src-dz-circle
python build.py ../StadiaController-main/stadiatool/data/bruce_pvt_a_prod_signed.bin out.bin
```

**payload 上限 2112 字节是硬约束**（flash 里那块零区实测 2113 字节）。
出厂 2092 B、本仓库变体 2084 B。加功能前先算体积，否则 `ASSERT` 会直接拦下——见 `摇杆死区改造.md` 第 5 节。
