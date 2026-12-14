# pack_crop_dialog.py

> 源码：`src/new_app/pack_crop_dialog.py`
> SHA256：`9FC0D151C8765626FB838DD2DF8B1DDAB5AC1D6B3EA9BB1E157EF1C991AEBA52`
> 代码行数：219

PackCropDialog 复用 dialog 与 LocalWheel。两种比例独立保存取景，同一比例按目标角色预览。拖动、滚轮与滑块只合并刷新缩略图，应用只回传选中的 Crop。关闭取消重绘并交还父窗焦点。

局部验证覆盖多语配置、双比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。
