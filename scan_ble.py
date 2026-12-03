"""扫描 BLE 广播，看手柄有没有在广播、广播的名字是什么。

Xbox 无线手柄的广播里会带 Microsoft 厂商数据和特定服务 UUID，
用它可以直接判断固件的蓝牙侧是否正常。
"""

import asyncio
import sys

from bleak import BleakScanner

XBOX_SVC_UUIDS = {
    '00000001-5f60-4c4f-9f4e-9d3c2a5c2d9a',  # 占位，下面按前缀判断
}


def shows(dev, adv):
    name = dev.name or adv.local_name or '(无名)'
    parts = [f'  {dev.address}  RSSI={adv.rssi:4d}  name={name!r}']
    if adv.service_uuids:
        parts.append(f'      services: {", ".join(adv.service_uuids)}')
    if adv.manufacturer_data:
        md = ", ".join(f'0x{k:04x}:{bytes(v).hex()}' for k, v in adv.manufacturer_data.items())
        parts.append(f'      mfr: {md}')
    if adv.service_data:
        sd = ", ".join(f'{k}:{bytes(v).hex()}' for k, v in adv.service_data.items())
        parts.append(f'      svcdata: {sd}')
    return "\n".join(parts)


async def main():
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    seen = {}

    def cb(dev, adv):
        key = dev.address
        sig = (adv.rssi, tuple(adv.service_uuids or ()), adv.local_name)
        if key in seen and seen[key] == sig:
            return
        seen[key] = sig
        print(shows(dev, adv), flush=True)

    print(f'扫描 BLE {duration:.0f} 秒 ...\n', flush=True)
    async with BleakScanner(detection_callback=cb):
        await asyncio.sleep(duration)

    print(f'\n共发现 {len(seen)} 个广播源', flush=True)
    hits = [a for a in seen if 'xbox' in str(seen[a][2]).lower()]
    if hits:
        print('其中含 Xbox 名称的:', hits, flush=True)
    else:
        print('没有发现名称含 Xbox 的设备', flush=True)


if __name__ == '__main__':
    asyncio.run(main())
