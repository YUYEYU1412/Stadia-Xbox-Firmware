"""备份原厂固件（受限 flashloader 下能做到的最快方式）。

约束（实测得出）：
  * ReadMemory 只放行 ITCM 与寄存器段，flash 映射区 0x60000000 读不到
  * RFDR 只有 RFDR0(0x402A8100) 在白名单，且读后不弹出，一次只能取 4 字节

所以每个 4 字节字最少 3 次 USB 往返：写 IPCR0(偏移) -> 写 IPCMD(触发) -> 读 RFDR0。
IPCR1(数据长度) 固定为 4，只需初始化时写一次。

用法：
    python backup_flash.py <flash偏移> <长度> <输出文件>
"""

import sys
import time

import libusb_package
import usb.core

import flashloader as FL

FLSH = 0x402A8000
IPCR0, IPCR1, IPCMD, RFDR = 0xA0, 0xA4, 0xB0, 0x402A8100
CHUNK_WORDS = 256  # 每 1KB 刷新一次进度


def init_flexspi(fl, fcb='data/flashloader_fcb_w25q128jw.bin'):
    fl.write_memory(0x2000, open(fcb, 'rb').read())
    fl.configure_memory(9, 0x2000)
    fl.set32(FLSH + 0x80, (fl.read32(FLSH + 0x80) or 0) | 0x80000000)
    fl.set32(FLSH + 0x14, (fl.read32(FLSH + 0x14) or 0) | 0x1E)
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xBC, 1)
    fl.set32(FLSH + IPCR1, 4)  # 固定按 4 字节读


def read_words(fl, offset, count):
    out = bytearray()
    for i in range(count):
        fl.set32(FLSH + IPCR0, offset + i * 4)
        fl.set32(FLSH + IPCMD, 1)
        w = fl.read32(RFDR)
        out += (w if w is not None else 0xFFFFFFFF).to_bytes(4, 'little')
    return bytes(out)


def main():
    offset = int(sys.argv[1], 0)
    size = int(sys.argv[2], 0)
    path = sys.argv[3]
    assert size % 4 == 0

    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        print('找不到 15a2:0073 —— flashloader 没在跑')
        return 1

    fl = FL.Flashloader(dev)
    init_flexspi(fl)

    t0 = time.time()
    done = 0
    total_words = size // 4
    with open(path, 'wb') as f:
        while done < total_words:
            n = min(CHUNK_WORDS, total_words - done)
            f.write(read_words(fl, offset + done * 4, n))
            done += n
            if done % CHUNK_WORDS == 0 or done == total_words:
                secs = time.time() - t0
                rate = (done * 4 / 1024) / max(secs, 1e-6)
                eta = (total_words - done) * 4 / 1024 / max(rate, 1e-6)
                print(f'  {done*4/1024:6.0f}/{size/1024:.0f} KB  {rate:.0f} KB/s  剩余 {eta/60:.1f} 分',
                      flush=True)

    print(f'完成: {path} ({size} 字节, {time.time()-t0:.1f}s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
