"""把引导槽切回原厂固件所在分区（App B），用于刷写失败后的回滚。

原理：bootloader 根据 IOMUXC GPR6 决定启动哪个分区。
    GPR6 = 1 -> App A (0x60040000)，刷写后的 Xbox 固件在这里
    GPR6 = 2 -> App B (0x60840000)，你这台的原厂 gotham 固件在这里（未被动过）

前提：flashloader 正在运行（设备枚举为 15a2:0073）。
  烧过 FIELD_RETURN 熔丝之后，HAB 永久打开，进 SDP 后直接
  `stadiatool.py flashloader` 就能载入，不需要再跑溢出 exploit。

用法：
    python rollback_to_original.py          # 只切换槽标志并复位
    python rollback_to_original.py --dry    # 只读当前状态，不写
"""

import sys

import libusb_package
import usb.core

import flashloader as FL

GPR4, GPR5, GPR6 = 0x400F8030, 0x400F8034, 0x400F8038


def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        print('找不到 15a2:0073 —— 请先让手柄进 SDP 模式并载入 flashloader')
        print('  python stadiatool.py flashloader')
        return 1

    fl = FL.Flashloader(dev)

    if '--dry' in sys.argv:
        print('当前引导槽 GPR6 =', fl.read32(GPR6))
        return 0

    print('把 GPR6 设为 2（启动 App B = 原厂固件）...')
    fl.set32(GPR6, 2)
    print('复位设备...')
    fl.reset()
    print('完成。手柄应重新枚举为 18d1:9400 并运行原厂固件。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
