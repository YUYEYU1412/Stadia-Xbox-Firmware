"""用 XInput 读一次手柄实时状态，确认刷写后能正常上报输入。"""

import ctypes


class GAMEPAD(ctypes.Structure):
    _fields_ = [
        ('wButtons', ctypes.c_ushort),
        ('bLeftTrigger', ctypes.c_ubyte),
        ('bRightTrigger', ctypes.c_ubyte),
        ('sThumbLX', ctypes.c_short),
        ('sThumbLY', ctypes.c_short),
        ('sThumbRX', ctypes.c_short),
        ('sThumbRY', ctypes.c_short),
    ]


class STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', ctypes.c_uint), ('Gamepad', GAMEPAD)]


def main():
    xinput = None
    for dll in ('xinput1_4.dll', 'xinput1_3.dll', 'xinput9_1_0.dll'):
        try:
            xinput = ctypes.WinDLL(dll)
            print('使用', dll)
            break
        except OSError:
            continue
    if xinput is None:
        print('找不到 XInput 库')
        return 1

    names = ['上', '下', '左', '右', 'Start', 'Back', '左摇杆按下', '右摇杆按下',
             'LB', 'RB', 'A', 'B', 'X', 'Y']

    found = False
    for i in range(4):
        st = STATE()
        if xinput.XInputGetState(i, ctypes.byref(st)) == 0:
            found = True
            g = st.Gamepad
            pressed = [n for bit, n in enumerate(names) if g.wButtons & (1 << bit)]
            print(f'槽位 {i}: 已连接  packet={st.dwPacketNumber}')
            print(f'  按键掩码 = 0x{g.wButtons:04X}  {("按下: " + "、".join(pressed)) if pressed else "(当前无按键)"}')
            print(f'  扳机 LT={g.bLeftTrigger} RT={g.bRightTrigger}')
            print(f'  左摇杆 ({g.sThumbLX:6d}, {g.sThumbLY:6d})   右摇杆 ({g.sThumbRX:6d}, {g.sThumbRY:6d})')

    if not found:
        print('XInput 未检测到手柄')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
