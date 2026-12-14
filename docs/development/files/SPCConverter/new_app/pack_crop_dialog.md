# pack_crop_dialog.py

> 源码：`src/new_app/pack_crop_dialog.py`
> SHA256：`C022514C9FF8FEB3A6EF430F3AFFCD3D22443318F7CDDF859D1D019A8F063070`
> 代码行数：249

PackCropDialog 复用 dialog 与 LocalWheel。两种比例独立保存取景，同一比例按目标角色预览。拖动、滚轮与滑块只合并刷新缩略图，应用只回传选中的 Crop。关闭取消重绘并交还父窗焦点。

局部验证覆盖多语配置、多比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。

## 2026-12-14 本轮变更与验证

取景按四种显示比例独立保存。switch 仅在背板显示暗化和虚化，关闭、恢复、取消均保留原事务边界。验证单选与同步。
