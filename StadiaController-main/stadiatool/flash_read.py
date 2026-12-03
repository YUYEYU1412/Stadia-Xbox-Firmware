"""可选的 flash 逐字读取：等 IP 命令真正完成后才取 RFDR。

之前的版本写完 IPCMD 立刻读 RFDR0，FlexSPI 还没搬完数据，
读回来的是上一次的残留，表现为整体错位。
"""

import libusb_package
import usb.core

import flashloader as FL

FLSH = 0x402A8000
IPCR0, IPCR1, IPCMD, INTR, RFDR = 0xA0, 0xA4, 0xB0, 0x14, 0x402A8100


def init_flexspi(fl, fcb='data/flashloader_fcb_w25q128jw.bin'):
    fl.write_memory(0x2000, open(fcb, 'rb').read())
    fl.configure_memory(9, 0x2000)
    fl.set32(FLSH + 0x80, (fl.read32(FLSH + 0x80) or 0) | 0x80000000)
    fl.set32(FLSH + INTR, 0x1E)      # 清并使能 IPCMDDONE 等中断位
    fl.set32(FLSH + 0xB8, 1)
    fl.set32(FLSH + 0xBC, 1)
    fl.set32(FLSH + IPCR1, 4)


def read_word(fl, offset, polls=8):
    fl.set32(FLSH + IPCR0, offset)
    fl.set32(FLSH + 0xB8, 1)         # 清 RX FIFO
    fl.set32(FLSH + INTR, 1)         # 写 1 清 IPCMDDONE
    fl.set32(FLSH + IPCMD, 1)        # 触发 IP 读
    # IPCMD 本身不在白名单里读不到，改看 INTR 的 IPCMDDONE(bit0)
    for _ in range(polls):
        if fl.read32(FLSH + INTR) & 1:
            break
    else:
        raise IOError(f'IP 命令超时未完成 @0x{offset:06x}')
    return fl.read32(RFDR)


def read_block(fl, offset, nwords):
    return b''.join(read_word(fl, offset + i * 4).to_bytes(4, 'little') for i in range(nwords))


def open_flashloader():
    dev = usb.core.find(idVendor=0x15A2, idProduct=0x0073,
                        backend=libusb_package.get_libusb1_backend())
    if dev is None:
        raise SystemExit('找不到 15a2:0073 —— flashloader 没在跑')
    fl = FL.Flashloader(dev)
    init_flexspi(fl)
    return fl
