# spc_semantic.py

> 源码：`SPCConverter/src/spc_semantic.py`
> SHA256：`2D074CF9045B71D6E9C986775A0880DBF681221FB2098A6B8911E632042D10CD`
> 代码行数：577

## Skynote 当前实现（2026-11-29）

语义明文输出优先识别 Skynote type1 标记，用最小公共分母保存精确中心/宽度，JSON/ICP1往返保留flags和timinggroup。普通Tap/Bomb/Flick分支保持，输出期有界整数运算。

## 类型、方法与配置入口

- `_num`（第70行）
- `_raw_group`（第79行）
- `_split_group`（第83行）
- `_fraction`（第95行）
- `_effective_flags`（第105行）
- `_note_semantic`（第134行）
- `_event_semantic`（第176行）
- `_float32`（第203行）
- `_group_timelines`（第208行）
- `_group_speed_series`（第242行）
- `semantic_digest`（第247行）
- `_v0_note_lines`（第286行）
- `serialize_v0_semantic`（第452行）
- `note_key`（第510行）
