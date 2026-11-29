# build_release.py

> 源码：`SPCConverter/packaging/build_release.py`
> SHA256：`585D6C6931FF5FCA264EAEDCC24089147C8594DABD54A14BD055E6002190A5AA`
> 代码行数：80

## 职责与入口

`build(output, work)`沿既有GUI/CLI onedir布局构建新独立Release；VERSION通过AST读取，同源生成两EXE的Windows版本信息。命令行要求--output和--work；非空成品目录拒绝覆盖。

## 数据、状态、所有权

源码目录只读；PyInstaller中间文件归work，独立程序/ZIP/SHA归output。GUI/CLI各构建后合并公共_internal；只复制config_profiles、data、用户既有README和许可证，不含docs/tests/内部记录。源码README原字节保持，包内按既有CRLF合同写入。无原生游戏/网络/部署入口，不替换安装。

## 性能与失败

仅离线构建，不影响程序正常帧。依赖构建失败立即抛错，保留work日志，不自动重试或删除其它目录。验证包含冻结CLI版本/真实转换、GUI/CLI Windows版本资源、实际PYZ自动ID模块、文件布局和ZIP成员SHA；实机未验收不称稳定。
