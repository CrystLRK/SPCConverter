# falsum_sources.py

> 源码：`src/new_app/falsum_sources.py`
> SHA256：`35160ABEFBFFDA8AA72626DE95337F35C214B2AB1E2012866E7B8AA02E5274DA`
> 代码行数：282

## 2026-12-17 导出 Falsum 工程

OfficialCatalog.songs 通过 NativeCatalog 定位当前游戏目录的 SongData、PackData、文案与背景表。register 将引用的本体与 DLC 成员映射到本地文件，member_path 按大小复核。仅在导出所选歌曲时读取封面与音频，unwrap 分块处理。未联网查询购买信息，未安装的资源不补取。

custom_list 使用现有扫描器，custom_song 将配置映射到 Song 和 Chart，按有效档决定共享字段。inside 限定读取范围，Song.check 比对目录或配置摘要。刷新时新建目录对象，列表释放后不保留全局缓存。

仅核对三首官谱和 IFCE 100 Acceptance。已查安装清单，DLC 内容未实测。

## 2026-12-17 官方谱师字段兼容

OfficialCatalog.songs 按难度传给 chart_designer。读取 DisplayChartDesigners 列表时按源顺序拼接非空署名，旧资源仍读 DisplayChartDesigner。空列表保留空署名。仅在刷新时逐档处理，无额外文件访问或跨歌曲缓存。1.5 与 1.0.5 分别对照 352、300 档原始数据。
