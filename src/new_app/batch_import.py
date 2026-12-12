"""Validated, bounded batch items; conversion remains in the frozen backend."""
from dataclasses import dataclass
from pathlib import Path
import json
import shutil
import tempfile
from contextlib import contextmanager
from PIL import Image
from import_service import load_source, backgrounds, verify_native
from pack_library import load_studio_sky_alpha
from identity_contract import ordinal, valid_id
from library_service import no_links, digest
from existing_editor import pack_guards
from edit_transaction import manifest, pending
from song_package import (_normalized_song_spec, _validate_export_spec,
                          chart_filename, physical_chart_names, export_song_package, create_pack_folder)
from studio_project import find_chart_name_conflicts
from audio_resolution import detect_audio_format

MAX_SOURCE_BYTES = 512 * 1024 * 1024


def source_image(root):
    result = {}; size = 0
    for path in root.rglob('*'):
        no_links(path)
        if not path.is_file(): continue
        size += path.stat().st_size
        if len(result) >= 8192 or size > MAX_SOURCE_BYTES:
            raise ValueError('工程文件过多或超过 512 MiB。')
        result[path.relative_to(root).as_posix()] = digest(path)
    return result, size


@dataclass
class Item:
    path: Path
    source: object
    identity: str
    image: dict
    size: int
    background: Path | None = None
    native: bool = False
    confirmed: bool = False

    @property
    def title(self): return self.source.project.title

    @property
    def artist(self): return self.source.project.artist

    @property
    def slots(self): return tuple(d.index for d in self.source.project.non_empty_difficulties)

    def close(self): self.source.close()

    def spec(self, root, pack_name, folder=None):
        p = self.source.project
        spec = p.to_song_spec(self.identity, root, pack_folder_name=pack_name,
                              included_slots=self.slots, automatic_id=p.automatic_id)
        if folder is not None: spec.folder_name = folder
        spec.background = self.background
        return _normalized_song_spec(spec)


class BatchQueue:
    def __init__(self): self.items = []

    def load(self, path):
        from lazy_package import SongReference
        if isinstance(path,SongReference):
            if any(getattr(i,'origin',i.path)==path for i in self.items):raise ValueError('此来源已在列表中。')
            lease=path.materialize();real_path=lease.__enter__()
            try:
                item,candidates=self.load(real_path)
                item.origin=path;item.display_path=str(path);item._outer_lease=lease
                original_close=item.close
                def release():
                    try:original_close()
                    finally:
                        outer=getattr(item,'_outer_lease',None)
                        if outer:item._outer_lease=None;outer.__exit__(None,None,None)
                item.close=release
                return item,candidates
            except BaseException:
                lease.__exit__(*__import__('sys').exc_info());raise
        path = Path(path).resolve(); no_links(path)
        if any(i.path == path for i in self.items): raise ValueError('此来源已在列表中。')
        from package_sources import is_native, load_native
        if is_native(path):
            item = load_native(path)
            item.origin=path
            return item, []
        source = load_source(path)  # No chooser: ambiguous required audio is skipped.
        try:
            p = source.project
            identity = p.automatic_id.value if p.automatic_id else p.source_code_hint
            valid_id(identity)
            if not p.title.strip(): raise ValueError('缺少歌曲名称。')
            if detect_audio_format(p.audio) is None: raise ValueError('歌曲音频格式无效。')
            image, size = source_image(p.root)
            item = Item(path, source, identity, image, size, p.background)
            item.origin=path
            _validate_export_spec(item.spec(Path(tempfile.gettempdir()), 'Target'))
            if p.jacket:
                with Image.open(p.jacket) as picture: picture.verify()
            return item, backgrounds(source)
        except BaseException:
            source.close(); raise

    def append(self, item):
        if not item.confirmed: raise ValueError('请先确认背景。')
        if any(getattr(i,'origin',i.path)==getattr(item,'origin',item.path) for i in self.items):raise ValueError('此来源已在列表中。')
        item.background_digest = digest(item.background) if item.background is not None else None
        item.background_relative=None
        if item.background is not None and not item.native:
            try:item.background_relative=item.background.relative_to(item.source.project.root)
            except ValueError:pass
        item._queued=True
        self.items.append(item)
        item.close()
        lease=getattr(item,'_outer_lease',None)
        if lease:lease.__exit__(None,None,None);item._outer_lease=None

    def remove(self, item): self.items.remove(item); item.close()

    def close(self):
        for item in self.items: item.close()
        self.items.clear()


class BatchStopped(ValueError): pass


def check_library(service, pack):
    try:
        service.require_write(); service._target(pack.folder, 'pack')
        from pack_adapter import read_pack
        if read_pack(pack.folder).pack_id != pack.pack_id:raise ValueError('目标曲包身份已变化，请重新选择。')
        if pending(service):
            service.recovery_required = True
            raise ValueError('请先恢复未完成的编辑。')
    except Exception as ex: raise BatchStopped(str(ex)) from ex


