# song_package.py

> 源码：`SPCConverter/src/song_package.py`
> SHA256：`882D3A0D2EA1BEA627E205D81DCBA07B87B104AB1FCDCDDC40CD0CA39E7EE6A5`
> 代码行数：1077

## 职责与本轮合同

Existing package transaction and media conversion. Only explicit automatic_id preserves logical metadata through normalization/template/publication; manual callers, lowercase physical names, true parser keys and rollback remain unchanged. Read back the published logical ID exactly.

## 类型与方法

- `_safe_stem`：源码第61行。
- `_safe_folder`：源码第68行。
- `_normalized_song_spec`：源码第75行。
- `physical_chart_names`：源码第92行。
- `_unique_backup`：源码第99行。
- `_write_placeholder_png`：源码第109行。
- `chunk`：源码第123行。
- `_copy_jacket`：源码第140行。
- `_copy_background`：源码第160行。
- `_copy_song_background`：源码第172行。
- `_audio_suffix`：源码第184行。
- `_song_schema_values`：源码第198行。
- `_pack_config`：源码第257行。
- `_audio_duration`：源码第285行。
- `_profile_context`：源码第307行。
- `_config_file_name`：源码第426行。
- `create_pack_folder`：源码第433行。
- `ensure_default_pack`：源码第493行。
- `build_config`：源码第517行。
- `_validate_export_spec`：源码第544行。
- `export_song_folder`：源码第606行。
- `export_song_package`：源码第627行。
- `_export_song`：源码第659行。
- `_prepare_lowercase_merge`：源码第888行。
- `_validate_song_publication`：源码第953行。
- `_merge_song_config`：源码第1019行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
