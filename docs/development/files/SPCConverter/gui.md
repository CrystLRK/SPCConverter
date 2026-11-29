# gui.py

> 源码：`SPCConverter/src/gui.py`
> SHA256：`5E602330336D3F0D8CBBF556AB16DFB2420D9AE99B07DB8C50F6759C957DECA7`
> 代码行数：970

## 职责与拆分性质

只把ScrollFrame改为兼容导入；SongPackageTab、参数快照与后台流程原样保持。

本轮仅源文件组织和兼容导入，不改业务方法/完整类型token，不新增配置、运行时依赖、原生入口或发行组件。当前物理候选位于output/candidates/20261129_code_split/source。

## 类型与方法

- `SongPackageTab`：源码第59行。
- `ConverterTab`：源码第781行。
- `re_safe`：源码第932行。
- `launch_gui`：源码第939行。
- `__init__`：源码第60行。
- `_var`：源码第79行。
- `_build`：源码第90行。
- `_initialize_game_install`：源码第336行。
- `_game_install_changed`：源码第361行。
- `refresh_pack_list`：源码第372行。
- `_selected_pack`：源码第431行。
- `_pack_for_export`：源码第434行。
- `create_pack`：源码第468行。
- `_reload_profiles`：源码第505行。
- `_profile_changed`：源码第533行。
- `reload_profiles`：源码第550行。
- `open_profile_file`：源码第553行。
- `browse`：源码第564行。
- `browse_diff`：源码第596行。
- `browse_background`：源码第604行。
- `fill_identity`：源码第612行。
- `_make_spec`：源码第624行。
- `export`：源码第715行。
- `_poll_export`：源码第752行。
- `open_output`：源码第771行。
- `log`：源码第776行。
- `__init__`：源码第782行。
- `_build`：源码第788行。
- `add_files`：源码第843行。
- `add_folder`：源码第849行。
- `add_paths`：源码第854行。
- `clear`：源码第861行。
- `browse_output`：源码第865行。
- `convert`：源码第870行。
- `_poll`：源码第902行。
- `verify`：源码第918行。
- `log`：源码第927行。
- `worker`：源码第742行。
- `worker`：源码第888行。
- `lowercase_identity`：源码第83行。

## 生命周期、所有权与原生访问

同原实现。Mod完整类型的私有字段、初始化、Harmony属性及原生临时写入/恢复保持一个所有者；未增删Hook。Converter模型只在模块导入/对象构造时使用，控件由原窗口拥有；媒体、临时目录、后台会话和发布事务没有移动。

## 性能和失败边界

原方法体/算法保持，不新增帧路径、扫描、图复制或第三方依赖。新增Python模块仅一次导入；错误类型由旧路径转出相同对象。失败/退出仍走原流程，不添加独立清理器。

## 对应验证与回退

output/analysis/code_split_20261129中的Roslyn源码token双条件比对、双加载器构建/解析后IL比较、Python AST/身份/pickle比对及既有回归。发行文件只读保留，不以候选重编译哈希相同作为保持行为的证据。回退使用本轮before完整快照与原稳定标签；实机由用户自行验收。
