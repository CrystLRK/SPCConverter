# falsum_export.py

> 源码：`src/new_app/falsum_export.py`
> SHA256：`11FDA1FA977B893378A02A6C59B8626F11BF8E63089051C109C114510C9CC7F2`
> 代码行数：273

## 2026-12-17 导出 Falsum 工程

export_batch 拒绝游戏目录内输出，每首调用 export_song 在目标卷暂存。chart_files 逐档读取谱面与配套文件，to_text 恢复声明顺序并以语义摘要回读。档位异常写报告，无可用档则放弃该首。choose_background 只写背景名，audio_files 校验 Vorbis 采样数，必要时分块转码。cover 输出 PNG。

工程与报告经 publish 独立编号，完成校验后才发布。临时目录由上下文清理，停止在歌曲间生效。每次仅处理一首，限制谱面、音频和清单大小。原版与自制目录只读，无写回入口。

六首 21 档回读、坏档、冲突、取消、资源越界、配置变化和元数据回读已测。两档 setcolor 的编辑器完整解析需要 Unity 宿主。
