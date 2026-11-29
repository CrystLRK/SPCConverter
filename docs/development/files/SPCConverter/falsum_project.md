# falsum_project.py

> 源码：`SPCConverter/src/falsum_project.py`
> SHA256：`104EC85E6CE5297125A0BDF0BF239BCF91F9382FF4FF0BEA051A79AA8AC7ECE8`
> 代码行数：337

## 职责与本轮合同

Validate/extract Falsum with existing bounded archive checks and leases. Only automatic songId reading preserves the raw value; absent/blank uses the original archive stem. Chart/audio parsing and manual workflows are unchanged.

## 类型与方法

- `FalsumSession`：源码第34行。
- `locate_falsum`：源码第39行。
- `load_falsum_project`：源码第62行。
- `_validated_members`：源码第220行。
- `_extract_members`：源码第247行。
- `_find_member`：源码第266行。
- `_member_path`：源码第275行。
- `_resolve_background`：源码第291行。
- `_required_text`：源码第313行。
- `_text`：源码第320行。
- `_nested_text`：源码第325行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
