"""Incremental edits of existing JSON and resources, without template regeneration."""
from pathlib import Path
import copy
import json
import math
import shutil
import uuid
from automatic_ids import _configuration_json
from anomaly_media import copy_source as copy_anomaly, expand_slots as anomaly_slots, relative_mp4
from pack_adapter import read_pack
from pack_crop import Crop, save_crop
from identity_contract import ordinal, base_name, valid_id, folder_name
from edit_transaction import manifest, scores, publish, pending
from library_service import no_links, digest
from score_migration import ScoreConflicts, validate, migrate

LANGUAGES = ('简体中文', '繁体中文', '英文', '日文', '韩文')
VISUALS = ('songSelect', 'songSelectHover', 'selected', 'selectedHover',
           'deselected', 'deselectedHover', 'outline', 'backingImage')
VISUAL_LABELS = ('曲包封面', '曲包悬停', '选中', '选中悬停', '未选中', '未选中悬停', '轮廓', '曲包背景')


def raw_config(path):
    raw = _configuration_json(path.read_text(encoding='utf-8-sig'))
    if not isinstance(raw, dict): raise ValueError('请检查配置文件。')
    return raw


def value_at(raw, path, default=None):
    try:
        for part in path: raw = raw[part]
        return raw
    except (KeyError, IndexError, TypeError): return default


def set_at(raw, path, value):
    current = raw
    for i, part in enumerate(path[:-1]):
        child_type = list if isinstance(path[i + 1], int) else dict
        if isinstance(current, list):
            while len(current) <= part: current.append(None)
            if current[part] is None: current[part] = child_type()
        elif part not in current or current[part] is None: current[part] = child_type()
        current = current[part]
    final = path[-1]
    if isinstance(current, list):
        while len(current) <= final: current.append(None)
    current[final] = value


def snapshot(service, folder, kind):
    if pending(service): raise ValueError('请先恢复未完成的编辑。')
    folder = service._target(Path(folder), kind)
    config_name = 'if' if kind == 'song' else ('pack.json' if (folder / 'pack.json').is_file() else 'pack_config.json')
    raw = raw_config(folder / config_name)
    pack = read_pack(folder if kind == 'pack' else folder.parent)
    identity = pack.pack_id if kind == 'pack' else valid_id(raw.get('id'))
    return {'folder': folder, 'kind': kind, 'config_name': config_name,
            'raw': raw, 'identity': identity, 'pack_id': pack.pack_id,
            'pack_guards': pack_guards(folder.parent) if kind == 'song' else {},
            'manifest': manifest(folder)}


def pack_guards(folder):
    no_links(folder)
    path = folder / ('pack.json' if (folder / 'pack.json').is_file() else 'pack_config.json')
    return {str(path): digest(path)}


