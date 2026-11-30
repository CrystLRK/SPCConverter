# chart_validation.py

> 源码：`SPCConverter/src/chart_validation.py`
> SHA256：`69F2171CADAACC841575C22BB8654A8935AE3499AC72FF31BDE05B0A6C6953D0`
> 代码行数：342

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

## 2026-11-30 本轮变更

新增Skynote四参/六参独立标记合同：六参#config门禁、高度[center,y,width,y]、0x0C000000；四参原样保持。对应解析/验证/规范化往返，普通音符保持。新增语义仅本轮新Skynote/Arcaea目标，待单独离线测试；原生前仍转单Tap，内存无新增逐帧IO。

## 2026-11-30 本轮变更

交付前按仓库文本合同规范化换行并重新绑定源码SHA/行数，逻辑不变；此前各项结论保留，待最终构建与冻结输入核对。
