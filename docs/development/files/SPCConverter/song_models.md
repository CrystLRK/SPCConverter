# song_models.py

> 源码：`SPCConverter/src/song_models.py`
> SHA256：`2583681859B654AF15C59D1720A9DBCA31D668C598E6BFA79F9F7B726217353E`
> 代码行数：77

## 职责与本轮合同

Song package DTOs. Optional automatic_id defaults to None; existing manual callers and legacy song_package class aliases stay valid. AutomaticSongId is immutable and is captured with the export arguments.

## 类型与方法

- `DifficultyInput`：源码第11行。
- `SongPackageSpec`：源码第22行。
- `ExportResult`：源码第59行。

## 生命周期、所有权与原生边界

仅Converter；无游戏原生调用。自动身份随当前工程/参数快照传递；取消、重读及项目切换撤销界面来源标记。ZIP/Falsum临时源仍由原会话租约持有。手动调用不进入自动分支；只读元数据不写作者源。

## 性能、失败与验证

自动ID工作仅在读取/填充时进行，无持续扫描或逐音符增量。发布仍由原事务拥有；物理名冲突拒绝覆盖其它逻辑身份。验证见本地自动ID I01—I09用例、既有Converter回归和冻结GUI/CLI核验；实机未通过前不称稳定。
