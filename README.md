# SPCConverter

SPCConverter 是适配 [InFalsusExtension](https://github.com/CrystLRK/InFalsusExtension) 的 Windows 自制歌曲导入、导出和曲库管理工具。本页适用于 **SPCConverter NEW 系列** 版本。

## 主要功能

- 单首或批量导入 In Falsus Studio 工程、Falsum 歌曲包和已有 `if` 的歌曲。
- 导入 ZIP 曲包。每次处理一首歌曲，大曲包按实际可用磁盘空间处理。
- 将歌曲导入游戏曲包，或导出为独立歌曲文件夹。
- 管理曲包和歌曲，编辑多语言信息、音频、封面、预览、难度和背景。
- 从“更多工具 → SPC 格式互转”在 SPC V0 明文、SPC V1 二进制和标准 JSON 之间转换。

## 使用要求

- 安装 Windows 版 *In Falsus* 正式版和与游戏版本匹配的 InFalsusExtension。
- 完整解压发行包，运行 `SPCConverterNEW.exe`，同时保留同目录的 `_internal`、`data` 和 `config_profiles.json`。
- 游戏运行时可以新建、编辑、导入、覆盖、删除和恢复歌曲或曲包。更改内部 ID、跨曲包移动歌曲或恢复备份时，如果需要改写成绩，请先退出游戏再重试。

## 快速开始

1. 启动工具，选择 Steam 正式版游戏目录。曲库为空时，先新建一个自制曲包。
2. 点击“导入歌曲”，选择工程文件、ZIP、Falsum 文件或歌曲文件夹。多首歌曲使用“批量导入”，整包使用“导入曲包”。
3. 检查歌曲信息和内部 ID，选择要导入的难度、资源与背景。
4. 选择目标曲包后点击“导入”。只需要歌曲文件时，选择“独立导出”。
5. 点击「刷新曲库」旁的「启动游戏」。工具通过 Steam 启动识别到的 Steam 安装，手动选择的其他目录则直接启动其中的 `infalsus.exe`。
6. 游戏已运行时，等工具完成写入，再回到游戏主菜单或选曲页，打开设置并点击「重载自制谱」。工具里的「刷新曲库」只更新工具自己的列表。

## 可导入的内容

- In Falsus Studio 工程文件夹、`infalsus.studio.json` 或工程 ZIP。
- Falsum 的 `.falsum` 歌曲包。
- 包含 `if`、谱面和素材的歌曲目录或 ZIP。
- 可包含上述多种来源的曲包 ZIP。

## 支持的文件

- 歌曲和试听音频：OGG、WAV、MP3。
- 背景：PNG、JPG / JPEG、WEBP、MP4。

## InFalsusExtension 1.0.0 谱面与异象片头

Windows 候选支持时间组透明度和仅重演时播放的 SCREEN。可用“SPC 格式互转”在 SPC V0、SPC V1 和 JSON 之间往返。新增效果需要 InFalsusExtension 1.0.0。

在谱头写入 `#config ONLY_ANOMALY=true` 后，本谱面里的 SCREEN 效果只在游戏开启异象重演时播放。缺省或设置为 `false` 时，SCREEN 按原有规则播放。分组透明度使用 `scenecontrol(time_ms,alpha,groupId,durationMs,alphaByte)`，目标是显式声明的非主数字组或具名组。过渡时长以毫秒计，`alphaByte` 取 0–255，作为组内音符现有透明度的乘数。

Alpha 目标必须在同一份明文谱面中声明。可以引用后文声明的组。数字只匹配显式数字组，具名组使用声明的名称。同组命令按作者时间生效，作者时间相同时按明文出现顺序生效。不同作者时间折为同一整数毫秒时，仍保持原先后。

Alpha 引用不含音符和组速的空组时，推荐用 `timinggroup(id) { ... }` 声明。兼容写法 `timinggroup(id)` 仍可正向转换，但若二进制中没有可供恢复的组信息，导出明文时会提示目标组缺少声明。请保留原明文谱面。

```text
#config ONLY_ANOMALY=true
chart(120,4)
scenecontrol(1000,alpha,1,500,128)
scenecontrol(1000,screen,chronophobia.cell,0.5,700)
timinggroup(1) {
    track(0,1)
    tap(1500,2,1)
}
```

自制谱异象片头在歌曲 `if` 的顶层用可选的 `anomaly` 字段配置。路径以歌曲文件夹为起点，媒体为 MP4。一条路径供全部难度共用。数组固定按 MIN、EVO、ULT、FBD 排列，用 `null` 留空。以下是两种写法的字段示例。

```json
{"anomaly":"videos/opening.mp4"}
```

```json
{"anomaly":["videos/min.mp4",null,"videos/ult.mp4",null]}
```

- 使用“导入曲包”或“批量导入”载入已有 `if` 的歌曲，工具会随歌曲保留片头配置和包内文件。已安装的歌曲可在“编辑 → 资源”按难度选择或清空片头。
- 片头路径无效、文件缺失或为空时，导入提示片头不可用，合法谱面仍可导入。可读但无法解码的文件由游戏播放时处理。重演开启时，缺失或无法播放片头的谱面仍会按重演设置播放符合条件的 SCREEN。

Studio+ 的天空区透明度转换默认开启，可从设置中关闭。它在导入 Studio+ 工程到游戏时换算显式八位 SkyArea 颜色的不透明度。

## 歌曲版权

在导入单曲或编辑歌曲的「歌曲信息」页填写「版权（可选）」。歌曲 `if` 顶层保存为 `"copyright": "© 2026 Example Records"`，全部难度共用，显示在选曲页大卡片右下角。© 等符号请自行填写。

新歌留空时省略该字段。补导难度时留空会保留原版权，填写新内容会更新整首歌。要移除版权，请编辑已有歌曲，清空该栏并保存。

## 自制谱定数

导入单曲或编辑已有歌曲时，在「难度」页分别填写各档的「定数」。可留空，填写时须为正数，最多一位小数，例如 `12.5`。Rating 仍是等级，角标仍用于显示，两者都不会自动生成定数。

歌曲 `if` 中的可选字段 `"constant": [null, 8, 10.5, 12.5]` 依次对应 MIN、EVO、ULT、FBD，`null` 表示该档不参与评级。只导入部分难度时保留未替换难度的定数。旧包可不添加此字段。

游戏端默认关闭自制评级。将 InFalsusExtension 配置中的 `EnableCustomRating` 设为 `true` 并重启后，可在设置中查看「自制 B30」。只计开启后有定数的正常手打完局，不补录旧成绩。

## 导入行为

- 游戏目录下使用 `Charts/` 存放曲库，曲包配置为 `pack.json`，歌曲配置为 `if`。
- 新导入或替换的谱面使用 `内部ID + 难度槽号 + .spc`，保留内部 ID 的原有大小写。MIN、EVO、ULT、FBD 分别对应 `0`、`1`、`2`、`3`。例如，`mirairo_rider` 的 FBD 文件名为 `mirairo_rider3.spc`。
- 只修改已有歌曲的内部 ID 时，原谱面文件名和引用照常使用，无需重打包。
- 合并导入会按最终 `if` 回读新增及保留的谱面。已有难度校验失败时会提示歌曲和难度，保留原曲；可从可信源重新导入对应难度。
- 编辑和覆盖会保留备份。在“更多工具 → 编辑记录与恢复”中查看和恢复。

## 许可证

本项目使用 **GNU General Public License v3.0（GPL-3.0）**。
