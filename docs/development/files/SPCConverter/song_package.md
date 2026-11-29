# song_package.py

> 源码：`SPCConverter/src/song_package.py`
> SHA256：`BDBF10AB60A7CC64E2FA6C5DE1381241A95E01D31E2EA005504514980A954E34`
> 代码行数：1056

## 职责与拆分性质

只把原歌曲合同及默认常量改为兼容导入；发布/回滚/小写语义保持。

本轮仅源文件组织和兼容导入，不改业务方法/完整类型token，不新增配置、运行时依赖、原生入口或发行组件。当前物理候选位于output/candidates/20261129_code_split/source。

## 类型与方法

- `_safe_stem`：源码第60行。
- `_safe_folder`：源码第67行。
- `_normalized_song_spec`：源码第74行。
- `_unique_backup`：源码第86行。
- `_write_placeholder_png`：源码第96行。
- `_copy_jacket`：源码第127行。
- `_copy_background`：源码第147行。
- `_copy_song_background`：源码第159行。
- `_audio_suffix`：源码第171行。
- `_song_schema_values`：源码第185行。
- `_pack_config`：源码第243行。
- `_audio_duration`：源码第271行。
- `_profile_context`：源码第293行。
- `_config_file_name`：源码第412行。
- `create_pack_folder`：源码第419行。
- `ensure_default_pack`：源码第479行。
- `build_config`：源码第503行。
- `_validate_export_spec`：源码第530行。
- `export_song_folder`：源码第592行。
- `export_song_package`：源码第613行。
- `_export_song`：源码第645行。
- `_prepare_lowercase_merge`：源码第874行。
- `_validate_song_publication`：源码第939行。
- `_merge_song_config`：源码第998行。
- `chunk`：源码第110行。

## 生命周期、所有权与原生访问

同原实现。Mod完整类型的私有字段、初始化、Harmony属性及原生临时写入/恢复保持一个所有者；未增删Hook。Converter模型只在模块导入/对象构造时使用，控件由原窗口拥有；媒体、临时目录、后台会话和发布事务没有移动。

## 性能和失败边界

原方法体/算法保持，不新增帧路径、扫描、图复制或第三方依赖。新增Python模块仅一次导入；错误类型由旧路径转出相同对象。失败/退出仍走原流程，不添加独立清理器。

## 对应验证与回退

output/analysis/code_split_20261129中的Roslyn源码token双条件比对、双加载器构建/解析后IL比较、Python AST/身份/pickle比对及既有回归。发行文件只读保留，不以候选重编译哈希相同作为保持行为的证据。回退使用本轮before完整快照与原稳定标签；实机由用户自行验收。
