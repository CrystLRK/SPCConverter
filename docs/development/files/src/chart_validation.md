# chart_validation.py

> 源码：`SPCConverter/src/chart_validation.py`
> SHA256：`4E958CA853DF34C03D30A65D77D0A9BB10C45D6728E77363D7F7F973690EF9B7`
> 代码行数：337

## Skynote 当前实现（2026-11-29）

仅明确 Skynote 标记的 type1 走独立天空几何校验，要求瞬时/Sky/同起止几何/正宽度，禁止其它标记混用。普通地键校验原样；线性导入期校验，无游戏帧任务。

## 类型、方法与配置入口

- `ChartValidationError`（第44行）
- `_fail`（第48行）
- `_integer`（第52行）
- `_finite`（第66行）
- `_group_flags`（第76行）
- `_fractions`（第98行）
- `_note_type`（第114行）
- `_validate_note`（第121行）
- `_validate_event`（第243行）
- `validate_standard_chart`（第282行）
