# AGENT.md —— AI 刷机执行手册

> 你的任务：在 **Windows** 上把 Stadia 手柄刷成 Xbox 360 手柄，并使用去死区固件。
>
> 这份文件是给 AI 的状态机。人类小白请看 **`小白刷机指南.md`**。
> 原则：**一次只让人类做一个动作；每一步都用设备 ID 验证；不确定就停下来问。**

---

## 0. 三条硬规则

1. **不要凭打印文字判定成败。**
   - `SDP load result: 0x88888888` 是已知假失败。
   - 只看 `sdp_watch.py` 的设备状态：`1FC9:0135` / `15A2:0073` / `045E:028E` / `045E:0B13`。
2. **不可逆步骤必须单独拿到明确同意。**
   - 只有 `SP Blank` 才需要烧熔丝；`FR Blank` 说明已经烧过，直接跳过。
   - 烧熔丝前必须让人类输入明确的同意，不能默认继续。
3. **刷写过程中绝不让人类拔线、断电、睡眠。**
   - 尤其是 `Flashing...` 到 `Done!` 之间。

---

## 1. 开工前检查清单

按顺序确认，缺一项就停下来：

- [ ] Windows 10/11，Python 3.12 可用。
- [ ] 仓库根目录有 `.venv\Scripts\python.exe`；没有就让人类双击 `0-prepare.bat`。
- [ ] `.venv` 里能 `import usb, libusb_package, hid, keystone`。
- [ ] 人类已暂时关闭 Windows Defender 实时保护和第三方杀软。
- [ ] 手柄是 PVT 量产机：序列号前两位不是 `91`/`92`/`93`/`94`。
- [ ] 电量 > 30%，用能传数据的 USB-C 线，直插电脑本体。
- [ ] 人类知道：刷写只覆盖 App A，原厂固件在 App B 时可回滚。

环境命令：

```powershell
cd <仓库根目录>
.\.venv\Scripts\python.exe -c "import usb, libusb_package, hid, keystone; print('deps ok')"
```

