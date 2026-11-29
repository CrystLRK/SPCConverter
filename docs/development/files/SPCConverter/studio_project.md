# studio_project.py

> 源码：`SPCConverter/src/studio_project.py`
> SHA256：`5D2A3B4C49A5D04A91AFABEE9766E6748081B24C0CEB9F2CCB0DA0688D03F9B8`
> 代码行数：638

## 职责与本轮合同

Load and validate Studio directory/manifest/ZIP. Automatic ID comes from existing if.id or original song folder; root-level ZIP uses archive stem, not the extraction folder. Automatic metadata errors do not block the existing manual workflow. Existing session leases own extraction lifetime.

## 类型与方法

- `StudioDifficulty`：源码第35行。
- `is_empty`：源码第47行。
- `rating`：源码第51行。
- `level_section_indicator`：源码第55行。
- `StudioProject`：源码第60行。
- `non_empty_difficulties`：源码第77行。
- `active`：源码第81行。
- `author_defaults`：源码第91行。
- `to_song_spec`：源码第110行。
- `StudioProjectSession`：源码第175行。
- `retain`：源码第185行。
- `release`：源码第191行。
- `close`：源码第203行。
- `locate_manifest`：源码第214行。
- `infer_internal_code`：源码第230行。
- `validate_internal_code`：源码第235行。
- `rating_fields`：源码第244行。
- `chart_names`：源码第255行。
- `find_chart_name_conflicts`：源码第260行。
- `load_studio_project`：源码第291行。
- `load_studio_source`：源码第299行。
- `_load_studio_manifest`：源码第346行。
- `_extract_studio_archive`：源码第465行。
- `_required_text`：源码第518行。
- `_optional_text`：源码第529行。
- `_resolve_project_path`：源码第534行。
- `_resolve_project_audio`：源码第574行。
- `_resolve_optional_project_path`：源码第601行。
- `_bounded_int`：源码第621行。
- `_finite_number`：源码第631行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
