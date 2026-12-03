"""直接读 HID 输入报文，绕开 XInput。

如果 XInput 拿不到数据但这里能读到，说明固件在正常上报、
只是 XInput 那条链路有问题（例如槽位被别的虚拟设备占了）。
"""

import sys
import time

import hid

VID, PID = 0x045E, 0x028E


def main():
    infos = hid.enumerate(VID, PID)
    print(f'枚举到 {len(infos)} 个 HID 接口:')
    for i, d in enumerate(infos):
        print(f'  [{i}] usage_page=0x{d["usage_page"]:04x} usage=0x{d["usage"]:04x} '
              f'iface={d["interface_number"]} product={d["product_string"]!r}')
        print(f'      path={d["path"].decode() if isinstance(d["path"], bytes) else d["path"]}')

    if not infos:
        print('没找到 045e:028e 的 HID 接口')
        return 1

    # 优先读 interface 0 的输入报文
    for i, info in enumerate(infos):
        try:
            dev = hid.device()
            dev.open_path(info['path'])
        except Exception as e:
            print(f'  [{i}] 打开失败: {e}')
            continue

        print(f'\n读 [{i}] 的输入报文 5 秒（请按 A 键 / 推摇杆）...')
        dev.set_nonblocking(1)
        last = None
        t0 = time.time()
        got = 0
        while time.time() - t0 < 5:
            try:
                data = dev.read(64)
            except Exception:
                data = None
            if data:
                got += 1
                cur = bytes(data)
                if cur != last:
                    last = cur
                    print(f'    {len(cur)} 字节: {cur.hex()}', flush=True)
            time.sleep(0.01)
        print(f'    [{i}] 5 秒内收到 {got} 个报文')
        try:
            dev.close()
        except Exception:
            pass

    return 0


if __name__ == '__main__':
    sys.exit(main())
