# gui.py

> 源码：`SPCConverter/src/gui.py`
> SHA256：`D070C0ED97266CBD6614ECB356EEFD884748D118B7E3138165FDE9CF04C37C39`
> 代码行数：984

## 职责与本轮合同

Existing converter UI and basic fill-identity action. Only explicitly generated identities carry automatic provenance; manually edited fields keep existing normalization. Output paths remain separate from logical IDs.

## 类型与方法

- `SongPackageTab`：源码第60行。
- `__init__`：源码第61行。
- `_var`：源码第82行。
- `lowercase_identity`：源码第86行。
- `_build`：源码第97行。
- `_initialize_game_install`：源码第343行。
- `_game_install_changed`：源码第368行。
- `refresh_pack_list`：源码第379行。
- `_selected_pack`：源码第438行。
- `_pack_for_export`：源码第441行。
- `create_pack`：源码第475行。
- `_reload_profiles`：源码第512行。
- `_profile_changed`：源码第540行。
- `reload_profiles`：源码第557行。
- `open_profile_file`：源码第560行。
- `browse`：源码第571行。
- `browse_diff`：源码第603行。
- `browse_background`：源码第611行。
- `fill_identity`：源码第619行。
- `_make_spec`：源码第632行。
- `export`：源码第729行。
- `worker`：源码第756行。
- `_poll_export`：源码第766行。
- `open_output`：源码第785行。
- `log`：源码第790行。
- `ConverterTab`：源码第795行。
- `__init__`：源码第796行。
- `_build`：源码第802行。
- `add_files`：源码第857行。
- `add_folder`：源码第863行。
- `add_paths`：源码第868行。
- `clear`：源码第875行。
- `browse_output`：源码第879行。
- `convert`：源码第884行。
- `worker`：源码第902行。
- `_poll`：源码第916行。
- `verify`：源码第932行。
- `log`：源码第941行。
- `re_safe`：源码第946行。
- `launch_gui`：源码第953行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
