"""One Falsum v1 package per song. Inputs are read-only, even during partial failure."""
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile

from PIL import Image
from falsum_project import _validated_members
from falsum_sources import DEFAULT_BG, custom_song, inside, unwrap
from library_service import no_links, read_song
from song_package import configured_chart_path
from screen_resources import publication_files
from showtext_validation import validate_showtext_standard
from spc_converter import (_find_sidecar, raw_decode, raw_to_standard, read_source,
                           read_spc_v0_chart, semantic_digest, serialize_v0)
from spc_semantic import TIMINGGROUP_ANGLE_MAGIC

SLOTS = ('MIN', 'EVO', 'ULT', 'FBD')
MIB = 1024 * 1024
GROUP = re.compile(r'^timinggroup\((\d+)[^\n]*\n.*?^}\n', re.M | re.S)


def custom_path(song, relative):
    path = inside(song.folder, relative)
    no_links(path)
    if not path.is_file():
        raise ValueError(f'缺少文件 {relative}')
    return path


def to_text(chart, check_path):
    if chart.get('scene'):
        raise ValueError('Falsum 暂不支持 scene 子模式')
    text = serialize_v0(chart)
    if re.search(r'^\s*(?:noinput|arc)\(|^#config enable_3d', text, re.M):
        raise ValueError('包含编辑器不支持的旧式 noinput 或 3D 语句')
    # V1 keeps angle/option markers in declaration order. Restore that order
    # without changing group numbers or accepting a weaker semantic check.
    order = [int(n['line']) for n in chart['notes'] if n['type'] == 3 and
             (n['flags'] & 0xffffffff) >> 8 == TIMINGGROUP_ANGLE_MAGIC]
    if order != sorted(order):
        blocks = {int(m[1]): m[0] for m in GROUP.finditer(text)}
        if len(set(order)) == len(order) and set(order) <= blocks.keys():
            pending = iter(order)
            text = GROUP.sub(lambda m: blocks[next(pending)] if int(m[1]) in order else m[0], text)
    encoded = text.encode('utf-8')
    if len(encoded) > 16*MIB:
        raise ValueError('明文超过 16 MiB')
    check_path.write_bytes(encoded)
    parsed = read_spc_v0_chart(str(check_path))
    if semantic_digest(parsed) != semantic_digest(chart):
        raise ValueError('明文回读后音符或事件不一致')
    return encoded


def chart_files(song, info, target, scratch):
    files = {}
    if song.catalog:
        payload = song.catalog.member(info.ref)
        chart = raw_to_standard(raw_decode(payload, info.ref))
    else:
        source, key = configured_chart_path(song.folder, info.ref)
        no_links(source)
        if source.stat().st_size > 128*MIB:
            raise ValueError('谱面超过 128 MiB')
        for sidecar in (source.with_suffix('.screen.json'), source.with_suffix('.scene.json'),
                        source.with_suffix('.text.json'), Path(str(source) + '.text.json')):
            no_links(sidecar)
        if source.suffix.lower() == '.sam':
            chart = raw_to_standard(raw_decode(unwrap(source.read_bytes()), key))
        else:
            chart = read_source(source, key).standard
        validate_showtext_standard(chart, source)
        styles = _find_sidecar(source)
        if styles:
            if styles.stat().st_size > 16*MIB:
                raise ValueError('SHOWTEXT 配置过大')
            files[target.with_suffix('.text.json').as_posix()] = styles.read_bytes()
        for name, data in publication_files(source, scratch / target):
            if data is None:
                raise ValueError(f'SCREEN 依赖缺失：{name}')
            files[(target.parent / name).as_posix()] = data
    files[target.as_posix()] = to_text(chart, scratch / 'verify.spc')
    return files


def audio_files(song):
    import soundfile as sf
    if song.catalog:
        source = io.BytesIO(song.catalog.member(song.audio, audio=True))
    else:
        source = custom_path(song, song.audio)
    with sf.SoundFile(source) as audio:
        rate, channels = audio.samplerate, audio.channels
        if channels not in (1, 2) or not 0 < audio.frames <= rate * 3600:
            raise ValueError('音频时长或声道数无效')
        original = audio.format == 'OGG' and audio.subtype == 'VORBIS'
        if original:
            if isinstance(source, Path) and source.stat().st_size > 128*MIB:
                raise ValueError('原始音频超过 128 MiB')
            blob = source.read_bytes() if isinstance(source, Path) else source.getvalue()
        else:
            out = io.BytesIO()
            with sf.SoundFile(out, 'w', samplerate=rate, channels=channels,
                              format='OGG', subtype='VORBIS') as writer:
                for block in audio.blocks(blocksize=32768, dtype='float32'):
                    writer.write(block)
                    if out.tell() > 128*MIB:
                        raise ValueError('转码音频超过 128 MiB')
            blob = out.getvalue()
        if len(blob) > 128*MIB:
            raise ValueError('音频超过 128 MiB')
        with sf.SoundFile(io.BytesIO(blob)) as verify:
            count = sum(len(block) for block in verify.blocks(blocksize=32768, dtype='float32'))
            if (verify.subtype, verify.samplerate, verify.channels, count) != (
                    'VORBIS', rate, channels, audio.frames):
                raise ValueError('音频回读长度或格式不符')
    return blob, dict(file='audio.ogg', codec='vorbis', sampleRate=rate,
                      channels=channels, durationMs=round(count*1000/rate))


def cover(song):
    source = song.catalog.jacket(song.jacket) if song.catalog else Image.open(custom_path(song, song.jacket))
    with source:
        if max(source.size) > 8192:
            raise ValueError('封面尺寸超限')
        stream = io.BytesIO()
        source.convert('RGBA').save(stream, 'PNG')
        if stream.tell() > 32*MIB:
            raise ValueError('封面超过 32 MiB')
        return stream.getvalue(), dict(file='cover.png', width=source.width, height=source.height)


