# src-stadia-dz —— Stadia 原厂身份 + 1000 Hz + 去死区

产物：`data/bruce_pvt_stadia_vibration_fix.EXPERIMENTAL-INVALID-SIGNATURE.bin`

保持 Stadia 原厂 HID 身份（仍枚举为 `18D1:9400`），同时：

- 有线回报率三档 **250 / 500 / 1000 Hz**，热键 `Guide + 方向上/下` 切换，写入持久化
- 有线与蓝牙两条链路的摇杆都去死区（圆形包络，半径 15）
- 蓝牙震动修复（镜像里 1 个字节）

## 源码来源

本目录的源码来自 **[rinkehorb/stadia-rate-firmware](https://github.com/rinkehorb/stadia-rate-firmware)**
的 `rate-firmware/src-dz/`，**MIT 许可**（见 `LICENSE`，Copyright (c) 2026 rinkehorb）。

作者已在该项目的实机上验证过这套实现（RATE-B 三档实测 248.2 / 493.8 / 946.7 Hz，
蓝牙 124.6 Hz 与原厂同构），因此这里直接采用，而不是重新实现。

本目录相对上游只改了一处：`build.py` 的默认输出文件名改成本仓库使用的名字。
`config_tables.h`、`bruce_direct.c`、`stadia_dz.c`、`stadia_rate.c` 与上游一致，可直接 diff。

## 为什么需要内嵌描述符表

1000 Hz 不只是改轮询周期——主机按配置描述符里的 `bInterval` 决定中断端点节奏。
要保持 `18D1:9400` 身份就不能换成自己的描述符，所以只能**复制原厂表、改其中两个字节**：

| 表 | 长度 | 用途 |
|---|---|---|
| `stock_config_80` | 80 B | 无音频 |
| `stock_config_204` | 204 B | 204 B 音频表 |
| `stock_config_287` | 287 B | 287 B 音频表（最常见） |

三张表里 EP `0x83` 的 `bInterval` 都在偏移 **72**，EP `0x03` 都在偏移 **79**，
所以同一段代码可以改任意一张。选哪张由原厂选择器的 RAM 标志决定（`pick_stock_table`）。

## 构建

```bash
pip install -r requirements.txt        # ziglang==0.15.2
python build.py ../StadiaController-main/stadiatool/data/bruce_pvt_a_prod_signed.bin \
       --mode A --radius 15
```

预期输出：

```
mode    A (enum 1), radius 15
payload 2106 B
wrote   .../bruce_pvt_stadia_vibration_fix.EXPERIMENTAL-INVALID-SIGNATURE.bin (1050984 bytes)
sha256  4cc7010cb42c47c1ff4502fe57fabd7756ea74b79aac8cc0bc78a99c1559ab95
```

payload 上限 2112 B，这个配置用掉 2106 B，**只剩 6 B**。想改算法前先看余量：
`--mode C`（方形拉伸）在主分支塞不下，上游为此单开了一个分支。

## 摇杆几何

`--mode A --radius 15` = 径向死区 + 拉伸回 127 圆。三种模式的取舍见上游
`rate-firmware/使用说明.md`，本仓库默认选 A，与 Xbox 变体的圆形包络一致。

`radius 0` 只做拉伸不设死区；`radius` 上限 20。

## 两条链路

- USB：`usb_send` 里改 `hid[4..7]`，走 `usb_event` 换描述符
- 蓝牙：`ble_send` 里同样改 `hid[4..7]`，节奏维持原厂约 125 Hz（`poll_period` 会判断任务类型，
  只给有线设备任务用新档位）

扳机 `[8][9]`、按键位、HID 身份、音频描述符都不碰。
