"""摸清 flash 布局 + 测定 RFDR 多字节读取是否可行。"""

import sys

import libusb_package
import usb.core

import flashloader as FL
from probe_read import writeFlashRegister, flashRead32
from fast_read import setup_flash, FLSH_BASE, RFDR


def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)
    setup_flash(fl, 'data/flashloader_fcb_w25q128jw.bin')

    print('=== RFDR 多字节读取能力 ===')
    for size in (4, 8, 16, 128):
        try:
            d = fl.read_memory(RFDR, size)
            print(f'  read RFDR {size:3d} -> OK {bytes(d[:4]).hex()}')
        except Exception as e:
            print(f'  read RFDR {size:3d} -> {str(e)[:60]}')

    print('\n=== flash 布局扫描（每处取首 8 字节） ===')
    for off in (0x0, 0x1000, 0x2000, 0x40000, 0x80000, 0x100000,
                0x200000, 0x400000, 0x600000, 0x800000, 0x820000,
                0x840000, 0x860000, 0x880000):
        hi = flashRead32(fl, off, 4)
        lo = flashRead32(fl, off + 4, 4)
        mark = '' if (hi == 0xFFFFFFFF and lo == 0xFFFFFFFF) else '  <-- 有内容'
        print(f'  0x{off:06x}: {hi:08x} {lo:08x}{mark}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
