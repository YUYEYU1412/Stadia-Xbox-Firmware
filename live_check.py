"""双通道实时监听：XInput 与 HID 同时读，判断输入到底有没有上报。"""

import ctypes
import sys
import time

import hid

from xinput_check import STATE

VID, PID = 0x045E, 0x028E


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 25.0
    x = ctypes.WinDLL('xinput1_4.dll')

    infos = hid.enumerate(VID, PID)
    hdev = None
    if infos:
        try:
            hdev = hid.device()
            hdev.open_path(infos[0]['path'])
            hdev.set_nonblocking(1)
            print('HID 接口已打开', flush=True)
        except Exception as e:
            print('HID 打开失败:', e, flush=True)
            hdev = None
    else:
        print('没有 HID 接口', flush=True)

    print(f'监听 {duration:.0f} 秒，请按 A/B/X/Y、推摇杆、扣扳机\n', flush=True)

    hid_count = 0
    hid_changes = 0
    last_hid = None
    x_last = None
    t0 = time.time()

    while time.time() - t0 < duration:
        # XInput
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            sig = (g.wButtons, g.bLeftTrigger, g.bRightTrigger,
                   g.sThumbLX, g.sThumbLY, g.sThumbRX, g.sThumbRY)
            if sig != x_last:
                x_last = sig
                print(f'[XInput {time.time()-t0:5.1f}s] packet={st.dwPacketNumber} '
                      f'按键=0x{g.wButtons:04X} LT={g.bLeftTrigger} RT={g.bRightTrigger} '
                      f'L=({g.sThumbLX},{g.sThumbLY}) R=({g.sThumbRX},{g.sThumbRY})', flush=True)

        # HID
        if hdev is not None:
            try:
                data = hdev.read(64)
            except Exception:
                data = None
            if data:
                hid_count += 1
                cur = bytes(data)
                if cur != last_hid:
                    last_hid = cur
                    hid_changes += 1
                    print(f'[HID    {time.time()-t0:5.1f}s] {len(cur)}B: {cur.hex()}', flush=True)

        time.sleep(0.02)

    print(f'\n统计: HID 报文 {hid_count} 个（其中变化 {hid_changes} 次）', flush=True)
    if hid_count == 0 and x_last in (None, (0, 0, 0, 0, 0, 0, 0)):
        print('两个通道都没有任何输入数据 —— 输入上报确实不正常', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
