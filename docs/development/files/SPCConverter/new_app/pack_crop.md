# pack_crop.py

> 源码：`src/new_app/pack_crop.py`
> SHA256：`45754713D877D4F65D65A3DBF1F0626441121F2EE0A3BA358CEA0B52759F2932`
> 代码行数：94

Frame 以归一化中心和缩放表示视野。span、moved、box 限制取景不越界。按原版常见尺寸和几何生成四类斜边，蒙版最多八项，乘源图透明度。load_source 核对路径和摘要，按 EXIF 转正，预览限长边 1600，原图限 6400 万像素。save_crop 输出 8 位 RGBA PNG。

局部验证覆盖多语配置、双比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。