def locate(service, pack, item):
    """Identity and physical directory checks are separate."""
    check_library(service, pack)
    matches = []
    for path in pack.folder.iterdir():
        no_links(path)
        if not path.is_dir() or not (path / 'if').is_file(): continue
        from automatic_ids import _configuration_json
        raw = _configuration_json((path / 'if').read_text(encoding='utf-8-sig'))
        if not isinstance(raw, dict): raise ValueError('请检查已有歌曲配置：' + path.name)
        identity = valid_id(raw.get('id', path.name))
        if ordinal(identity) == ordinal(valid_id(item.identity)): matches.append(path)
    if len(matches) > 1: raise ValueError('目标曲包中歌曲 ID 已重复：' + item.identity)
    expected = pack.folder / item.spec(service.root, pack.folder.name).folder_name
    if matches:
        return matches[0], manifest(matches[0])
    if expected.exists(): raise ValueError('目录同名但歌曲 ID 不同：' + expected.name)
    return expected, None


def import_one(service, pack, item, target, expected, fail=None, *, studio_sky_alpha=None):
    if studio_sky_alpha is None:
        studio_sky_alpha = load_studio_sky_alpha()
    if getattr(item,'_queued',False):
        queue=BatchQueue();origin=getattr(item,'origin',item.path)
        fresh=None
        try:
            fresh,_=queue.load(origin)
            if fresh.identity!=item.identity or fresh.image!=item.image:raise ValueError('源文件已有变化，请移除后重新添加。')
            fresh.confirmed=True;fresh.native=item.native
            relative=getattr(item,'background_relative',None)
            fresh.background=(fresh.source.project.root/relative) if item.background is not None and relative is not None else item.background
            fresh.background_digest=item.background_digest
            return import_one(service,pack,fresh,target,expected,fail,studio_sky_alpha=studio_sky_alpha)
        finally:
            if fresh:
                fresh.close()
                lease=getattr(fresh,'_outer_lease',None)
                if lease:lease.__exit__(None,None,None)
    check_library(service, pack)
    if not item.confirmed: raise ValueError('请先确认背景。')
    if item.background is not None and digest(item.background) != getattr(item, 'background_digest', None):
        raise ValueError('背景图片已有变化，请重新添加歌曲。')
    if source_image(item.source.project.root)[0] != item.image:
        raise ValueError('源文件已有变化，请移除后重新添加。')
    if item.native and item.background is not None:
        verify_native(Path(__file__).parent, service.game_root, item.background)
    live_target, live_image = locate(service, pack, item)
    if live_target != target or live_image != expected:
        raise ValueError('目标已有变化，请重新确认导入。')
    guards = pack_guards(pack.folder)
    from package_sources import NativeItem
    if isinstance(item, NativeItem):
        conflicts = find_chart_name_conflicts(service.root, item.identity, item.slots,
            ignore_folder=target, physical_names=[chart_filename(item.source.raw['id'], slot) for slot in item.slots])
        if conflicts:
            raise ValueError('谱面文件名与其它歌曲冲突：' + str(conflicts[0]))
        with tempfile.TemporaryDirectory(prefix='.batch-if-', dir=service.backups if service.backups.is_dir() else None) as temp:
            prepared = item.prepare(Path(temp) / 'song')
            from batch_transaction import publish
            return publish(service, target, prepared, guards, expected,
                           fail=fail, native_slots=set(item.slots))
    spec = item.spec(service.root, pack.folder.name, target.name)
    item.source.apply_studio_sky_alpha(spec.difficulties, studio_sky_alpha)
    conflicts = find_chart_name_conflicts(service.root, item.identity, item.slots,
        ignore_folder=target, physical_names=physical_chart_names(spec, item.slots).values())
    if conflicts: raise ValueError('谱面文件名与其它歌曲冲突：' + str(conflicts[0]))
    service.backups.mkdir(parents=True, exist_ok=True)
    from disk_budget import ensure_space, tree_size
    ensure_space(service.backups, item.size + (tree_size(target) if expected is not None else 0))
    # Staging is outside Charts. The original exporter's merge keeps missing slots.
    with tempfile.TemporaryDirectory(prefix='.batch-convert-', dir=service.backups) as temp:
        root = Path(temp); root_charts = root / 'Charts'
        staged_pack = create_pack_folder(root_charts, 'Target', pack.pack_id, pack.title)
        spec.output_root = root_charts; spec.pack_folder_name = staged_pack.folder.name
        if expected is not None:
            from disk_budget import copy_tree
            copy_tree(target, staged_pack.folder / spec.folder_name)
        converted = export_song_package(spec)
        from batch_transaction import publish
        return publish(service, target, converted.folder, guards, expected, fail=fail)
