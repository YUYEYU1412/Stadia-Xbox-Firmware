"""量化摇杆输出形状：判断是「圆形」还是「方形（未做圆形化补偿）」。

原理：
  - 真正的圆形输出：任意角度下 sqrt(x²+y²) ≈ 恒定 1.0
  - 方形输出（两轴独立线性、不做归一化）：max(|x|,|y|) ≈ 恒定 1.0，
    而 sqrt(x²+y²) 在正交方向为 1.0、对角方向为 1.41

用 16 个角度扇区统计，看哪个量是恒定的。
"""

import ctypes
import math
import sys
import time

from xinput_check import STATE

SECTORS = 16


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
    which = sys.argv[2] if len(sys.argv) > 2 else 'L'

    x = ctypes.WinDLL('xinput1_4.dll')
    print(f'{duration:.0f} 秒内请把【{"左" if which == "L" else "右"}摇杆】贴着边缘慢速转圈 2~3 圈',
          flush=True)

    # 每个扇区记录最大的合成半径和最大的单轴绝对值
    sec_r = [0.0] * SECTORS
    sec_m = [0.0] * SECTORS
    n = 0
    gmax_r = 0.0
    gmax_c = 0.0
    t0 = time.time()

    while time.time() - t0 < duration:
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            ax, ay = (g.sThumbLX, g.sThumbLY) if which == 'L' else (g.sThumbRX, g.sThumbRY)
            nx, ny = ax / 32767.0, ay / 32767.0
            r_e = math.hypot(nx, ny)
            r_c = max(abs(nx), abs(ny))
            gmax_r = max(gmax_r, r_e)
            gmax_c = max(gmax_c, r_c)
            if r_e > 0.4:                      # 只统计推到边缘的样本
                n += 1
                ang = (math.degrees(math.atan2(ny, nx)) + 360) % 360
                s = int(ang // (360 / SECTORS)) % SECTORS
                sec_r[s] = max(sec_r[s], r_e)
                sec_m[s] = max(sec_m[s], r_c)
        time.sleep(0.008)

    if n < 50:
        print(f'样本太少（{n}）。全程最大读数：合成半径 {gmax_r:.3f}，单轴最大 {gmax_c:.3f}')
        if gmax_r < 0.3:
            print('→ 摇杆几乎没动过，这次不算数')
        else:
            print('→ 摇杆动过但没贴到边缘，请推到顶再转')
        return 1

    print(f'\n样本 {n} 个。各角度扇区：')
    print('  角度      合成半径 sqrt(x²+y²)    单轴最大 max(|x|,|y|)')
    for s in range(SECTORS):
        if sec_r[s] == 0:
            continue
        center = s * (360 / SECTORS) + 180 / SECTORS
        print(f'  {center:5.1f}°     {sec_r[s]:.3f}                 {sec_m[s]:.3f}')

    valid_r = [v for v in sec_r if v > 0]
    valid_m = [v for v in sec_m if v > 0]
    print(f'\n合成半径范围: {min(valid_r):.3f} ~ {max(valid_r):.3f}  '
          f'(如果接近恒定 -> 圆形输出)')
    print(f'单轴最大范围: {min(valid_m):.3f} ~ {max(valid_m):.3f}  '
          f'(如果接近恒定 -> 方形输出)')
    print(f'合成半径波动: {(max(valid_r) - min(valid_r)):.3f}')
    print(f'单轴最大波动: {(max(valid_m) - min(valid_m)):.3f}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
