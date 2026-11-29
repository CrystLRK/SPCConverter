# automatic_ids.py

> 源码：`SPCConverter/src/automatic_ids.py`
> SHA256：`15C20944E437B1C4C3EDF1658A4641883CA9AD1BFDE935652E4151EB5CD539B5`
> 代码行数：99

## 职责与本轮合同

CustomSong-compatible nonblank logical ID; immutable value/source result; relaxed if metadata JSON; no case/whitespace/Unicode normalization. IDs never become paths in this module.

## 类型与方法

- `validate_automatic_id`：源码第10行。
- `AutomaticSongId`：源码第22行。
- `__post_init__`：源码第26行。
- `matches`：源码第29行。
- `_configuration_json`：源码第33行。
- `directory_automatic_id`：源码第92行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
