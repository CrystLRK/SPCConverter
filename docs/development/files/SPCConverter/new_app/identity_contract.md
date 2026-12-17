# identity_contract.py

> 源码：`src/new_app/identity_contract.py`
> SHA256：`079428AE8B9CD395A9FC0D345E255CD07C33FF5A6B53031C865C6D5BDE854D13`
> 代码行数：38

## 2026-12-17 发行包内置转换规则

模块载入时从 rule_data 获取 ordinal 映射，JSON 键按原规则转整数。ordinal 的字符比较、base_name、valid_id 和文件夹命名逻辑保持。曲包扫描、覆盖匹配、编辑与成绩迁移共享单份映射，不访问游戏。测试覆盖 1448 项和大小写边界、模拟成绩迁移。
