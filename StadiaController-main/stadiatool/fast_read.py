"""高速读 flash：用 FlexSPI 的 RFDR FIFO 一次取 128 字节。

逐字读要用 7 次 USB 往返/4 字节（约 13ms），1MB 要一小时。
把 DATSZ 设成 128、一次读满 RFDR，往返次数掉到原来的 1/50。
"""

import sys
import time

import libusb_package
import usb.core

import flashloader as FL

FLSH_BASE = 0x402A8000
RFDR = 0x402A8100
FIFO_TAIL = 0x180  # RFDR0..RFDR31 = 32 * 4 = 128 字节


def setup_flash(fl, fcb_path):
    fl.write_memory(0x2000, open(fcb_path, 'rb').read())
    fl.configure_memory(9, 0x2000)


def fast_read(fl, offset, size, chunk=FIFO_TAIL):
    """按 128 字节一块读 flash，返回 bytes。"""
    out = bytearray()
    # 这几项只需设一次
    cur = fl.read32(FLSH_BASE + 0x80)
    fl.set32(FLSH_BASE + 0x80, (cur or 0) | 0x80000000)
    cur = fl.read32(FLSH_BASE + 0x14)
    fl.set32(FLSH_BASE + 0x14, (cur or 0) | 0x1e)
    fl.set32(FLSH_BASE + 0xB8, 1)
    fl.set32(FLSH_BASE + 0xBC, 1)

    done = 0
    while done < size:
        n = min(chunk, size - done)
        fl.set32(FLSH_BASE + 0xA0, offset + done)
        fl.set32(FLSH_BASE + 0xA4, n & 0xFFFF)
        fl.set32(FLSH_BASE + 0xB0, 1)
        data = fl.read_memory(RFDR, n)
        if len(data) != n:
            raise IOError(f'got {len(data)} bytes, expected {n}')
        out += data
        done += n
    return bytes(out)


def main():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    fl = FL.Flashloader(dev)
    setup_flash(fl, 'data/flashloader_fcb_w25q128jw.bin')

    # 速度测试
    t0 = time.time()
    data = fast_read(fl, 0, 4096)
    dt = time.time() - t0
    print(f'4KB 用时 {dt:.2f}s -> {4/dt:.1f} KB/s，1MB 约 {1024/(4/dt)/60:.1f} 分钟')
    print('偏移 0 前 16 字节:', data[:16].hex())

    # 分区定位
    print('\n分区采样（找固件到底在哪）:')
    for name, off in [('FCB/配置块', 0x0), ('IVT', 0x1000), ('App A', 0x40000),
                      ('Bootloader A', 0x800000), ('Bootloader B', 0x820000),
                      ('App B', 0x840000)]:
        d = fast_read(fl, off, 16)
        print(f'  {name:<14} @0x{off:06x}: {d.hex()}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
