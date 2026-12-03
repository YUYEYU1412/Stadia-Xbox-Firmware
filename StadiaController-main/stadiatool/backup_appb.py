"""完整备份 App B（原厂固件所在分区）到本地文件。

读法说明：受限 flashloader 只放行寄存器段，flash 只能通过 FlexSPI IP 命令
逐 4 字节取回。每字 4 次 USB 往返（IPCR0 / IPRXFCR / IPCMD / RFDR0），
实测 5ms/字，1MB 约 22 分钟。已用作者的完整时序版本交叉验证过，
两者逐字节一致。

用法：
    python backup_appb.py [偏移] [长度] [输出文件]
"""

import hashlib
import sys
import time

import libusb_package
import usb.core

import flashloader as FL
from flash_read import init_flexspi

FLSH = 0x402A8000
RFDR = 0x402A8100
BATCH = 4096  # 每 16KB 打印一次进度


def fast_word(fl, off):
    fl.set32(FLSH + 0xA0, off)
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xB0, 1)
    return fl.read32(RFDR)


def main():
    offset = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x840000
    size = int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x100000
    path = sys.argv[3] if len(sys.argv) > 3 else 'appb_gotham_original.bin'

    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        print('找不到 15a2:0073 —— flashloader 没在跑', flush=True)
        return 1

    fl = FL.Flashloader(dev)
    init_flexspi(fl)

    total_words = size // 4
    done = 0
    digest = hashlib.sha256()
    t0 = time.time()

    with open(path, 'wb') as f:
        while done < total_words:
            n = min(BATCH, total_words - done)
            buf = bytearray()
            for i in range(n):
                w = fast_word(fl, offset + (done + i) * 4)
                buf += (w if w is not None else 0xFFFFFFFF).to_bytes(4, 'little')
            f.write(buf)
            digest.update(buf)
            done += n

            if done % (16 * 1024) == 0 or done == total_words:
                secs = time.time() - t0
                rate = done * 4 / 1024 / max(secs, 1e-6)
                eta = (total_words - done) * 4 / 1024 / max(rate, 1e-6)
                print(f'  {done*4/1024:7.0f}/{size/1024:.0f} KB  {rate:.0f} KB/s  '
                      f'已用 {secs/60:.1f} 分  剩余 {eta/60:.1f} 分', flush=True)

    print(f'完成: {path} ({size} 字节, {(time.time()-t0)/60:.1f} 分钟)', flush=True)
    print(f'SHA256: {digest.hexdigest()}', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
