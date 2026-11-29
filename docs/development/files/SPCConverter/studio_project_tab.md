# studio_project_tab.py

> 源码：`SPCConverter/src/studio_project_tab.py`
> SHA256：`F345F497F81AD4EAA0AC8F32126D7487DE0811DD604BE74F33496E6E93B20125`
> 代码行数：839

## 职责与本轮合同

Studio/Falsum UI automatic ID provenance. Programmatic auto-fill preserves the exact value; user edits revoke automatic provenance and restore manual validation. Export arguments are captured before starting the worker; old tasks do not overwrite another project.

## 类型与方法

- `StudioProjectTab`：源码第37行。
- `__init__`：源码第52行。
- `_reload_profiles`：源码第64行。
- `_profile_changed`：源码第68行。
- `_build`：源码第71行。
- `choose_project_folder`：源码第332行。
- `choose_project_manifest`：源码第340行。
- `choose_difficulty_background`：源码第349行。
- `_load_project_from_path`：源码第360行。
- `_choose_discovered_audio`：源码第369行。
- `accept`：源码第413行。
- `cancel`：源码第419行。
- `_replace_source_session`：源码第439行。
- `_on_destroy`：源码第448行。
- `load_project`：源码第455行。
- `_apply_project`：源码第482行。
- `_update_code_hint`：源码第541行。
- `_edited_spec`：源码第565行。
- `start_export`：源码第648行。
- `worker`：源码第747行。
- `_poll_export`：源码第775行。
- `_confirm_game_import`：源码第798行。
- `_importable_slots`：源码第823行。
- `open_standalone_output`：源码第836行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
