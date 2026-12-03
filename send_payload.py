"""把预生成的 SDP 溢出 payload 发到手柄（只读 payload 文件，不含生成逻辑）。

用法：
    python send_payload.py <payload.bin>

发送后重新枚举设备，报告产品名字符串（用于判断设备当前状态）。
"""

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
        return "设备不在 1fc9:0135（可能已复位成别的 ID，或被系统摘除）"
    try:
        return f"产品名={dev.product!r}"
    except Exception as e:
        return f"设备在，但读不到产品名（{type(e).__name__}）"


def main():
    path = sys.argv[1]
    payload = open(path, "rb").read()
    print(f"payload: {path} ({len(payload)} 字节)")

    dev = find_sdp()
    if dev is None:
        print("找不到 1fc9:0135，先确认还在 SDP 模式")
        return 1

    try:
        dev.set_configuration()
    except usb.core.USBError as e:
        print(f"set_configuration 失败（不影响，继续）: {e}")

    print("发送中 ...")
    err = None
    try:
        dev.ctrl_transfer(0x21, 0x09, 0x200 | payload[0], 0, payload, timeout=5000)
        print("控制传输：正常返回")
    except usb.core.USBError as e:
        err = e
        print(f"控制传输：{type(e).__name__}: {e}")
        print("  （溢出成功后事务常常收不到完成中断，超时/管道错误属预期）")

    time.sleep(2.0)

    try:
        usb.util_dispose = None
    except Exception:
        pass

    print("复位后状态:", describe())

    if err is not None and "timeout" not in str(err).lower():
        print("\n注意：报错不是超时。若下一步 flashloader 报告 SDP load result 非 0，")
        print("      说明 payload 没送进去（长度被驱动截断），需要换驱动方案。")
        return 2

    return 0


if __name__ == "__main__":
    sys.exit(main())
