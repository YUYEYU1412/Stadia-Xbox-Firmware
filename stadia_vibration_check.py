"""Stadia 模式下直接发 HID 输出报告触发震动（USB / 蓝牙通用）。

Xbox 固件用 vibration_check.py（走 XInput）；这个固件保持 Stadia 协议，
所以直接写 report ID 5，格式与固件里的 to_hid_rumble 一致：

    [5, L, L, R, R]   左右各 16 位小端，幅度 0..255（两个字节重复即可）

蓝牙震动修复改的是 GATT 输出特征 0x2A4D 的属性字节（0x0A -> 0x0E，
加上 Write Without Response），所以**只有蓝牙连接下这个测试才有意义**。

用法：
    .venv\\Scripts\\python.exe stadia_vibration_check.py
    .venv\\Scripts\\python.exe stadia_vibration_check.py --hold 5   # 每段时长（0.3 秒为单位）
"""

import sys
import time

import hid


def find_stadia():
    found = []
    for d in hid.enumerate():
        name = (d.get("product_string") or "")
        if d["vendor_id"] == 0x18D1 or "stadia" in name.lower():
            found.append(d)
    return found


def open_first(infos):
    for info in infos:
        try:
            dev = hid.device()
            dev.open_path(info["path"])
            return dev, info
        except Exception:
            continue
    return None, None


def rumble(dev, left, right):
    left = max(0, min(255, int(left)))
    right = max(0, min(255, int(right)))
    return dev.write([5, left, left, right, right])


def main():
    hold = 1.0
    if "--hold" in sys.argv:
        try:
            hold = float(sys.argv[sys.argv.index("--hold") + 1])
        except (IndexError, ValueError):
            pass

    infos = find_stadia()
    if not infos:
        print("没找到 Stadia 手柄。USB 或蓝牙先连上。")
        return 1

    print("候选设备：")
    for d in infos:
        print(f"  vid={d['vendor_id']:04x} pid={d['product_id']:04x} "
              f"if={d['interface_number']} name={d.get('product_string')!r}")

    dev, info = open_first(infos)
    if dev is None:
        print("都打不开。蓝牙下通常是 Windows 独占了这个 HID 设备。")
        return 1
    print(f"已打开 if={info['interface_number']} name={info.get('product_string')!r}")
    print()

    steps = [
        ("左马达 全速", 255, 0),
        ("右马达 全速", 0, 255),
        ("双马达 全速", 255, 255),
        ("弱震", 90, 90),
        ("停止", 0, 0),
    ]
    try:
        for label, left, right in steps:
            print(f"  {label:14s} L={left:3d} R={right:3d}")
            try:
                rumble(dev, left, right)
            except Exception as exc:
                print(f"    [!] 写入失败：{type(exc).__name__}: {exc}")
                print("    蓝牙下如果报错，说明 Write Without Response 没生效（或系统占用了设备）。")
                return 1
            time.sleep(hold)
        print()
        print("[OK] 五段已发完。手放在手柄上应该感觉到：左 → 右 → 双 → 轻 → 停。")
        print("     蓝牙下能震 = 这次修复生效（原厂蓝牙完全不震）。")
    finally:
        try:
            rumble(dev, 0, 0)
            dev.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
