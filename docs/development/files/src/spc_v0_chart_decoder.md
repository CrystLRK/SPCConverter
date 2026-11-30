# spc_v0_chart_decoder.py

> 源码：`SPCConverter/src/spc_v0_chart_decoder.py`
> SHA256：`8E5DA245246A39257C89A9598ABAE226E9D2FD65729E990D7040428EA487D0A2`
> 代码行数：1590

## Skynote 当前实现（2026-11-29）

新增四参 skynote 文本解析，type1/Sky/0x04000000 保存天空几何；每次解析局部状态，沿既有 timinggroup 标记编码。不是旧3D开关。校验分母/宽度/时长，旧语句分支不变；测试映射 test_skynote.py。

## 类型、方法与配置入口

- `NoteType`（第21行）
- `FlickDirection`（第28行）
- `SkyAreaEase`（第32行）
- `EventType`（第37行）
- `round_ms`（第107行）
- `LaneStatusFlag`（第114行）
- `Note`（第120行）
- `Event`（第158行）
- `read_file`（第197行）
- `write_json`（第213行）
- `read_spc_v0_chart`（第218行）
- `to_dict`（第135行）
- `to_dict`（第171行）
- `_warn`（第219行）
- `active_line`（第263行）
- `container_note`（第273行）
- `emit_group_angles`（第290行）
- `split_top_level`（第317行）
- `_q`（第894行）
- `parse_mode`（第967行）

## 2026-11-30 本轮变更

新增Skynote四参/六参独立标记合同：六参#config门禁、高度[center,y,width,y]、0x0C000000；四参原样保持。对应解析/验证/规范化往返，普通音符保持。新增语义仅本轮新Skynote/Arcaea目标，待单独离线测试；原生前仍转单Tap，内存无新增逐帧IO。

## 2026-11-30 本轮变更

交付前按仓库文本合同规范化换行并重新绑定源码SHA/行数，逻辑不变；此前各项结论保留，待最终构建与冻结输入核对。
