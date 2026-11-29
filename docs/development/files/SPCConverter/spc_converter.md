# spc_converter.py

> 源码：`SPCConverter/src/spc_converter.py`
> SHA256：`E3625992CE0229EC018E93AC63AFBA6B1BD289D792C7953B156A407FDFFDEC83`
> 代码行数：819

## 职责与拆分性质

只把原数据/错误类型与类型别名改为兼容导入；所有业务函数保持。

本轮仅源文件组织和兼容导入，不改业务方法/完整类型token，不新增配置、运行时依赖、原生入口或发行组件。当前物理候选位于output/candidates/20261129_code_split/source。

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

## 生命周期、所有权与原生访问

同原实现。Mod完整类型的私有字段、初始化、Harmony属性及原生临时写入/恢复保持一个所有者；未增删Hook。Converter模型只在模块导入/对象构造时使用，控件由原窗口拥有；媒体、临时目录、后台会话和发布事务没有移动。

## 性能和失败边界

原方法体/算法保持，不新增帧路径、扫描、图复制或第三方依赖。新增Python模块仅一次导入；错误类型由旧路径转出相同对象。失败/退出仍走原流程，不添加独立清理器。

## 对应验证与回退

output/analysis/code_split_20261129中的Roslyn源码token双条件比对、双加载器构建/解析后IL比较、Python AST/身份/pickle比对及既有回归。发行文件只读保留，不以候选重编译哈希相同作为保持行为的证据。回退使用本轮before完整快照与原稳定标签；实机由用户自行验收。
