"""Read ready-to-play if folders and bounded multi-song archives."""
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
import copy
import json
import shutil
import tempfile
import zipfile
from automatic_ids import _configuration_json
from anomaly_media import read_warnings as anomaly_warnings
from identity_contract import valid_id, folder_name
from library_service import no_links, text
from studio_project import _extract_studio_archive
from spc_converter import read_source, convert_file, verify_path
from song_package import chart_filename, chart_reference, configured_chart_path, validate_configured_charts


@dataclass
class Package:
    root: Path
    paths: list
    config: dict
    temporary: object = None
    title_hint: str = ''
    def close(self):
        if self.temporary: self.temporary.cleanup()


def open_package(path):
    path = Path(path).resolve(); no_links(path); temporary = None
    if path.is_file():
        from lazy_package import IndexedPackage
        return IndexedPackage(path)
    try:
        root = path
        candidates = []
        def walk(folder):
            no_links(folder)
            if (folder / 'if').is_file() or (folder / 'infalsus.studio.json').is_file():
                candidates.append(folder); return
            for child in sorted(folder.iterdir()):
                no_links(child)
                if child.name.startswith('.'): continue
                if child.is_dir(): walk(child)
                elif child.suffix.lower() in ('.falsum', '.zip'): candidates.append(child)
        walk(root)
        configs = [p for p in root.rglob('*') if p.name in ('pack.json', 'pack_config.json')]
        if len({p.parent for p in configs}) > 1:
            raise ValueError('包含多个曲包配置，请分别导入。')
        config = {}
        if configs:
            config_path = next((p for p in configs if p.name == 'pack.json'), configs[0])
            config = _configuration_json(config_path.read_text(encoding='utf-8-sig'))
            if not isinstance(config, dict): raise ValueError('曲包配置必须为 JSON 对象。')
            if config.get('schemaVersion', 1) != 1: raise ValueError('曲包配置版本无效。')
            root = config_path.parent
        if not candidates: raise ValueError('曲包内未找到歌曲。')
        return Package(root, candidates, config, temporary, path.stem if path.is_file() else path.name)
    except BaseException:
        if temporary: temporary.cleanup()
        raise


class NativeSource:
    def __init__(self, root, raw, temporary=None):
        self.root = root; self.raw = raw; self.temporary = temporary
        self.project = SimpleNamespace(root=root, title=text(raw.get('name'), root.name),
                                       artist=text(raw.get('composer'), ''))
    def close(self):
        if self.temporary: self.temporary.cleanup()


@dataclass
class NativeItem:
    path: Path
    source: NativeSource
    identity: str
    image: dict
    size: int
    charts: dict
    warnings: list
    confirmed: bool = True
    native: bool = False
    background: object = None
    media_warnings: list[str] = field(default_factory=list)
    @property
    def title(self): return self.source.project.title
    @property
    def artist(self): return self.source.project.artist
    @property
    def slots(self): return tuple(self.charts)
    def close(self): self.source.close()
    def spec(self, root, pack_name, folder=None):
        return SimpleNamespace(folder_name=folder or folder_name(self.source.root.name))

    def prepare(self, target):
        from disk_budget import copy_tree
        copy_tree(self.source.root, target)
        raw = copy.deepcopy(self.source.raw)
        original = raw['chart']
        before = original[:] if isinstance(original, list) else [None, None, None, original]
        refs = [None] * 4
        expected = {slot: chart_filename(raw['id'], slot) for slot in self.charts}
        unchanged = set()
        replaced = set()
        with tempfile.TemporaryDirectory(prefix='.native-charts-', dir=target.parent) as temp:
            converted = Path(temp)
            for slot, source in self.charts.items():
                name = expected[slot]
                refs[slot] = chart_reference(name)
                _, old_key = configured_chart_path(self.source.root, before[slot])
                relative = source.resolve().relative_to(self.source.root.resolve())
                parsed = read_source(source, source_key=old_key)
                if relative == Path(name) and relative.name == name and parsed.kind == 'v1' and old_key == name:
                    unchanged.add(relative)
                    continue
                convert_file(source, 'v1', output=converted / name, source_key=old_key,
                             target_key=name, copy_sidecars=True)
                replaced.add(relative)
            for relative in replaced - unchanged:
                old = target / relative
                old.unlink()
                for suffix in ('.text.json', '.spc.text.json', '.scene.json', '.screen.json'):
                    sidecar = old.with_suffix(suffix)
                    if sidecar.is_file():
                        sidecar.unlink()
            for file in converted.rglob('*'):
                if not file.is_file():
                    continue
                destination = target / file.relative_to(converted)
                if destination.exists():
                    if file.parent != converted and destination.is_file() and file.read_bytes() == destination.read_bytes():
                        continue
                    raise ValueError('原生导入目标文件与现有资源冲突：' + str(destination.relative_to(target)))
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(file, destination)
        if 'constant' in raw:
            raw['constant'] = [value if refs[i] else None for i, value in enumerate(raw['constant'])]
        if refs != before or raw.get('constant') != self.source.raw.get('constant'):
            raw['chart'] = refs if isinstance(original, list) else refs[3]
            (target / 'if').write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
        validate_configured_charts(target, raw, expected)
        return target


