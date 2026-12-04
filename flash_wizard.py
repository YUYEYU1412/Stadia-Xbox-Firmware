#!/usr/bin/env python3
"""Stadia 手柄刷 Xbox 固件 · 小白向导。

只做三件事：把现有工具按正确顺序串起来、在每一步用设备 ID 验证、在危险步骤停下来问你。
它不会自动烧熔丝：如果检测到 SP Blank（熔丝未烧），会停下来给你单独的操作步骤。

会先让你选固件（直接回车 = 默认去死区圆形版），再走刷写流程。

用法：
    双击 3-flash.bat
    或：.venv\\Scripts\\python.exe flash_wizard.py
    跳过菜单：.venv\\Scripts\\python.exe flash_wizard.py --firmware 1
    列出固件：.venv\\Scripts\\python.exe flash_wizard.py --list-firmware
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import sdp_watch as sw

ROOT = Path(__file__).resolve().parent
STADIA = ROOT / "StadiaController-main" / "stadiatool"
DATA = STADIA / "data"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
PY = str(VENV_PY) if VENV_PY.exists() else sys.executable


@dataclass(frozen=True)
class Firmware:
    key: str
    name: str
    filename: str
    sha256: str
    expected: frozenset[str]
    xbox: bool
    summary: str

    @property
    def path(self) -> Path:
        return DATA / self.filename


FIRMWARES: list[Firmware] = [
    Firmware(
        key="xbox-circle",
        name="去死区 + 圆形外圈",
        filename="bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin",
        sha256="452fef2863979e7e4a68998feb2aa0c5b48b8fc023057764980fe3365602a29e",
        expected=frozenset({"xbox"}),
        xbox=True,
        summary="推荐。有线和蓝牙共用同一条去死区曲线，外圈接近正圆。",
    ),
    Firmware(
        key="xbox-square",
        name="去死区 + 保留原厂方形外圈",
        filename="bruce_pvt_xbox_square.EXPERIMENTAL-INVALID-SIGNATURE.bin",
        sha256="e2e2405cc3818f244aad34b02e8ecb36b4d679268433765e02e4b1271ee0e9cf",
        expected=frozenset({"xbox"}),
        xbox=True,
        summary="去死区，但对角仍可到 1.41；喜欢原厂方形手感才选。",
    ),
    Firmware(
        key="stadia-dz",
        name="Stadia 模式 + 去死区 + 1000Hz",
        filename="bruce_pvt_stadia_vibration_fix.EXPERIMENTAL-INVALID-SIGNATURE.bin",
        sha256="4cc7010cb42c47c1ff4502fe57fabd7756ea74b79aac8cc0bc78a99c1559ab95",
        expected=frozenset({"normal"}),
        xbox=False,
        summary="不变 Xbox，保持 Stadia 原厂模式（18D1:9400）；有线 250/500/1000Hz 档位，"
                "有线和蓝牙都去死区，蓝牙震动也修好。",
    ),
]

# Not shown in the menu. Kept so a bad flash can be undone without hand-typing
# stadiatool commands: `--firmware official` / `--firmware xbox-stock`.
HIDDEN_FIRMWARES: list[Firmware] = [
    Firmware(
        key="xbox-stock",
        name="上游原版 Xbox 固件（有死区跳变）",
        filename="bruce_pvt_xbox_stock.EXPERIMENTAL-INVALID-SIGNATURE.bin",
        sha256="e2d681121fd9248c2c34e7948f93a96b48249fa1e744552a4885272a04a82c72",
        expected=frozenset({"xbox"}),
        xbox=True,
        summary="仅作对照/回滚；仍会有 11.8% 死区跳变。",
    ),
    Firmware(
        key="official",
        name="官方原厂镜像（回滚）",
        filename="bruce_pvt_a_prod_signed.bin",
        sha256="466ddd2dbcd8d1a66e2826f25849a6e5e45d9bb7e696e3fe0d500af56a5507a3",
        expected=frozenset({"normal"}),
        xbox=False,
        summary="恢复官方 Stadia 固件；刷完会回到 18D1:9400。",
    ),
]

ALL_FIRMWARES = FIRMWARES + HIDDEN_FIRMWARES
DEFAULT_FIRMWARE = FIRMWARES[0]
SDP_STATES = {"sdp_unfused", "sdp_fused", "sdp_unknown"}


def line() -> None:
    print("-" * 68)


def title(text: str) -> None:
    print()
    line()
    print(text)
    line()


def pause(text: str = "按回车继续...") -> None:
    try:
        input(text)
    except EOFError:
        pass


def ask_yes(text: str) -> bool:
    return input(text).strip().lower() in ("y", "yes", "是", "好", "刷")


def print_firmware_menu() -> None:
    print()
    print("可选固件：")
    for i, fw in enumerate(FIRMWARES, 1):
        mark = "（默认）" if fw is DEFAULT_FIRMWARE else ""
        print(f"  {i}) {fw.name}{mark}")
        print(f"     {fw.summary}")
        print(f"     文件：{fw.filename}")
    print()
    print("  第 4、5 项固件（上游原版 Xbox / 官方原厂回滚）也在包里，只是不在菜单显示；")
    print("  需要时用 --firmware 4 或 --firmware 5 调用，例如：")
    print("    flash_wizard.py --firmware 5")
    print()


def resolve_firmware(value: str) -> Firmware | None:
    value = value.strip()
    if value.isdigit():
        index = int(value) - 1
        if 0 <= index < len(ALL_FIRMWARES):
            return ALL_FIRMWARES[index]
        return None
    for fw in ALL_FIRMWARES:
        if fw.key == value:
            return fw
    return None


def choose_firmware(interactive: bool = True) -> Firmware | None:
    args = sys.argv[1:]
    if "--firmware" in args:
        index = args.index("--firmware")
        if index + 1 >= len(args):
            print("[!!] --firmware 后面要跟编号或名字，例如 --firmware 1。")
            return None
        fw = resolve_firmware(args[index + 1])
        if fw is None:
            print(f"[!!] 不认识的固件：{args[index + 1]}")
            print("     可选：" + "、".join(f"{i + 1}={fw.key}" for i, fw in enumerate(FIRMWARES)))
            return None
        return fw

    if not interactive:
        return DEFAULT_FIRMWARE

    print_firmware_menu()
    for _ in range(3):
        try:
            raw = input("请选择固件 [1-3，直接回车=1]: ")
        except EOFError:
            return DEFAULT_FIRMWARE
        fw = resolve_firmware(raw or "1")
        if fw is not None:
            return fw
        print("  输入 1-3，或直接回车用默认（4/5 是备用固件，也能输）。")
    print("[..] 没选对，先按默认 1 继续。")
    return DEFAULT_FIRMWARE


def run_stream(cmd: list[str], cwd: Path, timeout: float = 300.0) -> int:
    print("$ " + " ".join(str(x) for x in cmd))
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), timeout=timeout)
        return proc.returncode
    except subprocess.TimeoutExpired:
        print(f"[!!] 命令超过 {timeout:.0f} 秒没有结束。")
        return 124
    except Exception as exc:
        print(f"[!!] 命令启动失败: {type(exc).__name__}: {exc}")
        return 1


def run_capture(cmd: list[str], cwd: Path, timeout: float = 120.0) -> tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    print("$ " + " ".join(str(x) for x in cmd))
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            timeout=timeout,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except Exception as exc:
        return 1, f"{type(exc).__name__}: {exc}"


def wait_for(states: set[str], timeout: float, interval: float = 1.0,
             label: str = "") -> sw.Probe | None:
    deadline = time.time() + timeout
    start = time.time()
    last = None
    last_note = time.time()
    while time.time() < deadline:
        p = sw.probe()
        if p.state != last:
            sw.print_probe(p, show_hints=False)
            last = p.state
        if p.state in states:
            return p
        if label and time.time() - last_note >= 20:
            print(f"  [..] 还在等{label}... {time.time() - start:.0f}s / {timeout:.0f}s", flush=True)
            last_note = time.time()
        time.sleep(interval)
    return None


def show_diagrams() -> None:
    print()
    print("按键示意图：")
    print(f"  1) {ROOT / 'img' / 'sdp-menu-plug.png'}")
    print(f"  2) {ROOT / 'img' / 'sdp-keys-labeled.png'}")
    sw.open_images()


def preflight(fw: Firmware) -> bool:
    title("第 0 步：检查环境")
    if not VENV_PY.exists():
        print("[!!] 还没有准备环境。请先双击：0-prepare.bat")
        return False
    print(f"[i] 已选择固件：{fw.name}")
    if not fw.path.exists():
        print(f"[!!] 找不到固件：{fw.path}")
        return False
    digest = hashlib.sha256(fw.path.read_bytes()).hexdigest()
    if digest != fw.sha256:
        print("[!!] 固件哈希不对，文件可能损坏。请重新下载仓库。")
        print(f"     期望 {fw.sha256}")
        print(f"     实际 {digest}")
        return False
    try:
        import usb  # type: ignore
        import libusb_package  # type: ignore
    except Exception as exc:
        print(f"[!!] Python 依赖不完整：{exc}")
        print("     请先双击 0-prepare.bat。")
        return False
    print("[OK] 固件文件完整")
    print("[OK] 运行环境存在")
    print()
    print("[!] 刷写前请确认已关闭 Windows Defender 实时保护和第三方杀软。")
    print("    刷完再开回去。")
    print()
    return True


def handle_no_device() -> bool:
    title("没有找到手柄")
    print("请用能传数据的 USB-C 线，把手柄插到电脑本体的 USB 口，先不要按键。")
    print("我在等你插线，最多 60 秒...")
    p = wait_for({"normal", "sdp_unfused", "sdp_fused", "sdp_unknown", "flashloader", "xbox", "xbox_bt"},
                 60, label="手柄上线")
    if p is None:
        print("[!!] 还是没有设备。先换一根数据线 / 换一个 USB 口，再重新运行。")
        return False
    return True


def enter_sdp() -> bool:
    title("第 1 步：进入 SDP（脚本自动检测，不用按回车）")
    p = sw.probe()
    if p.state in SDP_STATES:
        print(f"[OK] 已经处于 SDP：{p.label}")
        return True
    if p.state == "flashloader":
        print("[OK] Flashloader 已经在运行，跳过进 SDP。")
        return True

    show_diagrams()
    print()
    if p.state in ("xbox", "xbox_bt"):
        print("[!] 当前是 Xbox 模式。手柄自带电池，直接拔插不会进 SDP。")
        print("    要先长按 Stadia 键约 3 秒关机（灯全灭），再做下面三步。")
    elif p.state == "none":
        print("[!] 还没检测到手柄，先把 USB 线插上。")
    print()
    print("请按顺序操作：")
    print("  1. 关机后，按住菜单键（···）不松手，把 USB 线插上。")
    print("  2. 松开菜单键，然后同时按一下：菜单键 + 助理键 + A + Y。")
    print("  3. 按完保持插线，不要拔。")
    print()
    print("我开始自动等待，最多 180 秒；一识别到 1FC9:0135 就自动继续。")
    print()
    p = wait_for(SDP_STATES, 180, label="进入 SDP")
    if p is None:
        print("[!!] 没等到 SDP。长按 Stadia 键关机，再按住菜单键插线重来一次。")
        return False
    print(f"[OK] 已进入 SDP：{p.label}")
    return True


def handle_unfused() -> bool:
    title("检测到 SP Blank：熔丝还没烧")
    print("这一步是**不可逆**的：会永久烧掉 FIELD_RETURN eFuse。")
    print("烧完之后，原厂签名固件仍然可以刷回，但 eFuse 本身不能恢复。")
    print()
    print("请让 AI 或你自己按下面顺序做，向导不会替你烧：")
    print("  1. 确认已关闭杀软。")
    print("  2. 用 Zadig 给 1FC9:0135 装 WinUSB（只认名字 + VID/PID）。")
    print("  3. 进入 nxp-sdp-overrun 目录：")
    print(f"       cd \"{ROOT / 'nxp-sdp-overrun'}\"")
    print(f"       \"{PY}\" main.py --permanent")
    print("  4. 看到提示后输入大写 REOPEN。")
    print("  5. 设备复位后，重新按住菜单键插线进 SDP；这次会显示 FR Blank。")
    print("  6. 再双击 3-flash.bat。")
    print()
    print("如果你不确定，先停下来问人，不要继续。")
    return False


def ensure_fused() -> bool:
    p = sw.probe()
    if p.state == "sdp_unfused":
        return handle_unfused()
    if p.state in ("sdp_fused", "sdp_unknown", "flashloader"):
        print(f"[OK] 熔丝状态：{p.label}")
        return True
    print(f"[!!] 当前不是可刷写的 SDP 状态：{p.label}")
    return False


def load_flashloader() -> bool:
    title("第 2 步：载入 flashloader（只进内存，不写 flash）")
    p = sw.probe()
    if p.state == "flashloader":
        print("[OK] Flashloader 已经在运行，跳过。")
        return True
    if p.state not in SDP_STATES:
        print(f"[!!] 当前状态不对：{p.label}")
        return False

    print("说明：这一步不写 flash、不烧熔丝。")
    print("看到 SDP load result: 0x88888888 不要慌，那是已知的假失败，以设备 ID 为准。")
    print()
    code = run_stream([PY, "stadiatool.py", "flashloader"], cwd=STADIA, timeout=120)
    if code != 0:
        print(f"[!!] flashloader 命令退出码 {code}。")
        return False
    p = wait_for({"flashloader"}, 15)
    if p is None:
        print("[!!] 没有看到 15A2:0073。拔线重进 SDP 后再试。")
        return False
    print("[OK] Flashloader 已运行：15A2:0073")
    return True


def check_layout() -> tuple[int, int] | None:
    title("第 3 步：确认原厂固件在 App B")
    code, out = run_capture([PY, "map_flash.py"], cwd=STADIA, timeout=120)
    print(out)
    if code != 0:
        print(f"[!!] 布局扫描失败，退出码 {code}。")
        return None

    values: dict[int, tuple[int, int]] = {}
    for m in re.finditer(r"0x([0-9a-fA-F]{6}):\s+([0-9a-fA-F]{8})\s+([0-9a-fA-F]{8})", out):
        values[int(m.group(1), 16)] = (int(m.group(2), 16), int(m.group(3), 16))

    app_a = values.get(0x040000)
    app_b = values.get(0x840000)
    if app_a is None or app_b is None:
        print("[!!] 没解析到 App A / App B。先不要刷，停下来检查。")
        return None

    print(f"App A (0x040000): {app_a[0]:08x} {app_a[1]:08x}")
    print(f"App B (0x840000): {app_b[0]:08x} {app_b[1]:08x}")
    if app_b == (0xFFFFFFFF, 0xFFFFFFFF):
        print("[!!] App B 是空的：原厂固件不在 App B，刷写会覆盖唯一原厂固件。")
        print("    这种情况必须先做完整备份，不能继续。")
        return None
    if app_a != (0xFFFFFFFF, 0xFFFFFFFF):
        print("[!] App A 里有旧固件，本次会覆盖它；原厂固件在 App B，可用于回滚。")
    else:
        print("[OK] App A 是空的，原厂固件在 App B。")
    return app_a


def flash_firmware(fw: Firmware) -> bool:
    title("第 4 步：刷入固件")
    print(f"目标固件：{fw.name}")
    print(f"文件：{fw.filename}")
    print("目标分区：App A（0x60040000），只覆盖 App A。")
    print("刷写过程中不要拔线、不要断电。")
    if not fw.xbox:
        print()
        print("[!] 注意：这不是 Xbox 固件，刷完后设备会回到 Stadia 模式（18D1:9400）。")
    print()
    if not ask_yes("确认开始刷入？输入 刷 继续，其他任意键退出: "):
        print("[..] 已取消。")
        return False

    code = run_stream(
        [PY, "stadiatool.py", "flash_firmware", str(fw.path)],
        cwd=STADIA,
        timeout=300,
    )
    if code != 0:
        print(f"[!!] 刷写命令退出码 {code}。不要拔线，先检查设备状态。")
        return False

    print()
    print("等待设备重新枚举...")
    p = wait_for(set(fw.expected), 40)
    if p is None:
        expected = "045E:028E" if fw.xbox else "18D1:9400"
        print(f"[!!] 没看到 {expected}。先拔线等 5 秒再插，运行 1-check.bat。")
        return False
    if fw.xbox:
        print("[OK] 刷写成功：045E:028E Xbox 360 手柄")
    else:
        print("[OK] 刷写成功：18D1:9400 Stadia 正常模式")
    return True


def verify(fw: Firmware) -> None:
    if not fw.xbox:
        title("第 5 步：有线验收（Stadia 模式）")
        print("设备应显示 18D1:9400（不是 Xbox，这是正常的）。")
        print("下面直接读 HID 摇杆，量化验证死区是否消除。")
        pause("准备好后按回车，然后慢慢推摇杆...")
        run_stream([PY, "stadia_stick_check.py", "15"], cwd=ROOT, timeout=40)
        print()
        print("看最后的「最小非零」：≤ 3 就算去死区成功（原厂是 15，即 11.8%）。")
        print()
        print("回报率：按 Guide + 方向上/下 切换 250 / 500 / 1000 Hz（震动一下提示档位，")
        print("档位会记住），然后用下面这条实测当前频率：")
        print(f'  "{PY}" stadia_rate_check.py 10')
        print(f"要回 Xbox 模式，重新运行向导选 1；要完全回原厂，用 --firmware official。")
        return
    title("第 5 步：有线验收")
    print("下面会打开 XInput 读一次。按几个键、推摇杆、扣扳机，确认有反应。")
    pause("准备好后按回车...")
    run_stream([PY, "xinput_check.py"], cwd=ROOT, timeout=30)
    print()
    print("如果按键有反应，有线部分就完成了。")
    print("再跑 10 秒输入监听（可选）：")
    print(f"  \"{PY}\" xinput_poll.py 10")
    print("再跑震动测试（可选）：")
    print(f"  \"{PY}\" vibration_check.py 10")


def bluetooth_steps(fw: Firmware) -> None:
    if not fw.xbox:
        title("第 6 步：蓝牙（Stadia 模式，可选）")
        print("1. 拔掉 USB 线。")
        print("2. 手柄长按 Stadia + Y 约 2 秒，状态灯闪橙色。")
        print("3. Windows 设置 → 蓝牙和设备 → 添加设备，选 StadiaCBGB-xxxx。")
        print("4. 连上后运行摇杆和震动验证：")
        print(f'     "{PY}" stadia_stick_check.py 15')
        print(f'     "{PY}" stadia_vibration_check.py')
        print("   摇杆：最小非零 ≤ 3 说明蓝牙这条链路也去死区了。")
        print("   震动：能感觉到「左 → 右 → 双 → 弱」就说明蓝牙震动修复生效（原厂完全不震）。")
        print()
        print("注意：蓝牙下设备名仍是 StadiaCBGB-xxxx（固件没改 GAP 名），这是正常的。")
        print("蓝牙节奏维持原厂约 125 Hz；1000 Hz 档位只作用在有线上。")
        return
    title("第 6 步：蓝牙（可选）")
    print("1. 拔掉 USB 线。")
    print("2. Windows 设置 → 蓝牙和设备，删除旧的 StadiaCBGB-xxxx 配对。")
    print("3. 手柄按住 Stadia + Y 约 2 秒，状态灯闪橙色。")
    print("4. 在 Windows 里添加设备，选择 StadiaCBGB-xxxx。")
    print("5. 连上后运行：")
    print(f"     \"{PY}\" sdp_watch.py --once")
    print("   看到 045E:0B13 就是蓝牙 Xbox 无线控制器。")
    print()
    print("注意：蓝牙模式下耳机孔不会出声，这是固件限制。")


def main() -> int:
    print()
    print("Stadia 手柄刷 Xbox 固件 · 小白向导")
    print("每一步都会用设备 ID 验证；不确定就停下来。")

    args = sys.argv[1:]
    if "--list-firmware" in args:
        print_firmware_menu()
        return 0

    fw = choose_firmware(interactive="--check" not in args)
    if fw is None:
        return 1

    if "--check" in args:
        if not preflight(fw):
            return 1
        sw.print_probe(sw.probe())
        return 0

    if not preflight(fw):
        return 1

    p = sw.probe()
    if p.state == "none":
        if not handle_no_device():
            return 1

    if not enter_sdp():
        return 1
    if not ensure_fused():
        return 1
    if not load_flashloader():
        return 1
    if check_layout() is None:
        return 1
    if not flash_firmware(fw):
        return 1

    verify(fw)
    bluetooth_steps(fw)
    print()
    print("全部完成。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\n[..] 已取消，没有继续写 flash。")
        raise SystemExit(130)
