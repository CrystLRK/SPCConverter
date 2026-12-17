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

## 导入行为

- 游戏目录下使用 `Charts/` 存放曲库，曲包配置为 `pack.json`，歌曲配置为 `if`。
- 新导入或替换的谱面使用 `内部ID + 难度槽号 + .spc`，保留内部 ID 的原有大小写。MIN、EVO、ULT、FBD 分别对应 `0`、`1`、`2`、`3`。例如，`mirairo_rider` 的 FBD 文件名为 `mirairo_rider3.spc`。
- 只修改已有歌曲的内部 ID 时，原谱面文件名和引用照常使用，无需重打包。
- 合并导入会按最终 `if` 回读新增及保留的谱面。已有难度校验失败时会提示歌曲和难度，保留原曲；可从可信源重新导入对应难度。
- 编辑和覆盖会保留备份。在“更多工具 → 编辑记录与恢复”中查看和恢复。

## 许可证

本项目使用 **GNU General Public License v3.0（GPL-3.0）**。