如果失败：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --disable-pip-version-check --timeout 60 -r requirements.txt
Copy-Item -Force ".venv\Lib\site-packages\libusb_package\libusb-1.0.dll" ".venv\Scripts\"
```

> `libusb-1.0.dll` **必须放在 `python.exe` 旁边**（`.venv\Scripts\`）。放进当前目录无效，
> 会报 `NoBackendError`。`0-prepare.bat` 已自动完成这一步。

---

## 2. 状态机（先看这张表）

| `sdp_watch.py --once` 的状态 | 含义 | 下一步 |
|---|---|---|
| `none` | 没找到设备 | 让人类插数据线，别按按键 |
| `normal` | `18D1:9400`，正常模式 | 检查序列号 → 进 SDP |
| `sdp_unfused` | `1FC9:0135` + `SP Blank` | 停下来，走烧熔丝分支 |
| `sdp_fused` | `1FC9:0135` + `FR Blank` | 直接载入 flashloader |
| `sdp_unknown` | `1FC9:0135`，产品名没读到 | 按 FR 处理，但先确认能打开设备 |
| `flashloader` | `15A2:0073` | 直接扫描布局 |
| `xbox` | `045E:028E` | 已经刷好；要重刷就重新进 SDP |
| `xbox_bt` | `045E:0B13` | 蓝牙已连上，验收 |

> `sdp_watch.py` 在 venv 里会读 USB 产品字符串，能正确区分 SP/FR。
> 不要用 Windows 设备管理器里可能过期的缓存名做判断。

---

## 3. 逐步执行

### 3.1 确认手柄和序列号

```powershell
.\.venv\Scripts\python.exe sdp_watch.py --once
```

- `none`：让人类插线，重复一次。
- `normal`：继续读序列号：

  ```powershell
  cd StadiaController-main\stadiatool
  ..\..\.venv\Scripts\python.exe stadiatool.py info
  ```

  序列号前两位是 `91`–`94` → **停止，不要刷**。
- `sdp_*`：跳到 3.2。
- `xbox`：问人类是否要重刷；要重刷必须先拔线，按 3.2 重新进 SDP。

### 3.2 进 SDP：先看图，再按键

**不要只发文字。** 先把这两张图展示给人类：

- `img/sdp-menu-plug.png`：按住菜单键插线
- `img/sdp-keys-labeled.png`：松开菜单键，菜单 + 助理 + Y + A 同时按

能内联显示就内联；不能就运行：

```powershell
.\.venv\Scripts\python.exe sdp_watch.py --wait --open-images
```

脚本会弹图并轮询。让人类：

1. 按住菜单键（`···`）不松手，插 USB 线。
2. 松开菜单键，四键同时按一下。
3. 保持插线。

退出码 `0` = 已进入 SDP；`1` = 180 秒超时，让人类拔线重来，不要继续。

### 3.3 分支：SP 还是 FR

#### FR Blank（熔丝已烧）

```text
[OK] 已进入 SDP（熔丝已烧，可直接 flashloader）
```

直接跳到 3.4。**不要**再跑 `--permanent`。

#### SP Blank（熔丝未烧）

这是**不可逆**步骤。先向人类说明：

> 这一步会永久烧掉 FIELD_RETURN eFuse。烧完原厂固件仍可刷回，但 eFuse 不能恢复。
> 你确认要继续吗？

只有人类明确同意后，才让他自己做：

1. 用 Zadig 给 `1FC9:0135` 装 WinUSB（只认 `SP Blank RT Family` + VID/PID）。
2. 运行：

   ```powershell
   cd nxp-sdp-overrun
   ..\.venv\Scripts\python.exe main.py --permanent
   ```

3. 输入大写 `REOPEN`。
4. 设备复位后，重新按 3.2 进 SDP；这次应是 `FR Blank RT Family`。
5. 再回到 3.4。

> 如果 Zadig 这一步人类不熟，停下来让他找有经验的人操作。选错设备会破坏其他 USB 设备的驱动。

### 3.4 载入 flashloader（零损伤）

```powershell
cd StadiaController-main\stadiatool
..\..\.venv\Scripts\python.exe stadiatool.py flashloader
```

预期：

```text
Found: 1fc9:0135 (...)
flashloader image is 100672 bytes
SDP load result: 0x88888888
```

`0x88888888` **不是失败**。验证设备：

```powershell
cd <仓库根目录>
.\.venv\Scripts\python.exe sdp_watch.py --once
```

必须看到 `15A2:0073`。看不到就停下来，让人类拔线重进 SDP，不要刷。

### 3.5 扫描布局（不能跳过）

```powershell
cd StadiaController-main\stadiatool
..\..\.venv\Scripts\python.exe map_flash.py
```

看两个地址：

| 地址 | 含义 | 要求 |
|---|---|---|
| `0x040000` | App A | 会被覆盖；空或有旧固件都行 |
| `0x840000` | App B | **必须不是 `ffffffff ffffffff`** |

- App B 有内容：原厂固件在 B，可以刷 App A。
- **App B 是空的：立刻停止。** 说明原厂固件不在 B，刷写会覆盖唯一原厂固件；必须先做完整备份，交给人类决定。
- App A 如果有内容：提醒人类“会覆盖 App A 里的旧固件”，但原厂在 B，可回滚。

### 3.6 选择固件并刷入（需要人类确认）

`flash_wizard.py` 会先给固件菜单。默认是 **1（去死区 + 圆形外圈）**，不确定就选 1。

| 编号 | 固件 | 刷完设备状态 |
|---|---|---|
| 1 | 去死区 + 圆形外圈（推荐） | `045E:028E` Xbox |
| 2 | 去死区 + 保留原厂方形外圈 | `045E:028E` Xbox |
| 3 | Stadia 模式 + 去死区 + 1000Hz | `18D1:9400` Stadia |

> 3 **不是 Xbox 固件**（保持 Stadia 原厂协议），不要拿 `045E:028E` 去判断失败。
> 只有人类明确要求换固件时才改；否则默认 1。
>
> 菜单只暴露这 3 项，但**第 4、5 项固件仍在 `data/` 里**，作为备用/回滚：
>
> | 编号 | 固件 | 用途 |
> |---|---|---|
> | 4 | 上游原版 Xbox（有死区跳变） | 对照 / 排查 |
> | 5 | 官方原厂镜像 | 完全回滚 |
>
> 调用方式：`flash_wizard.py --firmware 4` / `--firmware 5`（或 `--firmware xbox-stock` / `official`）。

AI 可以跳过菜单：

```powershell
.\.venv\Scripts\python.exe flash_wizard.py --firmware 1
```

也可以直接跑 `stadiatool.py`。默认目标文件：

```text
StadiaController-main\stadiatool\data\bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

SHA-256：

```text
452fef2863979e7e4a68998feb2aa0c5b48b8fc023057764980fe3365602a29e
```

先让人类明确确认，再运行：

```powershell
cd StadiaController-main\stadiatool
..\..\.venv\Scripts\python.exe stadiatool.py flash_firmware data\bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin
```

预期：

```text
Flashing to Application A at 0x60040000...
Resetting device
Done!
```

然后验证：

```powershell
cd <仓库根目录>
.\.venv\Scripts\python.exe sdp_watch.py --once
```

必须看到 `045E:028E`。看不到：

1. 让人类拔线等 5 秒再插。
2. 换 USB 口/线。
3. 仍然不行就回滚，不要反复盲刷。

### 3.7 有线验收

**先看刷的是哪一项。** 选 1/2（Xbox）走 XInput；选 3（Stadia 模式）走 HID。

选 3（`18D1:9400`）时：

```powershell
.\.venv\Scripts\python.exe stadia_stick_check.py 15
```

让人类慢慢推摇杆。看最后的「最小非零」：≤ 3 就算去死区成功（原厂是 15，11.8%）。
设备 ID 是 `18D1:9400`，**不是 Xbox，不要拿 `045E:028E` 判失败**。

