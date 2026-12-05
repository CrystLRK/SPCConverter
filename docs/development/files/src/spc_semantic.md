# spc_semantic.py

> 源码：`SPCConverter/src/spc_semantic.py`
> SHA256：`DC8D696D31C5489080403CB0F9E5AEF91AF0FC734EA67DCE9D56EBAB3BDE442F`
> 代码行数：584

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

## 2026-11-30 本轮变更

新增Skynote四参/六参独立标记合同：六参#config门禁、高度[center,y,width,y]、0x0C000000；四参原样保持。对应解析/验证/规范化往返，普通音符保持。新增语义仅本轮新Skynote/Arcaea目标，待单独离线测试；原生前仍转单Tap，内存无新增逐帧IO。

## 2026-11-30 本轮变更

交付前按仓库文本合同规范化换行并重新绑定源码SHA/行数，逻辑不变；此前各项结论保留，待最终构建与冻结输入核对。


<!-- glow-v2-current-start -->
## 本轮glow同代修订（2026-12-05）

SETCOLOR参数显示名统一glow，语义代次glow-fill-alpha-v2。布尔位置、魔数、RGBA编码与line/skyarea目标编码保持，旧edgeglow位置参数仍接受并按同一新语义解释。glow关闭移除表面纹理/边光，Alpha覆写填充的绘制由同代Mod/编辑器负责；转换器不得仅重命名后宣称新视觉已验。必须从可信源重转游戏/Falsum两套，新输出持续禁3D；源谱/工具身份、成员SHA、缺源既有豁免与实际原生读取分别记录。

- `src/spc_semantic.py`：`DC8D696D31C5489080403CB0F9E5AEF91AF0FC734EA67DCE9D56EBAB3BDE442F`，584行。
<!-- glow-v2-current-end -->
