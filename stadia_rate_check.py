#!/usr/bin/env python3
"""hidapi 直读手柄输入报告，统计真实到达频率与间隔（有线/蓝牙通用）。

来源：rinkehorb/stadia-rate-firmware 的 tools/hid_rate.py（MIT，见该仓库 LICENSE）。
原样引入，用于验证本仓库第 3 项固件的 250 / 500 / 1000 Hz 档位。

用法:
    python stadia_rate_check.py [采集秒数] [vid] [pid]
默认 vid=18d1 pid=9400。蓝牙连接后若 PID 不同，按枚举到的 Stadia 设备传入。

采样方式：阻塞 read + 超时。报告一到立即打时间戳，不做轮询 sleep，
避免把 1 ms 级的间隔量化成轮询粒度（旧版非阻塞+1ms sleep 会虚高抖动）。
"""
import hid
import statistics
import sys
import time

VID = int(sys.argv[2], 16) if len(sys.argv) > 2 else 0x18d1
PID = int(sys.argv[3], 16) if len(sys.argv) > 3 else 0x9400
seconds = 10
for a in sys.argv[1:]:
    if a.isdigit():
        seconds = int(a)

READ_TIMEOUT_MS = 100

devs = list(hid.enumerate(VID, PID))
if not devs:
    print(f"未找到 {VID:#06x}:{PID:#06x} 设备")
    sys.exit(1)
for d in devs:
    print(f"dev if={d['interface_number']} usage={d['usage_page']:#04x}/{d['usage']:#04x} "
          f"name={d.get('product_string')!r}")

h = hid.device()


def open_first(handle):
    devs_now = list(hid.enumerate(VID, PID))
    for d in devs_now:
        try:
            handle.open_path(d["path"])
            return d
        except Exception:
            continue
    return None


opened = open_first(h)
if opened is None:
    sys.exit("cannot open")
print(f"opened if={opened['interface_number']}")

h.set_nonblocking(0)

ts = []
start = time.perf_counter_ns()
end = start + seconds * 1_000_000_000
print(f"\n监听中 {seconds}s ... 请持续摇摇杆/按键")
reconnects = 0
while True:
    try:
        r = h.read(64, READ_TIMEOUT_MS)
    except OSError:
        # 切档热键会让固件 stop/start USB 以便主机重读 bInterval，
        # 句柄会失效；重新枚举并继续统计，不中断整次采样。
        try:
            h.close()
        except Exception:
            pass
        time.sleep(0.3)
        h = hid.device()
        if open_first(h) is None:
            if time.perf_counter_ns() >= end:
                break
            time.sleep(0.2)
            continue
        h.set_nonblocking(0)
        reconnects += 1
        continue
    if r:
        ts.append(time.perf_counter_ns())
    if time.perf_counter_ns() >= end:
        break
h.close()
if reconnects:
    print(f"（采样期间设备重连 {reconnects} 次，通常是切档触发；间隔统计可能被断开点打断）")

if len(ts) < 2:
    print(f"\n只收到 {len(ts)} 条报告，无法统计。")
    sys.exit(0)

dts = [(ts[i] - ts[i - 1]) / 1_000_000 for i in range(1, len(ts))]
span = (ts[-1] - ts[0]) / 1_000_000_000
wall = (end - start) / 1_000_000_000
hz = len(ts) / span
print("\n===== 结果 =====")
print(f"报告总数: {len(ts)}   首末跨度: {span:.2f}s   采集窗口: {wall:.2f}s")
print(f"真实平均回报率: {hz:.1f} Hz   (按首末跨度)")
print(f"采集窗口内速率: {len(ts) / wall:.1f} Hz")
print(f"间隔(ms) 中位: {statistics.median(dts):.3f}  均值: {statistics.mean(dts):.3f}  "
      f"最小: {min(dts):.3f}  最大: {max(dts):.3f}")
ds = sorted(dts)
print(f"p95 间隔: {ds[int(len(ds) * 0.95)]:.3f} ms")
mad = statistics.median([abs(d - statistics.median(dts)) for d in dts])
print(f"间隔抖动(MAD): {mad:.3f} ms")

buckets = {"<=0.5ms": 0, "0.5-1.5ms": 0, "1.5-3ms": 0, "3-6ms": 0, "6-10ms": 0, ">10ms": 0}
for d in dts:
    if d <= 0.5:
        buckets["<=0.5ms"] += 1
    elif d <= 1.5:
        buckets["0.5-1.5ms"] += 1
    elif d <= 3:
        buckets["1.5-3ms"] += 1
    elif d <= 6:
        buckets["3-6ms"] += 1
    elif d <= 10:
        buckets["6-10ms"] += 1
    else:
        buckets[">10ms"] += 1
print("间隔分布:", buckets)

# BLE 成批投递特征：把间隔 > SPLIT_MS 视为"批次边界"，统计批次大小与批间距。
SPLIT_MS = 6.0
groups = 1
for d in dts:
    if d > SPLIT_MS:
        groups += 1
gap_means = []
cur = []
for d in dts:
    if d > SPLIT_MS:
        if cur:
            gap_means.append(statistics.mean(cur))
        cur = []
    else:
        cur.append(d)
print(f"\n成批投递分析（批内间隔 <= {SPLIT_MS}ms）:")
print(f"  批次数: {groups}   平均每批报告: {len(ts) / groups:.2f}")
if gap_means:
    print(f"  批内平均间隔: {statistics.mean(gap_means):.3f} ms")
