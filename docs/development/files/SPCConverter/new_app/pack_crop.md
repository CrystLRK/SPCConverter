# pack_crop.py

> 源码：`src/new_app/pack_crop.py`
> SHA256：`C5E149CB7A4A7BC29A493CBFF3520B446484C83BF289AA21505B899C18F2D4BC`
> 代码行数：151

Frame 以归一化中心和缩放表示视野。span、moved、box 限制取景不越界。按原版常见尺寸和几何生成四类斜边，蒙版最多八项，乘源图透明度。load_source 核对路径和摘要，按 EXIF 转正，预览限长边 1600，原图限 6400 万像素。save_crop 输出 8 位 RGBA PNG。

局部验证覆盖多语配置、多比例边界、透明度和事务恢复。窗口操作及实际显示须用户验收。

## 2026-12-14 本轮变更与验证

ratio 与 render 分开显示比例和输出尺寸，大卡 92∶37，背景 72∶31。backing_effects 仅对背板用固定缩略图估计亮度和模糊，保留透明度。验证圆形比例、暗图及关闭效果。
