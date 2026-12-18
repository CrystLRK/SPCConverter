# spc_v0_chart_decoder.py

> 源码：`src/new_app/backend/spc_v0_chart_decoder.py`
> SHA256：`9CC37AFE3B78AE798C927559D925B38FFF8CE18835B987C996C6E5B07009F4DD`
> 代码行数：1652

## 2026-12-18 NEW 2.1.0 时间组初速

read_spc_v0_chart 以实际组号和毫秒比较首物件与首条局部 TRACK 或 BPM。两者都晚或均缺时仅在首音时补一次 track(t,1)。主组、空组、演出控制不触发。LIN、ARC、FL3 从高字还原时间组，剥离模式位。沿用 type 5 合成和排序，未写 BPM 时 groupBpm 为 0。
