# rule_data.py

> 源码：`src/new_app/backend/rule_data.py`
> SHA256：`465D2C5EF016FFC10EF95F68EF891225AD0BDD458E949BD6DB5D7AF5A84D7734`
> 代码行数：17

## 2026-12-17 发行包内置转换规则

INPUTS 是构建与开发模式共用的三项清单。源码运行从相邻开发数据目录读取，冻结应用从 PYZ 的 _converter_rules 返回同名 bytes，不搜索游戏、不写缓存。构建缺项即失败，运行不回退外置目录。测试核对三份 SHA 和禁用目录后的调用。
