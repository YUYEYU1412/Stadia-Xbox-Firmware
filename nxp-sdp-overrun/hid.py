"""hidapi 兼容垫片：用 pyusb(libusb) 实现 nxp-sdp-overrun 所需的最小 API。

为什么要它：
  上游 main.py 通过 hidapi 的 dev.write(buf) 发送 2047 字节的 SDP 溢出报告。
  Windows 的 HID 类驱动会把 SET_REPORT 限制在描述符声明的 1025 字节，
  2047 字节发不出去；而本垫片绕开 hidusb，直接用 libusb 走 EP0 控制传输，
  WinUSB/libusbK 驱动下没有这个长度限制。

语义与上游一致：
  dev.write(buf)  ->  SET_REPORT(class, interface)，wValue = 0x200 | report_id，
                     数据为整个 buf（含首字节 report id），与 stadiatool 的
                     hid.py::write_report 完全相同的约定。
"""

import usb.core
import usb.util

# libusb-1.0.dll 由 pip 包 libusb 提供
try:
    import libusb_package

    _BACKEND = libusb_package.get_libusb1_backend()
except Exception:  # 没装 libusb 包时退回系统 PATH 里的 libusb-1.0.dll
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
            raise IOError(f"device {vid:04x}:{pid:04x} not found (没进 SDP 模式？或驱动未绑定 WinUSB)")

        try:
            dev.set_configuration()
        except usb.core.USBError:
            pass  # 已经配置过，忽略

        self._dev = dev

    def write(self, buf):
        buf = bytes(buf)
        try:
            self._dev.ctrl_transfer(
                _REQ_TYPE_SET_REPORT,
                _REQ_SET_REPORT,
                0x200 | buf[0],
                0,
                buf,
                timeout=5000,
            )
        except usb.core.USBTimeoutError:
            # 溢出成功后固件状态被改写，事务常常收不到完成中断，
            # 超时属预期现象，由调用方用产品字符串判定是否成功。
            pass
        except usb.core.USBError as e:
            # Pipe error 同样常见：shellcode 里 runBootloader() 会复位 USB。
            print(f'  (控制传输返回 {e}，对该攻击属正常现象)')
        return len(buf)

    def close(self):
        if self._dev is not None:
            usb.util.dispose_resources(self._dev)
            self._dev = None
