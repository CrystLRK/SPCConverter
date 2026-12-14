# import_service.py

> 源码：`src/new_app/import_service.py`
> SHA256：`8881F079399EEA483CF482A945157F630E66089CDDC92FF39531D60781FEED3A`
> 代码行数：162

## 2026-12-14 自制评级

read_import_edits 捕获勾选行，DifficultyEdit 将定数传给 import_project 与 DifficultyInput，未选槽不产生输入。

静态核对范围为四槽元数据、默认关闭与新手打收录的相关调用。无每帧整库排序，无原生历史回填。未运行游戏或打包器。