def choose_background(name, library):
    # External backgrounds are resolved by stem, including the editor's JPG fallback.
    stem = Path(name).stem
    if library and re.fullmatch(r'\d{2,}_[^/\\:]+', stem):
        if any((library / (stem + ext)).is_file() for ext in ('.png', '.jpg', '.jpeg')):
            return stem + '.png'
    return DEFAULT_BG


def project_id(value):
    if re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}', value):
        return value
    safe = re.sub('[^a-z0-9_-]', '_', value.lower()).strip('_-')[:52] or 'song'
    return safe + '_' + hashlib.sha256(value.encode()).hexdigest()[:8]


def publish(temp, target):
    """Publish a complete file, never replacing another export or a user file."""
    for number in range(1, 10001):
        path = target if number == 1 else target.with_stem(f'{target.stem} ({number})')
        try:
            if os.name == 'nt':
                temp.rename(path)  # Windows rename refuses an existing destination.
            else:
                os.link(temp, path)
            return path
        except FileExistsError:
            continue
    raise ValueError('同名文件过多')


def export_song(song, slots, folder, library, messages):
    song.check()
    if song.unavailable:
        raise ValueError(song.unavailable)
    key = project_id(song.key)
    if key != song.key:
        messages.append('工程 ID 已规范化为 ' + key)
    manifest = dict(format='falsum', version=1, songId=key, defaultLocale='und', difficulties=[])
    with tempfile.TemporaryDirectory(prefix='.falsum-', dir=folder) as directory:
        scratch = Path(directory)
        temp = scratch / 'new.falsum'
        with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for i, label in enumerate(SLOTS):
                path = Path('charts') / (label.lower() + '.chart.txt')
                meta = dict(index=i, name=label, available=False, chart=path.as_posix(),
                            rating=0, chartDesigner='', jacketDesigner=song.illustrator)
                manifest['difficulties'].append(meta)
                if i not in slots or i not in song.charts:
                    continue
                info = song.charts[i]
                try:
                    level = int(info.rating or 0)
                    if not -(2**31) <= level < 2**31:
                        raise ValueError('等级不是有效整数')
                    files = chart_files(song, info, path, scratch)
                except Exception as exc:
                    messages.append(f'{label} 跳过：{exc}')
                    continue
                for name, data in files.items():
                    archive.writestr(name, data)
                del files, data
                meta.update(available=True, rating=level, chartDesigner=info.designer)
                if info.indicator and str(info.indicator) != str(level):
                    messages.append(f'{label} 原标记 {info.indicator}，工程等级 {level}')
            active = [d['index'] for d in manifest['difficulties'] if d['available']]
            if not active:
                raise ValueError('没有成功还原的所选难度')
            if song.folder:
                current = read_song(song.folder)
                if current.config_digest != song.revision:
                    raise ValueError('歌曲配置已变化，请刷新后重新选择')
                song = custom_song(song.pack, current, active)
            messages.extend(song.warnings)
            background = choose_background(song.background, library)
            if background != song.background:
                messages.append(f'背景 {song.background} 未匹配，改用默认背景')
            if not song.title or not song.artist:
                raise ValueError('曲名或曲师为空')
            manifest.update(title=song.title, artist=song.artist, jacketDesigner=song.illustrator,
                            background=background)
            audio, manifest['audio'] = audio_files(song)
            archive.writestr('audio.ogg', audio, compress_type=zipfile.ZIP_STORED)
            del audio
            if song.jacket:
                try:
                    picture, manifest['cover'] = cover(song)
                except Exception as exc:
                    messages.append(f'未包含封面：{exc}')
                else:
                    archive.writestr('cover.png', picture, compress_type=zipfile.ZIP_STORED)
            encoded = json.dumps(manifest, ensure_ascii=False, indent=2).encode()
            if len(encoded) > MIB:
                raise ValueError('工程清单过大')
            archive.writestr('song.json', encoded)
        with zipfile.ZipFile(temp) as archive:
            _validated_members(archive)
            if archive.testzip() is not None or json.loads(archive.read('song.json')) != manifest:
                raise ValueError('工程回读失败')
        song.check()
        stem = 'song_' + key if os.path.isreserved(key) else key
        saved = publish(temp, folder / (stem + '.falsum'))
        messages.insert(0, '已写入 ' + ' / '.join(SLOTS[i] for i in active))
        return saved


def export_batch(game, songs, slots, folder, library, progress, cancel):
    folder = folder.resolve(strict=True)
    if not folder.is_dir() or folder.is_relative_to(game.resolve()):
        raise ValueError('请选择游戏安装目录之外的导出文件夹')
    rows = []
    completed = 0
    for index, song in enumerate(songs, 1):
        if cancel.is_set():
            break
        progress(index, len(songs), song.title)
        messages = []
        try:
            path = export_song(song, slots, folder, library, messages)
            result = path.name
            completed += 1
        except Exception as exc:
            result = '失败：' + str(exc)
        rows.append(f'{song.title} [{song.key}] → {result}')
        rows.extend('    ' + msg for msg in messages)
    summary = f'已导出 {completed} 首，失败 {len(songs) - completed} 首'
    if cancel.is_set():
        summary = f'已停止，已导出 {completed} 首'
    report = summary + '\n不包含官方特殊演出及视频。背景取自编辑器本地库。\n\n' + '\n'.join(rows)
    with tempfile.TemporaryDirectory(prefix='.report-', dir=folder) as directory:
        temp = Path(directory) / 'report.txt'
        temp.write_text(report, encoding='utf-8-sig')
        destination = publish(temp, folder / 'Falsum 导出报告.txt')
    return summary, destination, report
