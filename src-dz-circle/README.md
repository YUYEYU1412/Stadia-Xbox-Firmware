# src-dz-circle —— 圆形包络 + 死区补偿

在 `src/` 基础上**只改 `stadia_xinput.c` 一个文件**，其余（`build.py`、`bruce_direct.c`、`bruce_direct.ld`、`series_report_map.h`、`stadia_xinput.h`）与 `src/` 完全一致，可以直接 diff 对比。

## 改了什么

摇杆从「逐轴线性映射」改为「径向死区 + 拉伸补偿 + 夹幅值」：

- 死区按**半径**判断，所有方向都是 15 计数脱离，不再是方形死角（原厂对角要 21 计数）
- 死区外的行程拉伸回满量程，消除边界 11.8% 的硬跳变
- 目标**幅值**夹在满量程内，外圈变成正圆（对角 0.709，不再是 1.41）

原理、取舍与实机数据见 [../摇杆死区改造.md](../摇杆死区改造.md)。

## 构建

```bash
pip install -r requirements.txt        # 只有一个依赖：ziglang==0.15.2
python build.py ../StadiaController-main/stadiatool/data/bruce_pvt_a_prod_signed.bin out.bin
```

**Zig 版本必须锁 0.15.2**，否则产物体积和内容都会变。

预期输出：

```
payload 2108 B, report map 283 B
wrote   out.bin (1050984 bytes)
sha256  452fef2863979e7e4a68998feb2aa0c5b48b8fc023057764980fe3365602a29e
```

与仓库内预置镜像 `data/bruce_pvt_xbox.EXPERIMENTAL-INVALID-SIGNATURE.bin`（**默认刷的那个**）的 SHA 一致。

> `build.py` 文档字符串里写的目标 SHA `e2d68112…` 是**上游原版**的值，本目录改过编码，
> 实际输出以上面的 `de59e98d…` 为准。`build.py` 保持与 `src/` 完全一致，方便 diff。
