# falsum_sources.py

> 源码：`src/new_app/falsum_sources.py`
> SHA256：`6511D5928F741E9ABC97BA91F166E708A9E1350CE84BDB89EE5EF9A9AB892657`
> 代码行数：275

## 2026-12-17 导出 Falsum 工程

OfficialCatalog.songs 通过 NativeCatalog 定位当前游戏目录的 SongData、PackData、文案与背景表。register 将引用的本体与 DLC 成员映射到本地文件，member_path 按大小复核。仅在导出所选歌曲时读取封面与音频，unwrap 分块处理。未联网查询购买信息，未安装的资源不补取。

custom_list 使用现有扫描器，custom_song 将配置映射到 Song 和 Chart，按有效档决定共享字段。inside 限定读取范围，Song.check 比对目录或配置摘要。刷新时新建目录对象，列表释放后不保留全局缓存。

仅核对三首官谱和 IFCE 100 Acceptance。已查安装清单，DLC 内容未实测。
