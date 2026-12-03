"""验收圆形死区固件：量化证明「跳变消失」和「外圈变圆」。

判据：
  1. 出厂固件的最小非零输出是 3870（11.8% 满量程）——因为原始报文在 ±15
     计数内没有数据，线性映射直接把这个 gap 透传。
     若抓到任何小于 3870 的非零幅值，说明补偿生效。
  2. 外圈：方形包络下对角幅值 > 轴向；圆形包络下各方向幅值应恒定。
"""

import ctypes
import math
import sys
import time

from xinput_check import STATE

SECTORS = 16
FULL = 32766.0
FACTORY_MIN = 3870.0


def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
    x = ctypes.WinDLL('xinput1_4.dll')

    print(f'等待你开始摇动摇杆（最多等 90 秒）...', flush=True)
    print(f'摇起来之后我会自动采集 {duration:.0f} 秒\n', flush=True)

    # 先等你真的开始动，避免窗口错开
    wait0 = time.time()
    while time.time() - wait0 < 90:
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            if math.hypot(g.sThumbLX, g.sThumbLY) > 2000:
                break
        time.sleep(0.02)
    else:
        print('90 秒内没检测到摇杆移动，放弃')
        return 1

    print('检测到移动，开始采集！请持续贴边转圈 + 末尾小幅晃动\n', flush=True)

    mags = []
    sec_max = [0.0] * SECTORS
    sec_xy = [None] * SECTORS
    below = 0
    t0 = time.time()

    while time.time() - t0 < duration:
        st = STATE()
        if x.XInputGetState(0, ctypes.byref(st)) == 0:
            g = st.Gamepad
            mag = math.hypot(g.sThumbLX, g.sThumbLY)
            if mag > 0:
                mags.append(mag)
                if mag < FACTORY_MIN:
                    below += 1
                ang = (math.degrees(math.atan2(g.sThumbLY, g.sThumbLX)) + 360) % 360
                s = int(ang // (360 / SECTORS)) % SECTORS
                if mag > sec_max[s]:
                    sec_max[s] = mag
                    sec_xy[s] = (g.sThumbLX, g.sThumbLY)
        time.sleep(0.006)

    if not mags:
        print('没抓到样本，摇杆没动？')
        return 1

    nonz = [m for m in mags if m > 0]
    print(f'样本 {len(mags)} 个')
    print(f'\n=== 1. 死区跳变是否消失 ===')
    print(f'  出厂固件最小非零幅值: {FACTORY_MIN:.0f} ({FACTORY_MIN/FULL*100:.1f}%)')
    print(f'  本次抓到最小非零幅值: {min(nonz):.0f} ({min(nonz)/FULL*100:.1f}%)')
    print(f'  小于出厂最小值的样本: {below} 个 ({below/len(mags)*100:.1f}%)')
    print(f'  >>> {"✓ 补偿生效，跳变已消除" if below > 50 else "✗ 没抓到小幅值，无法判定"}')

    print(f'\n=== 2. 外圈形状（各方向最大幅值）===')
    print('  角度     最大幅值   归一化   样本(x,y)')
    vals = []
    for s in range(SECTORS):
        if sec_max[s] <= 0:
            continue
        vals.append(sec_max[s])
        c = s * (360 / SECTORS) + 180 / SECTORS
        xy = sec_xy[s]
        print(f'  {c:5.1f}°  {sec_max[s]:8.0f}   {sec_max[s]/FULL:6.3f}   ({xy[0]},{xy[1]})')
    if vals:
        ratio = max(vals) / min(vals)
        print(f'\n  最大/最小 = {ratio:.3f}')
        print(f'  圆形包络应接近 1.00；方形包络对角会明显偏高（实测原厂带物理限位约 1.07~1.14）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
