"""验收扳机与双马达：程序主动驱动震动，同时监听扳机读数。"""

import ctypes
import sys
import time

from xinput_check import STATE


class VIBRATION(ctypes.Structure):
    _fields_ = [('wLeftMotorSpeed', ctypes.c_ushort),
                ('wRightMotorSpeed', ctypes.c_ushort)]


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
    x = ctypes.WinDLL('xinput1_4.dll')

    print(f'{duration:.0f} 秒内：请反复扣到底 LT 和 RT（左右扳机）', flush=True)
    print('同时会依次震动：左马达 -> 右马达 -> 双马达全速\n', flush=True)

    t0 = time.time()
    last = None
    phases = [(1.5, 65535, 0, '左马达'),
              (1.5, 0, 65535, '右马达'),
              (1.5, 65535, 65535, '双马达全速'),
              (1.5, 20000, 20000, '双马达弱震')]
    phase_i = -1
    phase_end = 0

    while time.time() - t0 < duration:
        el = time.time() - t0

        # 震动阶段推进
        if el >= phase_end:
            phase_i += 1
            if phase_i < len(phases):
                dur, l, r, name = phases[phase_i]
                vib = VIBRATION(l, r)
                x.XInputSetState(0, ctypes.byref(vib))
                print(f'[震动] {name} (L={l} R={r})', flush=True)
                phase_end = el + dur
            else:
                x.XInputSetState(0, ctypes.byref(VIBRATION(0, 0)))

        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            sig = (g.bLeftTrigger // 4, g.bRightTrigger // 4)
            if sig != last:
                last = sig
                if g.bLeftTrigger or g.bRightTrigger:
                    print(f'[扳机] LT={g.bLeftTrigger:3d}/255  RT={g.bRightTrigger:3d}/255', flush=True)

        time.sleep(0.02)

    x.XInputSetState(0, ctypes.byref(VIBRATION(0, 0)))
    print('\n震动已关闭', flush=True)

    st = STATE()
    if x.XInputGetState(0, ctypes.byref(st)) == 0:
        g = st.Gamepad
        print(f'结束时扳机读数: LT={g.bLeftTrigger} RT={g.bRightTrigger}', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