def load_native(path):
    from batch_import import source_image
    path = Path(path).resolve(); no_links(path); temporary = None
    try:
        root = path
        if path.is_file():
            temporary = tempfile.TemporaryDirectory(prefix='spc-if-')
            root = Path(temporary.name); _extract_studio_archive(path, root)
            configs = list(root.rglob('if'))
            if len(configs) != 1: raise ValueError('歌曲压缩包需要包含一个 if。')
            root = configs[0].parent
        config = root / 'if'
        if config.stat().st_size > 1024 * 1024: raise ValueError('if 配置超过 1 MiB。')
        raw = _configuration_json(config.read_text(encoding='utf-8-sig'))
        json.dumps(raw, allow_nan=False)
        from if_validation import validate
        validate(raw)
        identity = valid_id(raw.get('id'))
        for key in ('chart', 'lv', 'sp', 'level_section_indicator', 'background'):
            value = raw.get(key)
            if isinstance(value, list) and len(value) != 4:
                raise ValueError('if 的 ' + key + ' 需要四个难度槽位。')
        refs = raw.get('chart')
        if isinstance(refs, str): refs = [None, None, None, refs]
        if not isinstance(refs, list) or len(refs) != 4: raise ValueError('if 的 chart 格式无效。')
        charts = {}; warnings = []; optional_media = []
        media_warnings = anomaly_warnings(root, raw.get('anomaly'))
        for slot, ref in enumerate(refs):
            if ref is None or ref == '': continue
            try:
                if not isinstance(ref, str): raise ValueError('谱面路径必须为字符串。')
                chart, source_key = configured_chart_path(root, ref)
                no_links(chart)
                if chart.suffix.lower() not in ('.spc','.sam'): raise ValueError('谱面文件需要为 .spc 或 .sam。')
                from chart_validation import validate_standard_chart
                parsed = read_source(chart, source_key=source_key)
                validate_standard_chart(parsed.standard)
                if parsed.kind == 'v1':
                    verify_path(chart, source_key)
                else:
                    with tempfile.TemporaryDirectory(prefix='spc-preflight-') as trial:
                        convert_file(chart, target_format='v1', output=Path(trial) / (chart.stem+'.spc'))
                chart_filename(raw['id'], slot)
                charts[slot] = chart
                if slot in media_warnings:
                    optional_media.append(('MIN','EVO','ULT','FBD')[slot] + '：' + media_warnings[slot])
            except Exception as ex: warnings.append(('MIN','EVO','ULT','FBD')[slot] + '：' + str(ex))
        if not charts: raise ValueError('没有可导入难度。\n' + '\n'.join(warnings))
        image, size = source_image(root)
        return NativeItem(path, NativeSource(root, raw, temporary), identity, image, size, charts,
                          warnings, media_warnings=optional_media)
    except BaseException:
        if temporary: temporary.cleanup()
        raise


def is_native(path):
    if path.is_dir(): return (path / 'if').is_file()
    if path.suffix.lower() == '.zip':
        with zipfile.ZipFile(path) as archive:
            return any(Path(n.replace('\\', '/')).name == 'if' for n in archive.namelist())
    return False


def create_imported_pack(service, title, folder, identity, package):
    """Preserve pack metadata and referenced visuals, outside Charts."""
    from edit_transaction import writer_lock
    from pack_adapter import read_pack
    from song_package import create_pack_folder
    from identity_contract import ordinal
    import os
    folder_name(folder); valid_id(identity)
    with writer_lock(service):
        service.require_write()
        target = service.root / folder; service._target(target, 'pack', False)
        if target.exists(): raise ValueError('曲包文件夹已存在。')
        packs, _ = service.scan()
        if any(ordinal(p.info.pack_id) == ordinal(identity) for p in packs): raise ValueError('曲包 ID 已存在。')
        service.backups.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.pack-import-', dir=service.backups) as temp:
            built = create_pack_folder(Path(temp), folder, identity, title)
            raw = copy.deepcopy(package.config); raw['id'] = identity
            if text(raw.get('name'), text(raw.get('title'))) != title: raw['name'] = title
            raw.setdefault('name', title)
            def pictures(value):
                if isinstance(value, str) and value:
                    relative = Path(value)
                    if relative.is_absolute() or '..' in relative.parts: raise ValueError('曲包图片路径越界。')
                    source = package.root / relative; no_links(source)
                    if not source.is_file(): raise ValueError('曲包图片不存在：' + value)
                    output = built.folder / relative
                    if output.name in ('pack.json','pack_config.json'):raise ValueError('曲包图片路径与配置冲突。')
                    output.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, output)
                elif isinstance(value, list):
                    for child in value:pictures(child)
                elif isinstance(value, dict):
                    for child in value.values():pictures(child)
            pictures(raw.get('visuals', {}))
            (built.folder / 'pack.json').write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding='utf-8')
            read_pack(built.folder); service.require_write();service.root.mkdir(exist_ok=True)
            os.replace(built.folder, target)
        return read_pack(target)
