"""Stadia 模式下直接读 HID 摇杆字节，量化验证去死区效果。

Xbox 固件用 xinput_check.py；这个固件保持 Stadia 协议（18D1:9400），
Windows 不会给它开 XInput，所以直接从 HID 报文里取摇杆。

用法：
    .venv\\Scripts\\python.exe stadia_stick_check.py          # 读 15 秒
    .venv\\Scripts\\python.exe stadia_stick_check.py 30       # 自定义秒数

读的时候请慢慢把摇杆从中心推到边缘、再绕几圈，脚本会统计：
    - 最小非零幅值（去死区后应接近 1/127 ≈ 0.8%，原厂是 11.8%）
    - 满量程是否到 1.000
"""

import sys
import time

import hid

VID, PID = 0x18D1, 0x9400
REPORT_ID = 3
CENTER = 128


def open_gamepad():
    infos = hid.enumerate(VID, PID)
    if not infos:
        return None, []
    # 优先 Game Pad 集合（usage_page 1 / usage 5），否则退回第一个可打开的。
    infos.sort(key=lambda d: 0 if (d.get("usage_page") == 1 and d.get("usage") == 5) else 1)
    for info in infos:
        try:
            dev = hid.device()
            dev.open_path(info["path"])
            dev.set_nonblocking(1)
            return dev, infos
        except Exception:
            continue
    return None, infos


def stick_offset(data):
    """返回摇杆 4 字节的起始下标，认不出就返回 None。"""
    if len(data) >= 12 and data[0] == REPORT_ID:
        return 4
    if len(data) >= 11 and data[0] == REPORT_ID:
        return 4
    if len(data) >= 10:          # 某些后端会剥掉 report ID
        return 3
    return None


def main():
    seconds = 15.0
    if len(sys.argv) > 1:
        try:
            seconds = float(sys.argv[1])
        except ValueError:
            pass

    dev, infos = open_gamepad()
    if dev is None:
        print(f"没能打开 {VID:04x}:{PID:04x}。")
        if infos:
            print("枚举到的接口：")
            for d in infos:
                print(f"  usage_page=0x{d.get('usage_page', 0):04x} usage=0x{d.get('usage', 0):04x}")
        else:
            print("连枚举都没有：确认是 Stadia 模式（18D1:9400）、线能传数据。")
        return 1

    print(f"读 {seconds:.0f} 秒。请慢慢把左右摇杆从中心推到边缘，再绕几圈。")
    print("推的时候看 dx/dy 是否从 0 直接跳到 1 附近（而不是跳到 15）。")
    print()

    smallest = None       # 最小的非零幅值（整数计数）
    max_axis = 0          # 单轴最大绝对值
    last = None
    t0 = time.time()

    while time.time() - t0 < seconds:
        try:
            data = dev.read(64)
        except Exception:
            data = None
        if not data:
            time.sleep(0.005)
            continue

        off = stick_offset(data)
        if off is None or len(data) < off + 4:
            continue

        axes = [(data[off + i] or 1) - CENTER for i in range(4)]
        if axes == last:
            continue
        last = axes

        mags = [abs(v) for v in axes[:2]]  # 只看左摇杆做统计
        radius = max(mags) if mags else 0
        if radius:
            smallest = radius if smallest is None else min(smallest, radius)
            max_axis = max(max_axis, radius)

        print(f"  LX={axes[0]:+4d} LY={axes[1]:+4d} | RX={axes[2]:+4d} RY={axes[3]:+4d}", flush=True)

    try:
        dev.close()
    except Exception:
        pass

    print()
    print("=" * 56)
    if smallest is None:
        print("没读到摇杆变化。确认推的是摇杆，不是只按键。")
        return 1

    print(f"最小非零（单轴计数）: {smallest}  ->  {smallest / 127 * 100:.1f}% 满量程")
    print(f"单轴最大            : {max_axis}  ->  {max_axis / 127 * 100:.1f}% 满量程")
    print()
    if smallest <= 3:
        print("[OK] 死区已消除：一动就出数，没有 11.8% 的硬跳变。")
    elif smallest <= 8:
        print("[!] 像是还有一点死区（或推得不够轻）。再轻推一次试试。")
    else:
        print(f"[!] 最小非零 {smallest} 偏大，接近原厂的 15（11.8%）。")
        print("    如果刷的是选项 3，说明去死区没生效，把这份输出发给 AI。")
    if max_axis < 120:
        print(f"[!] 单轴最大只有 {max_axis}，没推到边缘；满量程应接近 127。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
