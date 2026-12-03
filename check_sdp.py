"""探测 Stadia 手柄当前枚举状态（只读，不写任何东西）。

用法：
    python check_sdp.py
"""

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
        print("请确认线插好了、并且插在电脑本体的 USB 口上（不要经过扩展坞）。")
        return 1

    for key, devs in found.items():
        for dev in devs:
            vid, pid = key
            print(f"[{vid:04x}:{pid:04x}] {KNOWN[key]}")
            try:
                print(f"   产品名: {s(dev.product)}")
                print(f"   厂商名: {s(dev.manufacturer)}")
                print(f"   序列号: {s(dev.serial_number)}")
            except Exception as e:
                print(f"   描述符读取失败: {type(e).__name__}: {e}")

            try:
                cfg = dev.get_active_configuration()
                for itf in cfg:
                    eps = ", ".join(
                        f"0x{ep.bEndpointAddress:02x}({['CTRL','ISO','BULK','INTR'][ep.bmAttributes & 3]})"
                        for ep in itf
                    )
                    print(f"   接口 {itf.bInterfaceNumber}: class=0x{itf.bInterfaceClass:02x} 端点=[{eps}]")
            except Exception as e:
                print(f"   配置读取失败: {type(e).__name__}: {e}")

            try:
                dev.set_configuration()
                print("   >>> libusb 可以直接打开（不需要换驱动）")
            except Exception as e:
                print(f"   >>> libusb 打不开: {type(e).__name__}: {e}")
                print("       （SDP 设备通常需要先用 Zadig 绑 WinUSB）")
            print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
