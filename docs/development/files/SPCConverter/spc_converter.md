# spc_converter.py

> 源码：`SPCConverter/src/spc_converter.py`
> SHA256：`91130D3372EA842D820529CC58B9020C8DB68D1D7E1BB63470CDEED72BC514F7`
> 代码行数：821

## 职责与本轮合同

Converter engine and CLI. Version 1.4.0; this change does not alter chart syntax, payloads, note/event conversion or decoding. Existing conversion/error/ASCII logging boundaries remain.

## 类型与方法

- `_configure_console`：源码第65行。
- `executable_dir`：源码第73行。
- `default_output_dir`：源码第79行。
- `detect_format`：源码第83行。
- `extract_v0_key`：源码第113行。
- `read_source`：源码第125行。
- `normalize_standard_json`：源码第144行。
- `choose_target_format`：源码第162行。
- `choose_target_key`：源码第168行。
- `target_path_for`：源码第180行。
- `_serialize_v0_with_key`：源码第184行。
- `_v0_roundtrip_check`：源码第195行。
- `_v1_roundtrip_check`：源码第223行。
- `_find_sidecar`：源码第237行。
- `_publish_outputs`：源码第249行。
- `convert_file`：源码第387行。
- `collect_inputs`：源码第550行。
- `make_unique_output`：源码第578行。
- `batch_convert`：源码第588行。
- `verify_path`：源码第628行。
- `_print_result`：源码第666行。
- `cli_main`：源码第678行。
- `interactive_console`：源码第780行。
- `main`：源码第814行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。

## 1.4.0版本合同

统一GUI标题、CLI --version与构建器派生Windows FileVersion/ProductVersion为1.4.0。仅版本标识更新，不改解析或序列化。测试输出记录实际1.4.0冻结CLI哈希、源谱和输出摘要。


## 2026-12-05 非主组TRACK初始化公共前端接线

用户已单独批准该直接关联文件加入04范围。convert_file在V1非raw分支调用同一initialize_timing_group_tracks，随后打包与原_v1_roundtrip_check及最终notes/events报告消费同一补齐后标准载荷；原数量与语义断言保持。raw V1重加密分支和主组保持。该变更不改Mod/游戏校验、编码格式或降低回读标准；JSON输入/非主组缺覆盖才插入现有type5并原warnings报告。Tests已复现旧前端数量失败，原入口修订后校验通过，输出与提案逐SHA一致。
