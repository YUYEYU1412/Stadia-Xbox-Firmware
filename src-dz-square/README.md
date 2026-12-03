# src-dz-square —— 方形包络 + 死区补偿

在 `src/` 基础上**只改 `stadia_xinput.c` 一个文件**，其余文件与 `src/` 完全一致。

## 改了什么

与 `src-dz-circle` 的区别只有一处：**夹因子而不是夹幅值**。

- 死区按半径判断，所有方向都是 15 计数脱离
- 死区外的行程拉伸回满量程，消除边界 11.8% 的硬跳变
- 但拉伸**因子**上限让对角仍能到 1.41，**保留原厂那个圆角方形外圈**

适合"只想消掉中心虚位、不想改外圈形状"的场景。实机对比数据见 [../摇杆死区改造.md](../摇杆死区改造.md)。

## 构建

```bash
pip install -r requirements.txt        # 只有一个依赖：ziglang==0.15.2
python build.py ../StadiaController-main/stadiatool/data/bruce_pvt_a_prod_signed.bin out.bin
```

**Zig 版本必须锁 0.15.2**。

预期输出：

```
payload 2108 B, report map 283 B
wrote   out.bin (1050984 bytes)
sha256  e2e2405cc3818f244aad34b02e8ecb36b4d679268433765e02e4b1271ee0e9cf
```

与仓库内预置镜像 `data/bruce_pvt_xbox_square.EXPERIMENTAL-INVALID-SIGNATURE.bin` 的 SHA 一致。

> `build.py` 文档字符串里写的目标 SHA `e2d68112…` 是**上游原版**的值，本目录改过编码，
> 实际输出以上面的 `e2e2405c…` 为准。`build.py` 保持与 `src/` 完全一致，方便 diff。