回报率（选 3 才有）：让人类按 `Guide + 方向上/下` 切档，震动一下表示档位变化，档位会记住。
实测当前频率：

```powershell
.\.venv\Scripts\python.exe stadia_rate_check.py 10
```

250 / 500 / 1000 Hz 应分别读到约 250 / 500 / 950 Hz。1000 Hz 只作用在有线，蓝牙维持原厂约 125 Hz。

选 1/2 时：

```powershell
.\.venv\Scripts\python.exe xinput_check.py
.\.venv\Scripts\python.exe xinput_poll.py 15
.\.venv\Scripts\python.exe vibration_check.py 10
```

让人类按 A/B/X/Y、LB/RB、LT/RT、推摇杆。至少确认：

- XInput 槽位 0 已连接。
- 按键/摇杆/扳机有变化。
- 震动四段（左、右、双、弱）人类能感觉到。

### 3.8 蓝牙验收

**选 3（Stadia 模式）时**：手柄**长按 `Stadia + Y`** 进配对模式（灯闪橙色），
设备名同样是 `StadiaCBGB-xxxx`。连上后：

```powershell
.\.venv\Scripts\python.exe stadia_stick_check.py 15
```

最小非零 ≤ 3 说明蓝牙这条链路也去死区了。这个固件同时修好了蓝牙震动。
震动验证：

```powershell
.\.venv\Scripts\python.exe stadia_vibration_check.py
```

能感觉到「左 → 右 → 双 → 弱」就说明修复生效；原厂蓝牙是完全不震的。

**选 1/2（Xbox）时**：

1. 拔 USB。
2. 让人类在 Windows 蓝牙设置里删除旧的 `StadiaCBGB-xxxx` 配对。
3. 手柄按住 Stadia + Y 约 2 秒，橙灯闪。
4. 配对，设备名可能仍是 `StadiaCBGB-xxxx`。
5. 运行：

   ```powershell
   .\.venv\Scripts\python.exe sdp_watch.py --once
   ```

看到 `045E:0B13` 即成功。蓝牙无线时耳机孔不会出声，这是固件限制。

---

## 4. 必须停下来问人的节点

- 序列号是 `91`–`94`。
- 需要烧熔丝（SP Blank）。
- Zadig 的 UAC 弹窗 / 选择设备。
- App B 是空的。
- 刷完不识别，准备重刷或回滚。
- 人类说“没震动 / 按键不对 / 耳机没声音”。

---

## 5. 绝对不要做

- 不要在 `Flashing...` 和 `Done!` 之间拔线/断电/睡眠。
- 不要在 App B 为空时刷写。
- 不要在没拿到明确同意时跑 `main.py --permanent`。
- 不要用 `SDP load result` 的打印文字判断成败。
- 不要让人类用蓝牙连接刷机。
- 不要把 `FR Blank` 当成失败；它只表示熔丝已烧。

---

## 6. AI 话术模板（照说即可）

**进 SDP 前：**

> 我先给你看两张按键图。第一步，按住菜单键不松手，把 USB 线插上；第二步，松开菜单键，同时按一下菜单键、助理键、A、Y。按完保持插线，不要拔。

**看到 SP Blank：**

> 你的手柄还没烧熔丝，需要做一次不可逆操作。烧完之后原厂固件仍可刷回，但 eFuse 不能恢复。你确认要继续吗？确认后我会给你 Zadig 和命令。

**看到 FR Blank：**

> 你的手柄之前已经烧过熔丝，这一步可以跳过，直接载入 flashloader。

**看到 `0x88888888`：**

> 这个数字是已知的假失败，不代表刷写失败。我们看设备 ID：现在是 `15A2:0073`，说明 flashloader 已经跑起来了。

**刷完：**

> 设备已经变成 `045E:028E`，Windows 认成 Xbox 360 手柄。接下来做有线按键和震动验收，然后再试蓝牙。

---

## 7. 文件地图

| 文件 | 用途 |
|---|---|
| `小白刷机指南.md` | 人类小白看的逐步图文教程 |
| `sdp_watch.py` | SDP/Flashloader/Xbox 状态检测与等待 |
| `flash_wizard.py` | 一键向导（选固件 + 调用现有工具，危险步骤会拦停） |
| `stadia_stick_check.py` | Stadia 模式（`18D1:9400`）下直接读 HID 摇杆，量化验证死区 |
| `requirements.txt` | pyusb / libusb-package / keystone-engine / hidapi |
| `0-prepare.bat` | 建 venv、装依赖、自检 |
| `1-check.bat` | 检测一次手柄状态 |
| `2-wait-sdp.bat` | 弹图并等待进入 SDP |
| `3-flash.bat` | 启动一键向导 |
| `StadiaController-main/stadiatool/` | flashloader / 刷写 / 布局扫描 |
| `nxp-sdp-overrun/` | 烧熔丝（仅 SP Blank 用） |
| `img/` | 按键示意图 |
