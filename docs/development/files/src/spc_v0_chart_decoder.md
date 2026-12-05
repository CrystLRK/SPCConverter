# spc_v0_chart_decoder.py

> 源码：`SPCConverter/src/spc_v0_chart_decoder.py`
> SHA256：`B47FE412DAC2F4536071284E884DBAB26B1F13CC4F957F50FC866FD276057A8F`
> 代码行数：1569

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


<!-- glow-v2-current-start -->
## 本轮glow同代修订（2026-12-05）

SETCOLOR参数显示名统一glow，语义代次glow-fill-alpha-v2。布尔位置、魔数、RGBA编码与line/skyarea目标编码保持，旧edgeglow位置参数仍接受并按同一新语义解释。glow关闭移除表面纹理/边光，Alpha覆写填充的绘制由同代Mod/编辑器负责；转换器不得仅重命名后宣称新视觉已验。必须从可信源重转游戏/Falsum两套，新输出持续禁3D；源谱/工具身份、成员SHA、缺源既有豁免与实际原生读取分别记录。

- `src/spc_v0_chart_decoder.py`：`EEB5A7FF694821681DFB5F2C8C849FEBAE5E562B56A7B3354608A6137D097092`，1590行。
<!-- glow-v2-current-end -->


<!-- initialization-v1-start -->
## 非主组首音符TRACK初始化（2026-12-05）

非主时间组初始化采用首实际物件规则：原文本解析在BPM/TRACK展平前检查真实TRACK，首音符同刻或更早缺TRACK则在该刻补1并原warn；保留后续、0/负/同刻原TRACK与全部BPM，空组不补，主组保持。原chart_validation.initialize_timing_group_tracks只对已展平有效type5缺覆盖的组幂等补齐，pack_chart先原域验证再补齐，浅复制事件列表不改调用者；Line/Arc/3DFlick容器算物件，其它语句载体不算。冻结副本仅移植本轮差异，保留原日志及非目标AST。语义变更后所有可信源双格式分代重转、既有缺源豁免保留，退出态白名单导入。

源码 `src/spc_v0_chart_decoder.py`：`B47FE412DAC2F4536071284E884DBAB26B1F13CC4F957F50FC866FD276057A8F`，1569行。
<!-- initialization-v1-end -->


<!-- initialization-v1-spc_v0_chart_decoder.py-start -->
## 非主组首音符TRACK初始化（2026-12-05）

非主时间组初始化采用首实际物件规则：原文本解析在BPM/TRACK展平前检查真实TRACK，首音符同刻或更早缺TRACK则在该刻补1并原warn；保留后续、0/负/同刻原TRACK与全部BPM，空组不补，主组保持。原chart_validation.initialize_timing_group_tracks只对已展平有效type5缺覆盖的组幂等补齐，pack_chart先原域验证再补齐，浅复制事件列表不改调用者；Line/Arc/3DFlick容器算物件，其它语句载体不算。冻结副本仅移植本轮差异，保留原日志及非目标AST。语义变更后所有可信源双格式分代重转、既有缺源豁免保留，退出态白名单导入。

源码 `src/spc_v0_chart_decoder.py`：`B47FE412DAC2F4536071284E884DBAB26B1F13CC4F957F50FC866FD276057A8F`，1569行。
<!-- initialization-v1-spc_v0_chart_decoder.py-end -->
