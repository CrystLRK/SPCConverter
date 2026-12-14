# existing_gui.py

> 源码：`src/new_app/existing_gui.py`
> SHA256：`FB4E7EB0DA159CA33E664821F3FC510302219CC6E1EAB384FFDAE637943F375A`
> 代码行数：247

ExistingWindow 仅给曲包 visuals 图片位挂裁剪与路径监听。预览读取草稿，替换路径和清空移除对应取景。提交时捕获不可变 Crop，保存失败保留草稿，窗口销毁时移除 trace。多语言逐项勾选，不修改未选项。

局部验证覆盖多语配置、双比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。
