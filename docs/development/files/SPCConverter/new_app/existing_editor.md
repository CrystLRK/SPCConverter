# existing_editor.py

> 源码：`src/new_app/existing_editor.py`
> SHA256：`0390D22F6310AD80D2033516242DFD270405F2272D6D22473F1F6967230F63C1`
> 代码行数：348

save 仅在曲包的七类 visuals 接受 Crop。阶段目录内生成独立 PNG，提交前后检查原图摘要。复用原 publish 备份、冲突和回滚流程。非裁剪资源沿用原路径。

局部验证覆盖多语配置、双比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。
