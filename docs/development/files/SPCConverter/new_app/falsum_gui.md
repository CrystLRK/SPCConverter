# falsum_gui.py

> 源码：`src/new_app/falsum_gui.py`
> SHA256：`57370A1A2B5F3EACE4332CF7A25C809DEB9A476147FD6983D2B35DCE254E881D`
> 代码行数：230

## 2026-12-17 导出 Falsum 工程

ExportWindow.reload 切换官方与自制数据源并交给 App.run_job。filter 按曲包与关键字更新可见行，select_all 只选择可见行。nearby_library 查找相邻背景库，用户可以覆盖该选择。

start 在 Tk 主线程取得目标、选曲和难度快照，工作线程通过队列发布进度。poll 只在导出时每 100 毫秒运行，结束回调注销并 reset。close 在写出期间请求完成当前歌曲后停止，空闲时销毁窗口。不开常驻资源监视器。

静态核对控件回调和任务所有权。窗口布局、选择、关闭与打开报告待用户测试。
