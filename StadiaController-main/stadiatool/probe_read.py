"""探测 flash 内容可用的读取方式与块大小。

flashloader 的 ReadMemory 只覆盖它认识的地址段；读 flash 内容需要先
用 ConfigureMemory 把 FlexSPI 配好，让 flash 映射到 0x60000000。
"""

import sys

import libusb_package
import usb.core

import flashloader as FL


def read32(fl, address):
    return fl.read32(address)


def writeFlashRegister(fl, reg, val, mask=False):
    if mask:
        cur = fl.read32(0x402A8000 + reg)
        val = cur | val
    fl.set32(0x402A8000 + reg, val)


def flashRead32(fl, offset, size):
    writeFlashRegister(fl, 0x80, 0x80000000, True)
    writeFlashRegister(fl, 0x14, 0x1e, True)
    writeFlashRegister(fl, 0xA0, offset)
    writeFlashRegister(fl, 0xB8, 1)
    writeFlashRegister(fl, 0xBC, 1)
    writeFlashRegister(fl, 0xA4, size & 0xffff)
    writeFlashRegister(fl, 0xB0, 1)
    return fl.read32(0x402A8100)


def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)

    print('MCU:', hex(read32(fl, 0x400D8260)))

    # 载入 get_vendor_id 配置块并读 flash 厂商 id
    fl.write_memory(0x2000, open('data/flashloader_fcb_get_vendor_id.bin', 'rb').read())
    fl.configure_memory(9, 0x2000)
    vid = flashRead32(fl, 0, 2)
    print('flash type:', hex(vid))

    # 按实际 flash 型号载入正式 FCB
    if vid == 0x17EF:
        fl.write_memory(0x2000, open('data/flashloader_fcb_w25q128jw.bin', 'rb').read())
    elif vid == 0x17C8:
        fl.set32(0x2000, 0xC0000206)
    else:
        print('未知 flash 型号，停止')
        return 1
    fl.configure_memory(9, 0x2000)
    print('FlexSPI 已配置')

    # 现在试 AHB 映射区读
    for size in (4, 64, 512, 1008, 1016, 2048):
        try:
            d = fl.read_memory(0x60040000, size)
            print(f'  AHB read {size:5d} -> OK len={len(d)} {bytes(d[:8]).hex()}')
        except Exception as e:
            print(f'  AHB read {size:5d} -> {str(e)[:70]}')

    # 备用方案：IP 命令逐字读
    print('  IP 命令读 flash 偏移 0:', hex(flashRead32(fl, 0, 4)))

    return 0


if __name__ == '__main__':
    sys.exit(main())