def fields(snapshot):
    raw = snapshot['raw']; result = []
    def add(page, path, label, kind='text', default=''):
        original = value_at(raw, path, default)
        def flatten(value, where, title):
            if isinstance(value, dict):
                for key, child in value.items(): flatten(child, where + (key,), title + ' / ' + str(key))
            elif isinstance(value, list):
                for index, child in enumerate(value):
                    if len(value) == 5: suffix = LANGUAGES[index]
                    elif path[0] == 'preview_seconds' and len(value) == 2: suffix = ('开始', '结束')[index]
                    elif len(value) == 4: suffix = ('MIN', 'EVO', 'ULT', 'FBD')[index]
                    else: suffix = str(index)
                    flatten(child, where + (index,), title + ' / ' + suffix)
            else:
                shown = '' if value is None else str(value)
                if kind in ('chart', 'audio', 'image', 'background') and shown:
                    candidate = Path(shown)
                    if candidate.is_absolute() or '..' in candidate.parts:
                        raise ValueError('请检查配置中的资源路径。')
                    candidate = snapshot['folder'] / candidate; no_links(candidate)
                    shown = str(candidate)
                result.append({'page': page, 'path': where, 'label': title, 'kind': kind,
                               'initial': shown, 'original': value})
        flatten(original, path, label)
    if snapshot['kind'] == 'pack':
        for key, label, default in [('name', '名称', read_pack(snapshot['folder']).title), ('artist', '作者', ''),
                                    ('description', '简介', ''), ('stylePackSlug', '样式', 'act-4')]:
            add('info', (key,), label, default=default)
        add('info', ('sortOrder',), '排序', 'integer', 0)
        for key, label in zip(VISUALS, VISUAL_LABELS): add('resources', ('visuals', key), label, 'image')
    else:
        for key, label in [('name', '歌曲名称'), ('composer', '作曲'), ('illust', '曲绘作者')]:
            add('info', (key,), label)
        credit = raw.get('copyright')
        result.append({'page': 'info', 'path': ('copyright',), 'label': '版权（可选）',
                       'kind': 'text', 'initial': credit if isinstance(credit, str) else '',
                       'original': credit})
        add('info', ('charter',), '谱师', default=[''] * 4)
        section_key = 'sp' if 'sp' in raw or 'level_section_indicator' not in raw else 'level_section_indicator'
        for key, label, kind in [('chart','谱面','chart'),('lv','Rating','integer'),('constant','定数','constant'),(section_key,'角标','text'),('background','背景','background')]:
            values = difficulty_values(raw, key)
            for slot, value in enumerate(values):
                shown = '' if value is None else str(value)
                if kind in ('chart','background') and shown:
                    p=Path(shown)
                    if p.is_absolute() or '..' in p.parts: raise ValueError('请检查资源路径。')
                    p=snapshot['folder']/p;no_links(p);shown=str(p)
                result.append({'page':'difficulties' if key!='background' else 'background','path':(key,slot),
                    'label':('MIN','EVO','ULT','FBD')[slot]+' '+label,'kind':kind,'initial':shown,'original':value})
        try:
            anomaly = anomaly_slots(raw.get('anomaly'))
        except ValueError:
            anomaly = [None] * 4
        for slot, value in enumerate(anomaly):
            shown = ''
            if value is not None:
                try:
                    shown = str(snapshot['folder'] / relative_mp4(value))
                except ValueError:
                    shown = '（无效的片头引用）'
            result.append({'page': 'resources', 'path': ('anomaly', slot),
                           'label': ('MIN','EVO','ULT','FBD')[slot] + ' 异象片头',
                           'kind': 'anomaly', 'initial': shown, 'original': value})
        for key, label, kind in [('song', '歌曲音频', 'audio'), ('jacket', '封面', 'image'),
                                  ('jacket_large', '封面大图', 'image'), ('jacket_small', '封面小图', 'image'),
                                  ('preview_audio', '预览音频', 'audio')]:
            add('resources', (key,), label, kind)
        add('resources', ('preview_seconds',), '预览（秒）', 'time', [0, 30])
    return result


def difficulty_values(raw, key):
    value=raw.get(key)
    if isinstance(value,list) and len(value)==4:return value[:]
    if key=='background' or key=='level_section_indicator':return [value]*4
    values=[None]*4
    if value is not None:values[3]=value
    if key=='lv':values=[0 if v is None else v for v in values]
    return values


def identities(service, snap, new_id):
    valid_id(new_id)
    for pack_dir in service.root.iterdir():
        if not pack_dir.is_dir() or pack_dir.name.startswith('.'): continue
        no_links(pack_dir)
        if not (pack_dir / 'pack.json').is_file() and not (pack_dir / 'pack_config.json').is_file(): continue
        pack = read_pack(pack_dir)
        if snap['kind'] == 'pack':
            if pack_dir != snap['folder'] and ordinal(pack.pack_id) == ordinal(new_id):
                raise ValueError('请更换曲包 ID，当前 ID 已存在。')
        else:
            for song_dir in pack_dir.iterdir():
                if not song_dir.is_dir() or not (song_dir / 'if').is_file() or song_dir == snap['folder']: continue
                no_links(song_dir); identity = raw_config(song_dir / 'if').get('id')
                if not isinstance(identity, str): continue
                if ordinal(identity) == ordinal(new_id) or ordinal(base_name(identity)) == ordinal(base_name(new_id)):
                    raise ValueError('请更换歌曲 ID，当前身份已存在。')


