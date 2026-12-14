# existing_editor.py

> 源码：`src/new_app/existing_editor.py`
> SHA256：`D6EA8E3ADFDE1B7475D178AE72A495F8088ED7CBC59379BD8B448A92D769586C`
> 代码行数：348

save 仅在曲包的八类 visuals 接受 Crop。阶段目录内生成独立 PNG，提交前后检查原图摘要。复用原 publish 备份、冲突和回滚流程。非裁剪资源沿用原路径。

局部验证覆盖多语配置、多比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。

## 2026-12-14 本轮变更与验证

VISUALS 增加独立 backingImage，按多语路径与原保存事务提交。验证缺省不增图、覆盖失败回滚。
