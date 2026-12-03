"""蓝牙连接下的综合验收：按键/摇杆/扳机 + 双马达震动。"""

import ctypes
import sys
import time

from xinput_check import STATE

NAMES = ['上', '下', '左', '右', 'Start', 'Back', '左摇杆按下', '右摇杆按下',
         'LB', 'RB', 'A', 'B', 'X', 'Y']


class VIBRATION(ctypes.Structure):
    _fields_ = [('wLeftMotorSpeed', ctypes.c_ushort),
                ('wRightMotorSpeed', ctypes.c_ushort)]


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    x = ctypes.WinDLL('xinput1_4.dll')

    print(f'{duration:.0f} 秒内请持续操作：按 A/B/X/Y、推两个摇杆、扣 LT/RT', flush=True)
    print('同时震动会依次切换：左马达 → 右马达 → 双马达全速 → 双马达弱震\n', flush=True)

    vib_phases = [(4, 65535, 0, '左马达'),
                  (8, 0, 65535, '右马达'),
                  (12, 65535, 65535, '双马达全速'),
                  (16, 20000, 20000, '双马达弱震')]

    t0 = time.time()
    last_sig = None
    events = 0
    vib_i = -1
    max_lt = max_rt = 0
    sticks_seen = set()

    while time.time() - t0 < duration:
        el = time.time() - t0

        # 震动阶段推进：取已到达的最后一个阶段
        want = -1
        for i, (at, _, _, _) in enumerate(vib_phases):
            if el >= at:
                want = i
        if want != vib_i:
            vib_i = want
            if vib_i >= 0:
                at, l, r, name = vib_phases[vib_i]
                x.XInputSetState(0, ctypes.byref(VIBRATION(l, r)))
                print(f'[震动 {el:4.1f}s] {name}', flush=True)

        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            max_lt = max(max_lt, g.bLeftTrigger)
            max_rt = max(max_rt, g.bRightTrigger)
            pressed = tuple(n for bit, n in enumerate(NAMES) if g.wButtons & (1 << bit))
            sig = (pressed, g.bLeftTrigger // 8, g.bRightTrigger // 8,
                   g.sThumbLX // 4096, g.sThumbLY // 4096,
                   g.sThumbRX // 4096, g.sThumbRY // 4096)
            if sig != last_sig:
                last_sig = sig
                events += 1
                if pressed or g.bLeftTrigger > 8 or g.bRightTrigger > 8:
                    print(f'[{el:4.1f}s] 按键=[{", ".join(pressed) or "-"}] '
                          f'LT={g.bLeftTrigger:3d} RT={g.bRightTrigger:3d} '
                          f'L=({g.sThumbLX},{g.sThumbLY}) R=({g.sThumbRX},{g.sThumbRY})', flush=True)
                if abs(g.sThumbLX) > 20000 or abs(g.sThumbRX) > 20000:
                    sticks_seen.add('摇杆')

        time.sleep(0.02)

    x.XInputSetState(0, ctypes.byref(VIBRATION(0, 0)))
    print(f'\n统计：状态变化 {events} 次，LT 峰值 {max_lt}，RT 峰值 {max_rt}', flush=True)
    print('震动已关闭', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