def score_bytes(service, snap, new_id, choices, new_pack_id=None):
    new_pack_id = snap['pack_id'] if new_pack_id is None else new_pack_id
    if new_id == snap['identity'] and new_pack_id == snap['pack_id']: return None
    path = service.game_root / 'InFalsusChartExt/custom-results.json'
    backup = path.with_suffix('.json.bak')
    if not path.is_file():
        if backup.is_file(): raise ValueError('成绩主文件缺失，请先恢复成绩。')
        return None
    if path.stat().st_size > 32 * 1024 * 1024 or backup.is_file() and backup.stat().st_size > 32 * 1024 * 1024:
        raise ValueError('成绩文件过大，请先检查。')
    raw = raw_config(path); validate(raw)
    if backup.is_file(): validate(raw_config(backup))
    if snap['kind'] == 'pack':
        updated = migrate(raw, snap['identity'], new_id, choices=choices)
    else:
        updated = migrate(raw, snap['pack_id'], new_pack_id, snap['identity'], new_id, choices)
    if updated == raw: return None
    return json.dumps(updated, ensure_ascii=False, indent=2).encode('utf-8')


def _apply_extension_edits(stage, raw, extension):
    from song_package import chart_reference, configured_chart_path, merge_difficulty_style
    from spc_converter import convert_file, only_anomaly_enabled, read_source

    charts = difficulty_values(raw, 'chart')
    slots = {slot for slot, reference in enumerate(charts) if reference}
    if extension.styles:
        merge_difficulty_style(raw, raw, {'difficulty_style': extension.style_slots()}, slots)
    if extension.videos:
        videos = anomaly_slots(raw.get('anomaly'))
        for slot, path in extension.videos.items():
            if slot in slots:
                videos[slot] = copy_anomaly(path, stage) if path is not None else None
        raw['anomaly'] = videos

    if not extension.screens:
        return
    for slot, enabled in extension.screens.items():
        if slot not in slots:
            continue
        source, source_key = configured_chart_path(stage, charts[slot])
        if only_anomaly_enabled(read_source(source, source_key)) == enabled:
            continue
        shared = any(other != slot and
                     configured_chart_path(stage, charts[other])[0].resolve() == source.resolve()
                     for other in slots)
        if shared:
            output = source.parent / f'ifce-screen-{uuid.uuid4().hex}-{slot}.spc'
            target_key = output.name
        else:
            output, target_key = source, source_key
        convert_file(source, 'v1', output=output, source_key=source_key, target_key=target_key,
                     overwrite=not shared, copy_sidecars=True, only_anomaly=enabled)
        if shared:
            reference = chart_reference(output.relative_to(stage).as_posix())
            charts[slot] = reference
            raw['chart'] = charts


