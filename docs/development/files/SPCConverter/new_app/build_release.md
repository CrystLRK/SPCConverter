# build_release.py

> 源码：`src/new_app/build_release.py`
> SHA256：`658E0E6974BDE7C83419B814549F062195B7D406327B5FD9B0BC985C9FCDD8EF`
> 代码行数：100

## 2026-12-17 导出 Falsum 工程

main 调用 PyInstaller 构建窗口版单目录程序。冻结 UnityPy、FMOD 及伴随数据，补充 soundfile 包元数据、_soundfile_data 原生库与 COPYING。requirements-build.txt 固定 NumPy 和 soundfile 版本。

以构建进程为生命周期，digest 逐一检查原生文件，读取 PYZ 验证三个导出模块和音频依赖。任一缺失终止，RELEASE_BUILD_CHECK.json 记录未启动成品。验证范围为归档和依赖，不覆盖实际窗口和编辑器播放。
