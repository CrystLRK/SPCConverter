# build_release.py

> 源码：`src/new_app/build_release.py`
> SHA256：`070F9CE20638F1254853C3BBD68C8AA578009C864199F909C3F5F02AA61BBBD9`
> 代码行数：124

## 2026-12-17 发行包内置转换规则

compiler_tables 只读开发树三项规则，临时生成 _converter_rules，由 PyInstaller 将原始字节编入 PYZ，完成或失败均释放临时目录。检查原生依赖和内置规则，不允许发行目录出现 data 或 _internal/data。config_profiles.json 仍供用户编辑。构建开销限一次读取，运行时无需落地。成品核查按三表摘要及外置路径进行。

## 2026-12-17 导出 Falsum 工程

main 调用 PyInstaller 构建窗口版单目录程序。冻结 UnityPy、FMOD 及伴随数据，补充 soundfile 包元数据、_soundfile_data 原生库与 COPYING。requirements-build.txt 固定 NumPy 和 soundfile 版本。

以构建进程为生命周期，digest 逐一检查原生文件，读取 PYZ 验证三个导出模块和音频依赖。任一缺失终止，RELEASE_BUILD_CHECK.json 记录未启动成品。验证范围为归档和依赖，不覆盖实际窗口和编辑器播放。
