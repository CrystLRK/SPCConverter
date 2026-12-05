# chart_validation.py

> 源码：`SPCConverter/src/chart_validation.py`
> SHA256：`8773CEF887F830D534FB3839F0A9CB5506015CC47C6BF44BD9A3AF10E3847013`
> 代码行数：381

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


<!-- initialization-v1-start -->
## 非主组首音符TRACK初始化（2026-12-05）

非主时间组初始化采用首实际物件规则：原文本解析在BPM/TRACK展平前检查真实TRACK，首音符同刻或更早缺TRACK则在该刻补1并原warn；保留后续、0/负/同刻原TRACK与全部BPM，空组不补，主组保持。原chart_validation.initialize_timing_group_tracks只对已展平有效type5缺覆盖的组幂等补齐，pack_chart先原域验证再补齐，浅复制事件列表不改调用者；Line/Arc/3DFlick容器算物件，其它语句载体不算。冻结副本仅移植本轮差异，保留原日志及非目标AST。语义变更后所有可信源双格式分代重转、既有缺源豁免保留，退出态白名单导入。

源码 `src/chart_validation.py`：`8773CEF887F830D534FB3839F0A9CB5506015CC47C6BF44BD9A3AF10E3847013`，381行。
<!-- initialization-v1-end -->


<!-- initialization-v1-chart_validation.py-start -->
## 非主组首音符TRACK初始化（2026-12-05）

非主时间组初始化采用首实际物件规则：原文本解析在BPM/TRACK展平前检查真实TRACK，首音符同刻或更早缺TRACK则在该刻补1并原warn；保留后续、0/负/同刻原TRACK与全部BPM，空组不补，主组保持。原chart_validation.initialize_timing_group_tracks只对已展平有效type5缺覆盖的组幂等补齐，pack_chart先原域验证再补齐，浅复制事件列表不改调用者；Line/Arc/3DFlick容器算物件，其它语句载体不算。冻结副本仅移植本轮差异，保留原日志及非目标AST。语义变更后所有可信源双格式分代重转、既有缺源豁免保留，退出态白名单导入。

源码 `src/chart_validation.py`：`8773CEF887F830D534FB3839F0A9CB5506015CC47C6BF44BD9A3AF10E3847013`，381行。
<!-- initialization-v1-chart_validation.py-end -->


<!-- initialization-v1-chart_packer.py-start -->
## 非主组首音符TRACK初始化（2026-12-05）

非主时间组初始化采用首实际物件规则：原文本解析在BPM/TRACK展平前检查真实TRACK，首音符同刻或更早缺TRACK则在该刻补1并原warn；保留后续、0/负/同刻原TRACK与全部BPM，空组不补，主组保持。原chart_validation.initialize_timing_group_tracks只对已展平有效type5缺覆盖的组幂等补齐，pack_chart先原域验证再补齐，浅复制事件列表不改调用者；Line/Arc/3DFlick容器算物件，其它语句载体不算。冻结副本仅移植本轮差异，保留原日志及非目标AST。语义变更后所有可信源双格式分代重转、既有缺源豁免保留，退出态白名单导入。

源码 `src/chart_packer.py`：`82C405396E9BE3C911846964DE1AC13CD9AEDEF6E2EF94764FC7030E120FA7BC`，263行。
<!-- initialization-v1-chart_packer.py-end -->