def save(service, snap, new_id, new_folder, changes, choices=None, fail=None, target_pack=None,
         extension=None):
    service.require_write()
    new_id = valid_id(new_id)
    if pending(service): raise ValueError('请先恢复未完成的编辑。')
    form = snap
    snap = copy.deepcopy(form)
    parent = snap['folder'].parent
    destination_pack_id = snap['pack_id']
    if snap['kind'] == 'song' and target_pack is not None:
        parent = service._target(Path(target_pack), 'pack')
        destination_pack_id = read_pack(parent).pack_id
        snap['pack_guards'].update(pack_guards(parent))
    target = parent / folder_name(new_folder)
    if target.exists() and target != snap['folder']: raise ValueError('请更换文件夹名。')
    identities(service, snap, new_id)
    identity_changed = new_id != snap['identity'] or destination_pack_id != snap['pack_id']
    score_data = None
    if identity_changed:
        # Derive migration from the current game results, not an old edit form.
        snap['scores'] = scores(service)
        if choices and snap['scores'] != form.get('conflict_scores'):
            raise ValueError('处理冲突时成绩已有变化，请重新保存并确认。')
        try:
            score_data = score_bytes(service, snap, new_id, choices, destination_pack_id)
        except ScoreConflicts:
            service.require_score_write()
            form['conflict_scores'] = snap['scores']
            raise
    descriptors = {tuple(field['path']): field for field in fields(snap)}
    changes = {tuple(path): value for path, value in changes.items()}
    if any(path not in descriptors for path in changes): raise ValueError('请重新打开编辑表单。')
    def prepare(stage):
        raw = copy.deepcopy(snap['raw'])
        if new_id != snap['identity'] or snap['kind'] == 'pack' and 'id' not in raw and new_folder != snap['folder'].name:
            raw['id'] = new_id
        if snap['kind'] == 'pack' and 'name' not in raw and new_folder != snap['folder'].name:
            raw['name'] = read_pack(snap['folder']).title
        for path, value in changes.items():
            field = descriptors[path]
            if value == field['initial']: continue
            kind = field['kind']
            if path == ('copyright',):
                value = value.strip()
                if not value:
                    raw.pop('copyright', None)
                    continue
            elif kind == 'integer':
                try: value = int(value)
                except ValueError: raise ValueError(field['label'] + '请填写整数。') from None
                if path[0] == 'lv' and value < 0: raise ValueError('Rating 请填写非负整数。')
            elif kind == 'constant':
                from if_validation import parse_constant
                value = parse_constant(value)
            elif kind == 'time':
                try: value = float(value)
                except ValueError: raise ValueError('请填写预览秒数。') from None
                if not math.isfinite(value) or value < 0: raise ValueError('请填写非负预览秒数。')
            elif kind == 'anomaly':
                value = copy_anomaly(Path(value), stage) if str(value).strip() else None
                try:
                    raw['anomaly'] = anomaly_slots(raw.get('anomaly'))
                except ValueError:
                    raw['anomaly'] = [None] * 4
            elif isinstance(value, Crop):
                if snap['kind'] != 'pack' or path[0] != 'visuals' or path[1] not in VISUALS:
                    raise ValueError('裁剪只适用于曲包图片。')
                name = 'edited_' + uuid.uuid4().hex + '.png'
                save_crop(value, path[1], stage / name)
                if digest(value.source) != value.fingerprint:
                    raise ValueError('源图已变更，请重新选择并裁剪。')
                value = name
            elif kind in ('chart', 'image', 'background', 'audio'):
                if not str(value).strip(): value = None
                else:
                    source = Path(value); no_links(source)
                    if not source.is_file(): raise ValueError('请重新选择' + field['label'] + '。')
                    previous = digest(source)
                    suffix = source.suffix.lower()
                    name = 'edited_' + uuid.uuid4().hex
                    if kind == 'chart':
                        from song_package import chart_filename, chart_reference, configured_chart_path
                        from spc_converter import convert_file
                        from studio_project import find_chart_name_conflicts
                        slot = path[1]
                        name = chart_filename(raw['id'], slot)
                        conflicts = find_chart_name_conflicts(service.root, raw['id'], [slot],
                            ignore_folder=snap['folder'], physical_names=[name])
                        if conflicts:
                            raise ValueError('谱面文件名与其它歌曲冲突：' + str(conflicts[0]))
                        chart_path = stage / name
                        refs = difficulty_values(raw, 'chart')
                        old_chart = None
                        if refs[slot]:
                            old_chart, _ = configured_chart_path(stage, refs[slot])
                        if chart_path.exists():
                            if old_chart is None or chart_path.resolve() != old_chart.resolve() or any(
                                    ref and configured_chart_path(stage, ref)[0].resolve() == chart_path.resolve()
                                    for index, ref in enumerate(refs) if index != slot):
                                raise ValueError('谱面输出名称与其他难度或资源冲突：' + name)
                            for suffix in ('.text.json', '.spc.text.json', '.scene.json'):
                                chart_path.with_suffix(suffix).unlink(missing_ok=True)
                            if chart_path.resolve().name != name:
                                # Remove only the private staged copy so Windows uses the new spelling.
                                chart_path.unlink()
                        convert_file(source, 'v1', output=chart_path, target_key=name,
                                     overwrite=chart_path.exists(), copy_sidecars=True)
                        if chart_path.resolve().name != name:
                            raise ValueError('谱面文件的磁盘名称与配置不一致：' + name)
                    elif kind in ('image', 'background') and suffix != '.mp4':
                        from song_package import _copy_jacket
                        name += '.png'; _copy_jacket(source, stage / name, 1920, 1080)
                    elif kind == 'audio':
                        from song_package import _audio_suffix
                        name += _audio_suffix(source); shutil.copy2(source, stage / name)
                    else:
                        name += suffix; shutil.copy2(source, stage / name)
                    if digest(source) != previous: raise ValueError('选择的资源已有变化，请重新保存。')
                    value = chart_reference(name) if kind == 'chart' else name
            elif kind == 'text' and not str(value).strip() and not (snap['kind'] == 'pack' and path[0] in ('artist', 'description')):
                if len(path) == 1 and path[0] in ('charter', 'illust'): value = None
                else: raise ValueError('请填写' + field['label'] + '。')
            if len(path)==2 and isinstance(path[1],int) and path[0] in ('chart','lv','constant','sp','level_section_indicator','background') and not isinstance(raw.get(path[0]),list):
                raw[path[0]]=difficulty_values(raw,path[0])
            set_at(raw, path, value)
        if snap['kind'] == 'song':
            chart = raw.get('chart', [])
            if isinstance(chart, str): chart = [None, None, None, chart]
            if not isinstance(chart, list) or len(chart) != 4 or not any(chart):
                raise ValueError('请至少保留一个谱面。')
            if 'constant' in raw:
                from if_validation import validate_constant
                constants = raw['constant']
                if not isinstance(constants, list) or len(constants) != 4:
                    raise ValueError('constant 需要四个难度槽位。')
                for i, ref in enumerate(chart):
                    path = ('constant', i)
                    if not ref or (('chart', i) in changes and path not in changes):
                        constants[i] = None
                    validate_constant(constants[i])
                if not any(constants):
                    raw.pop('constant')
            if extension is not None:
                _apply_extension_edits(stage, raw, extension)
            from song_package import validate_configured_charts
            validate_configured_charts(stage, raw)
            for required in ('name', 'composer', 'song'):
                if raw.get(required) is None or raw.get(required) == '':
                    raise ValueError('请填写歌曲信息与音频。')
            preview = raw.get('preview_seconds')
            if isinstance(preview, list) and len(preview) == 2 and all(isinstance(v, (int, float)) for v in preview):
                if not all(math.isfinite(v) and v >= 0 for v in preview) or preview[1] <= preview[0]:
                    raise ValueError('预览结束请大于开始秒数。')
        (stage / snap['config_name']).write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
        if snap['kind'] == 'pack': read_pack(stage)

    def verify_identity():
        # A first result can arrive while a large folder is staged or published.
        if scores(service) == snap['scores']:
            return
        try:
            if score_bytes(service, snap, new_id, choices, destination_pack_id) is None:
                return
        except ScoreConflicts:
            pass
        raise ValueError('歌曲或曲包有新成绩，请重新保存以迁移成绩。')

    return publish(service, snap, target, prepare, score_data, fail,
                   verify_identity=verify_identity if identity_changed and score_data is None else None)
