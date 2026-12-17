# special_screen.py

> 源码：`src/new_app/backend/special_screen.py`
> SHA256：`2CC686E59D3FC3BD2049DFF0C14C7D8AAAED98945AE35DC30340540624CCE4D0`
> 代码行数：138

## 2026-12-17 发行包内置转换规则

模块初始化通过 rule_bytes 读取 screen，建立名称、编号和弃用项字典。解析参数、验证载荷、序列化沿用原逻辑，游戏更新不改变效果编号。无演出提取依赖，不重复读取磁盘。测试覆盖全部 91 个效果及停止、清除和未知效果拒绝。
