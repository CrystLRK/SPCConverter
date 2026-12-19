"""Read-only song references for export. Keep heavy resource reads out of list rendering."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from automatic_ids import _configuration_json
from library_service import digest, no_links
from native_catalog import NativeCatalog


DEFAULT_BG = '31_Space-Positive.png'
SAM_MASK = 0xA5C39E7D4B2816F0


def inside(root, relative):
    part = Path(relative)
    if not part.parts or part.anchor or '..' in part.parts or any(
            os.path.isreserved(p) for p in part.parts):
        raise ValueError(f'资源路径无效：{relative}')
    path = root / part
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'资源路径越界：{relative}')
    return path


def slot(value, number):
    if isinstance(value, list):
        return value[number] if number < len(value) else None
    return value


def face(value, number):
    if isinstance(value, dict):
        return next((s for k in ('original', 'en', 'sc', 'tc', 'ja', 'ko')
                     if (s := face(value.get(k), number))), '')
    if isinstance(value, list):
        if len(value) == 4:
            return face(slot(value, number), number)
        return next((s for item in value if (s := face(item, number))), '')
    return value.strip() if isinstance(value, str) else ''


@dataclass(frozen=True)
class Chart:
    ref: str
    rating: object
    designer: str
    indicator: str = ''


@dataclass
class Song:
    key: str
    title: str
    artist: str
    pack: str
    charts: dict[int, Chart]
    audio: str
    jacket: str
    illustrator: str
    background: str = DEFAULT_BG
    warnings: list[str] = field(default_factory=list)
    folder: Path | None = None
    revision: str = ''
    catalog: OfficialCatalog | None = None
    unavailable: str = ''

    def check(self):
        if self.folder is not None:
            if digest(self.folder / 'if') != self.revision:
                raise ValueError('歌曲配置已变化，请刷新后重新选择')
        else:
            self.catalog.check()


def custom_song(pack_title, song, selected=None):
    if song.error:
        raise ValueError(song.error)
    config = song.folder / 'if'
    no_links(config)
    raw = _configuration_json(config.read_text(encoding='utf-8-sig'))
    refs = raw.get('chart')
    if not isinstance(refs, list):
        refs = [None, None, None, refs]
    charts = {}
    for i, ref in enumerate(refs[:4]):
        if ref:
            indicator = slot(raw.get('level_section_indicator'), i) or slot(raw.get('sp'), i)
            charts[i] = Chart(ref, slot(raw.get('lv'), i), face(raw.get('charter'), i),
                              str(indicator or ''))
    if not charts:
        raise ValueError('没有谱面')
    active = sorted(set(charts).intersection(selected)) if selected is not None else sorted(charts)
    main = min(active or charts)
    notes = []
    for key, label in [('name', '曲名'), ('composer', '曲师'), ('song', '音频'), ('jacket_large', '封面')]:
        if len({face(raw.get(key), i) for i in active}) > 1:
            notes.append(f'各档{label}不同，采用第 {main+1} 档')
    if any(slot(raw.get('anomaly'), i) for i in active):
        notes.append('异象片头视频不随工程导出')
    background = face(raw.get('background'), main)
    return Song(song.identity, face(raw.get('name'), main) or song.title,
                face(raw.get('composer'), main) or song.artist, pack_title,
                charts, face(raw.get('song'), main) or face(raw.get('song'), 0),
                face(raw.get('jacket_large'), main) or face(raw.get('jacket'), main),
                face(raw.get('illust'), main), Path(background).name if background else DEFAULT_BG,
                notes, song.folder, song.config_digest)


def custom_list(service):
    packs, errors = service.scan()
    songs = []
    for pack in packs:
        for item in pack.songs:
            try:
                songs.append(custom_song(pack.info.title, item))
            except Exception as exc:
                errors.append(f'{item.title}：{exc}')
    return songs, errors


def chart_designer(chart):
    credits = chart.get('DisplayChartDesigners')
    if isinstance(credits, list):
        return ' / '.join(s.strip() for s in credits if isinstance(s, str) and s.strip())
    return chart.get('DisplayChartDesigner') or ''


def labels(table):
    result = {}
    for ident, row in zip(table['Ids'], table['IdValues']):
        result[ident['Value']] = next((row[k].strip() for k in
            ('English', 'SimplifiedChinese', 'TraditionalChinese', 'Japanese', 'Korean')
            if row.get(k) and row[k].strip()), '')
    return result


def unwrap(data, audio=False):
    """Apply the installed member format. The audio layer operates on byte offsets."""
    import numpy as np
    result = bytearray(data)
    size = len(result)
    for start in range(0, size, 1024 * 1024):
        view = np.frombuffer(result, dtype='u1', count=min(1024 * 1024, size - start), offset=start)
        count = (len(view) + 7) // 8
        if audio:
            mask = np.arange(start // 8, start // 8 + count, dtype='<u8')
            mask *= 0xd6e8feb86659fd93
            mask += (size * 0x9e3779b97f4a7c15) & ((1 << 64) - 1)
            mask ^= (mask >> 47) | (mask << 17)
            mask *= 0xa24baed4963ee407
            mask ^= (mask >> 23) | (mask << 41)
            mask ^= SAM_MASK
        else:
            mask = np.full(count, SAM_MASK, dtype='<u8')
        view ^= mask.view('u1')[:len(view)]
    return bytes(result)


class OfficialCatalog:
    def __init__(self, game):
        self.game = game.resolve()
        self.sa = self.game / 'infalsus_Data/StreamingAssets'
        self.path = self.sa / 'aa/catalog.bin'
        self.revision = digest(self.path)
        self.index = NativeCatalog.from_file(self.path)
        self.members = {}

    def check(self):
        if digest(self.path) != self.revision:
            raise ValueError('游戏资源目录已更新，请刷新曲目')

    def location(self, key):
        matches = self.index.locate(key)
        if not matches:
            raise ValueError(f'游戏目录缺少资源：{key}')
        return matches[0]

    def asset(self, key):
        import UnityPy
        loc = self.location(key)
        bundle = self.index.main_bundle(loc)['primaryKey']
        if Path(bundle).name != bundle or not bundle.endswith('.bundle'):
            raise ValueError('资源包引用无效')
        path = inside(self.game, 'infalsus_Data/StreamingAssets/aa/StandaloneWindows64/' + bundle)
        env = UnityPy.load(str(path))
        return env, env.container[loc['internalId']].read_typetree()

    def table(self, name):
        return self.asset('release/' + name + '.asset')[1]

    def member_path(self, name):
        if name not in self.members:
            raise ValueError('安装映射缺少 ' + name)
        path, size = self.members[name]
        if not path.is_file() or path.stat().st_size != size:
            raise ValueError(f'未安装或文件不完整：{name}')
        return path

    def member(self, name, audio=False):
        path = self.member_path(name)
        if path.stat().st_size > 128 * 1024**2:
            raise ValueError('资源超过 128 MiB')
        return unwrap(path.read_bytes(), audio)

    def jacket(self, guid):
        env, material = self.asset(guid)
        ref = dict(material['m_SavedProperties']['m_TexEnvs'])['_MainTex']['m_Texture']
        if ref['m_FileID']:
            raise ValueError('封面引用外部贴图')
        for obj in env.objects:
            if obj.type.name == 'Texture2D' and obj.path_id == ref['m_PathID']:
                return obj.read().image
        raise ValueError('缺少封面贴图')

    def register(self, rows, root, wanted):
        for item in rows:
            if item['FullLookupPath'] not in wanted:
                continue
            path = inside(self.game, (root / item['Guid']).relative_to(self.game))
            self.members[item['FullLookupPath']] = (path, int(item['FileLength']))

    def songs(self):
        data = self.table('SongData')
        strings = self.table('DynamicStringMapping')
        titles, artists, illustrators, packs = [labels(strings[k + 'TypeMapping']) for k in
            ('songIdTitle', 'songIdArtist', 'jacketIllustratorName', 'packId')]
        pack_rows = self.table('PackData')['PackInfo']
        groups = {s['Value']: packs.get(p['Id']['Value']) or p['Slug']
                  for p in pack_rows for s in p['SongIds']}
        backgrounds = self.table('GameplayBackgrounds')['gameplayBackgrounds']
        jackets = {r['SongId']['Value']: r['JacketLargeMaterial']['m_AssetGUID']
                   for r in data['songIdJacketMaterials']}
        wanted = {row['BaseName'] + '.wav' for row in data['allSongInfo'] if row['BaseName']}
        wanted.update(c['Id'] + '.spc' for row in data['allSongInfo']
                      for c in row['ChartInfos'] if c['Available'])
        self.register(self.table('StreamingAssetsMapping')['Entries'], self.sa / 'sam', wanted)
        dlc_packs = {}
        if self.index.locate('release/DlcRuntimeStartupConfiguration.asset'):
            for entry in self.table('DlcRuntimeStartupConfiguration')['Entries']:
                dlc = entry['DlcId']
                directory = inside(self.game / 'dlc', dlc)
                self.register(entry['StreamingAssets'], directory / 'sam', wanted)
                dlc_packs[entry['PackId']['Value']] = dlc
        dlc_groups = {s['Value']: dlc_packs[p['Id']['Value']]
                      for p in pack_rows if p['Id']['Value'] in dlc_packs
                      for s in p['SongIds']}
        result, errors = [], []
        for row in data['allSongInfo']:
            name = row['BaseName']
            if not name:
                continue
            try:
                ident = row['Id']['Value']
                charts = {i: Chart(c['Id'] + '.spc', c['Rating'], chart_designer(c),
                                    c.get('LevelSectionIndicator') or '')
                          for i, c in enumerate(row['ChartInfos'][:4]) if c['Available']}
                if not charts:
                    continue
                pack = groups.get(ident) or '其他'
                if ident in dlc_groups:
                    pack = 'DLC · ' + (pack if pack != '其他' else dlc_groups[ident])
                song = Song(name, titles.get(ident) or name, artists.get(ident) or 'Unknown',
                            pack, charts, name + '.wav', jackets.get(ident, ''),
                            illustrators.get(ident, ''), catalog=self)
                bg = row['GameplayBackground']
                if 0 <= bg < len(backgrounds):
                    guid = backgrounds[bg]['m_AssetGUID']
                    if guid and self.index.locate(guid):
                        stem = Path(self.location(guid)['primaryKey']).stem.removesuffix('.png')
                        song.background = f'{bg:02d}_{stem}.png'
                try:
                    self.member_path(song.audio)
                except ValueError as exc:
                    song.unavailable = str(exc)
                result.append(song)
            except Exception as exc:
                errors.append(f'{name}：{exc}')
        self.check()
        return result, errors
