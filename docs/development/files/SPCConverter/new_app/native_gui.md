# native_gui.py

> 源码：`src/new_app/native_gui.py`
> SHA256：`DE49571804F5A2762B644D09E740CD74E0E2B6DC5A6C31F36E6CCB0898FDD31E`
> 代码行数：689

## 2026-12-18 NEW 2.1.0 时间组初速

App.run_job 在工作线程设置本任务的 timing_warnings 并在 finally 恢复。poll 在主线程写 demo.log，日志不可写不改变操作结果。读工程在状态栏显示数量，ImportWindow 和 ConverterWindow 复用完成提示。默认回调仍接收单一结果。

## 2026-12-17 导出 Falsum 工程

App.tools_menu 注册「导出 Falsum 工程」。App.export_falsum 在忙碌时退出，未选游戏时走 choose_game，正常时按需载入 ExportWindow。弹窗使用现有 dialog 和当前 LibraryService，未更改导入、编辑、成绩和启动逻辑。

后台执行和回调归 App.run_job 与 poll，主线程更新控件。局部核对菜单和任务释放路径，窗口交互由用户验收。

## 2026-12-14 自制评级

ImportWindow 的各档输入随 diff_fields 由 snapshot 传递，空值不使用 Rating 自动补齐。

静态核对范围为四槽元数据、默认关闭与新手打收录的相关调用。无每帧整库排序，无原生历史回填。未运行游戏或打包器。
