"""实时监听手柄输入 10 秒，把你按下的每个变化打出来。"""

import ctypes
import time

from xinput_check import GAMEPAD, STATE

NAMES = ['上', '下', '左', '右', 'Start', 'Back', '左摇杆按下', '右摇杆按下',
         'LB', 'RB', 'A', 'B', 'X', 'Y']


def main():
    import sys
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
    x = ctypes.WinDLL('xinput1_4.dll')

    def read():
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) != 0:
            return None
        return st

    st = read()
    if st is None:
        print('手柄未连接')
        return 1

    print(f'开始监听 {duration:.0f} 秒 —— 请按几个键、推一下摇杆、扣一下扳机\n', flush=True)
    last_sig = None
    t0 = time.time()
    events = 0
    while time.time() - t0 < duration:
        st = read()
        if st is None:
            print('  手柄断开了')
            break
        g = st.Gamepad
        pressed = tuple(n for bit, n in enumerate(NAMES) if g.wButtons & (1 << bit))
        sig = (pressed, g.bLeftTrigger // 8, g.bRightTrigger // 8,
               g.sThumbLX // 2048, g.sThumbLY // 2048,
               g.sThumbRX // 2048, g.sThumbRY // 2048)
        if sig != last_sig:
            last_sig = sig
            events += 1
            z = lambda v: v / 32767.0
            print(f'  [{time.time()-t0:4.1f}s] 按键=[{", ".join(pressed) or "-"}]'
                  f'  LT={g.bLeftTrigger:3d} RT={g.bRightTrigger:3d}'
                  f'  L=({z(g.sThumbLX):+.2f},{z(g.sThumbLY):+.2f})'
                  f'  R=({z(g.sThumbRX):+.2f},{z(g.sThumbRY):+.2f})', flush=True)
        time.sleep(0.03)

    print(f'\n共捕获 {events} 次状态变化')
    if events <= 1:
        print('几乎没收到变化 —— 可能没按键，或输入上报有问题')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
