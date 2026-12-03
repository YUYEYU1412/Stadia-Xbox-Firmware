"""校验备份文件结构，并与设备实际内容抽样比对。"""

import struct
import sys

import usb.core
import libusb_package

import flashloader as FL
from flash_read import init_flexspi
from probe_read import flashRead32

PATH = r'D:\WorkBuddy\spaces\2026_12_03_11-51-02\backup\gotham_appb_原始备份.bin'
BASE = 0x840000


def check_structure(d):
    print('文件大小:', len(d), '字节')
    sp, reset = struct.unpack('<II', d[0:8])
    ok_reset = 0x60840000 <= reset < 0x61000000
    print(f'向量表: SP=0x{sp:08x}  Reset=0x{reset:08x}  '
          f'{"OK (落在 App B 区间)" if ok_reset else "异常：不在 App B 区间"}')

    h, unk, sz = struct.unpack('<III', d[0x400:0x40C])
    ft, = struct.unpack('<I', d[0x4FC:0x500])
    good = (h == 0x747315A2 and ft == 0x4786CD88 and sz == 0x100)
    print(f'build info: header=0x{h:08x} footer=0x{ft:08x} size=0x{sz:x}  '
          f'{"PASS" if good else "FAIL"}')

    # 找出最后一个非 FF 字节，估计镜像实际长度
    last = len(d)
    while last > 0 and d[last - 1] == 0xFF:
        last -= 1
    print(f'最后一个非 FF 字节位于 0x{max(last-1,0):06x}（镜像有效数据约 {last/1024:.0f} KB）')


def spot_check(d, fl, blocks=6):
    print('\n与设备实际内容抽样比对（每块 64 字节，用作者的完整时序读法）:')
    import random
    random.seed(20261203)
    fails = 0
    for _ in range(blocks):
        off = random.randrange(0, 0x100000 - 64) & ~3
        for i in range(0, 64, 4):
            exp = int.from_bytes(d[off + i:off + i + 4], 'little')
            got = flashRead32(fl, BASE + off + i, 4)
            if got != exp:
                print(f'  0x{off:06x}+{i}: 备份={exp:08x} 设备={got}')
                fails += 1
    print(f'  {"全部一致 ✓" if fails == 0 else f"发现 {fails} 处不一致 ✗"}')


def main():
    d = open(PATH, 'rb').read()
    check_structure(d)

    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        print('\n设备不在 flashloader 状态，跳过抽样比对')
        return 0
    fl = FL.Flashloader(dev)
    init_flexspi(fl)
    spot_check(d, fl)
    return 0


if __name__ == '__main__':
    sys.exit(main())
