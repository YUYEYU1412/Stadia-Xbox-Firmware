# 来源与许可说明

本仓库是 [TommyLiu06/Stadia-Xbox-Firmware](https://github.com/TommyLiu06/Stadia-Xbox-Firmware) 的 **fork**。
上游仓库**没有 LICENSE 文件**，按默认规则「保留所有权利」。因此：

- 上游部分的权利归 TommyLiu06，本 fork **不主张任何权利**，只在 GitHub fork 机制下按原样携带。
- 若上游作者提出要求，本 fork 会移除相应内容。

## 本 fork 新增的部分

| 内容 | 位置 | 许可 |
|---|---|---|
| 摇杆死区变体（圆形 / 方形包络） | `src-dz-circle/`、`src-dz-square/` | MIT |
| Stadia 模式变体（1000 Hz + 去死区 + 震动修复） | `src-stadia-dz/` | **MIT，Copyright (c) 2026 rinkehorb**（见该目录 `LICENSE`） |
| 构建与验收脚本 | `check_sdp.py`、`send_payload.py`、`verify_dz.py`、`stick_shape.py`、`xinput_check.py`、`stadia_stick_check.py`、`scan_ble.py` 等 | MIT |
| 回报率实测工具 | `stadia_rate_check.py` | MIT，Copyright (c) 2026 rinkehorb |
| 备份 / 回滚工具 | `StadiaController-main/stadiatool/` 下的 `backup_appb.py`、`flash_read.py`、`rollback_to_original.py` 等 | MIT |
| 文档 | `Stadia手柄Windows刷写教程.md`、`摇杆死区改造.md`、本文件 | CC BY 4.0 |

例外：**`nxp-sdp-overrun/hid.py` 是 GPL-3.0**。它是 [tchebb/nxp-sdp-overrun](https://github.com/tchebb/nxp-sdp-overrun)（GPL-3.0）在 Windows 下的替代通讯层，属于该程序的组成部分。

## 第三方依赖

本仓库**不重新分发**下列项目的源码，只以脚本方式调用，或提供针对它们的补丁：

| 项目 | 许可 | 在本仓库中的角色 |
|---|---|---|
| [tchebb/nxp-sdp-overrun](https://github.com/tchebb/nxp-sdp-overrun) | GPL-3.0 | SDP 溢出绕过 HAB，`nxp-sdp-overrun/` |
| [GaryOderNichts/StadiaController](https://github.com/GaryOderNichts/StadiaController) | MIT | 刷写工具链 `stadiatool` |
| [ikun3874/StadiaLink](https://github.com/ikun3874/StadiaLink) | GPL-3.0 | 径向死区补偿的思路来源（未复制代码） |
| [rinkehorb/stadia-rate-firmware](https://github.com/rinkehorb/stadia-rate-firmware) | MIT | **`src-stadia-dz/` 与 `stadia_rate_check.py` 直接采用其源码**（Copyright (c) 2026 rinkehorb）。提供 Stadia 原厂身份下的 250/500/1000 Hz 回报率补丁、摇杆几何变体，以及 A/B/C 四种几何的对照数据 |

## 固件镜像

`StadiaController-main/stadiatool/data/` 下的 `*.bin` 均由 **Google 原厂 PVT 量产固件**
（`bruce_pvt_a_prod_signed.bin`，SHA-256 `466ddd2d…`）打补丁生成，**包含 Google 的原始固件片段**。

- 版权归 Google 所有。
- **仅供个人研究、刷机与回滚使用，不得商业分发。**
- 补丁后 HAB 签名失效，只能在已烧 `FIELD_RETURN` 熔丝的设备上运行。

## 商标

Xbox、Microsoft、Google、Stadia 等名称与标识归各自所有者。本项目与上述公司无任何关联，也未获其背书。

## 风险

刷写会**永久烧毁** `FIELD_RETURN` eFuse，不可逆。操作不当可致手柄无法启动。仅适用于 PVT 等可刷批次（序列号非 `91`–`94` 开头）。按本文档操作，风险自负。
