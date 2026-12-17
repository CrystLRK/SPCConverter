from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
from PIL import Image
import json,hashlib,math
from studio_project import load_studio_source,StudioProject,find_chart_name_conflicts
from falsum_project import load_falsum_project
from automatic_ids import AutomaticSongId
from extension_options import ExtensionEdits
from if_validation import parse_constant
from pack_library import load_studio_sky_alpha
from song_package import DifficultyInput,export_song_package,export_song_folder,_normalized_song_spec,physical_chart_names

@dataclass(frozen=True)
class DifficultyEdit:
    slot: int
    chart: Path
    rating: int
    indicator: str
    background: Path | None
    constant: float | None = None

@dataclass(frozen=True)
class ImportEdits:
    chart_designer: str
    jacket_designer: str
    audio: Path
    jacket_large: Path | None
    jacket_small: Path | None
    preview_audio: Path | None
    preview_start: float
    preview_end: float | None
    difficulties: tuple[DifficultyEdit, ...]
    extension: ExtensionEdits | None = None
    copyright: str = ""

def read_import_edits(fields,rows,extension=None):
    def file_value(value,label,required=False):
        text=str(value or '').strip()
        if not text:
            if required:raise ValueError('请选择'+label+'。')
            return None
        path=Path(text)
        if not path.is_file():raise ValueError('请重新选择'+label+'：'+text)
        return path
    def seconds(value,label,optional=False):
        text=str(value or '').strip()
        if optional and not text:return None
        try:number=float(text or '0')
        except ValueError:raise ValueError(label+'请填写秒数。') from None
        if not math.isfinite(number) or number<0:raise ValueError(label+'请填写非负秒数。')
        return number
    selected=[];seen=set()
    for row in rows:
        slot=int(row['slot'])
        if slot not in range(4) or slot in seen:raise ValueError('请检查难度槽位。')
        seen.add(slot)
        try:rating=int(str(row['rating']).strip() or '0')
        except ValueError:raise ValueError('Rating 请填写非负整数。') from None
        if rating<0:raise ValueError('Rating 请填写非负整数。')
        selected.append(DifficultyEdit(slot,file_value(row['chart'],'谱面',True),rating,str(row['indicator']).strip() or str(rating),file_value(row['background'],'难度背景'),
                                       parse_constant(row.get('constant', ''))))
    if not selected:raise ValueError('请选择一个难度。')
    start=seconds(fields['preview_start'],'预览开始');end=seconds(fields['preview_end'],'预览结束',True)
    return ImportEdits(str(fields['chart_designer']).strip(),str(fields['jacket_designer']).strip(),
        file_value(fields['audio'],'歌曲音频',True),file_value(fields['jacket_large'],'封面大图'),
        file_value(fields['jacket_small'],'封面小图'),file_value(fields['preview_audio'],'预览音频'),
        start,end if end is not None and end>start else None,tuple(selected),extension,
        copyright=str(fields.get("copyright") or "").strip())

@dataclass
class Source:
    project: StudioProject
    session: object | None
    kind: str
    def close(self):
        if self.session is not None:self.session.close()

    def apply_studio_sky_alpha(self, difficulties, enabled):
        if self.kind != 'IFS+' or not enabled:
            return
        originals = {row.index: row.chart.resolve() for row in self.project.difficulties
                     if row.chart is not None}
        for difficulty in difficulties:
            if difficulty.chart is not None:
                difficulty.studio_sky_alpha = (
                    originals.get(difficulty.slot) == difficulty.chart.resolve()
                )

def load_source(path: Path,audio_chooser=None):
    if path.suffix.casefold()=='.falsum' or path.is_dir() and not (path/'infalsus.studio.json').exists() and any(path.glob('*.falsum')):
        session=load_falsum_project(path,audio_chooser=audio_chooser)
        return Source(session.project,session,'Falsum')
    project,session=load_studio_source(path,audio_chooser=audio_chooser)
    return Source(project,session,'IFS+')

def backgrounds(source: Source):
    project=source.project;root=project.root.resolve();result=[];seen=set()
    explicit=[project.background,*[d.background for d in project.difficulties]]
    for p in explicit:
        if p and p.is_file() and p not in seen:result.append(p);seen.add(p)
    for i,p in enumerate(root.rglob('*')):
        if i>4096:break
        if not p.is_file() or p.suffix.casefold() not in {'.png','.jpg','.jpeg','.webp'}:continue
        resolved=p.resolve()
        if not resolved.is_relative_to(root) or p.is_symlink() or p==project.jacket:continue
        if any(x in p.name.casefold() for x in ['jacket','cover','thumb']):continue
        if any(x.endswith('.screen-assets') for x in p.parts):continue
        try:
            with Image.open(p) as image:w,h=image.size
            if w>=400 and h>=200 and (w/h>=1.35 or any(x in p.stem.casefold() for x in ('background','bg','wallpaper'))):
                if p not in seen:result.append(p);seen.add(p)
        except (OSError,ValueError):continue
    return result

def native_backgrounds(base: Path,game_root: Path | None):
    if game_root is None:return [],'请先选择本地游戏安装目录。'
    try:
        from native_background_service import catalog
        return catalog(game_root),''
    except Exception as ex:return [],'无法读取当前游戏背景目录：'+str(ex)

def verify_native(base: Path,game_root: Path,path: Path):
    rows,error=native_backgrounds(base,game_root)
    row=next((r for r in rows if r[1]==path),None)
    if row is None:raise ValueError(error or '所选静态背景不在当前资源索引中。')
    info=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'));bundle=game_root/'infalsus_Data/StreamingAssets/aa/StandaloneWindows64'/info['bundle']
    for p,expected in [(bundle,info['bundle_sha256']),(path,info['image_sha256'])]:
        if hashlib.sha256(p.read_bytes()).hexdigest().upper()!=expected:raise ValueError('静态背景来源校验不通过：'+p.name)

def import_project(source: Source,service,pack,*,identity,title,artist,slots,background=None,native_base=None,overwrite=False,folder_export=None,replace_difficulty_backgrounds=False,edits: ImportEdits | None=None):
    if folder_export is None:service.require_write();service._target(pack.folder,'pack')
    project=source.project
    automatic=project.automatic_id if project.automatic_id is not None and project.automatic_id.matches(identity) else None
    spec=project.to_song_spec(identity,service.root,pack_folder_name=pack.folder.name,included_slots=None if edits is not None else slots,automatic_id=automatic,overwrite=overwrite)
    spec.song_title=title;spec.artist=artist
    if edits is not None:
        if set(slots)!={row.slot for row in edits.difficulties}:raise ValueError('请重新选择导入难度。')
        spec.chart_designer=edits.chart_designer;spec.jacket_designer=edits.jacket_designer
        spec.copyright = edits.copyright
        spec.audio=edits.audio;spec.jacket_large=edits.jacket_large;spec.jacket_small=edits.jacket_small
        spec.preview_audio=edits.preview_audio;spec.preview_start_seconds=edits.preview_start;spec.preview_end_seconds=edits.preview_end
        extension = edits.extension or ExtensionEdits()
        spec.difficulties = [
            DifficultyInput(slot=row.slot, chart=row.chart, rating=row.rating, constant=row.constant,
                            level_section_indicator=row.indicator, background=row.background,
                            only_anomaly=extension.screens.get(row.slot))
            for row in edits.difficulties
        ]
        spec.difficulty_style = extension.style_slots()
        spec.anomaly_edits = extension.videos or None
    source.apply_studio_sky_alpha(spec.difficulties, load_studio_sky_alpha())
    if background is not None:
        if native_base is not None:verify_native(native_base,service.game_root,background)
    spec.background=background
    if replace_difficulty_backgrounds:
        for difficulty in spec.difficulties:difficulty.background=None
    spec=_normalized_song_spec(spec)
    if folder_export is None:
        target=pack.folder/spec.folder_name
        conflicts=find_chart_name_conflicts(service.root,spec.chart_id,slots,ignore_folder=target,physical_names=physical_chart_names(spec,slots).values())
        if conflicts:raise ValueError('内部代号与其它曲包中的谱面文件冲突：\n'+'\n'.join(str(p) for p in conflicts[:8]))
        if target.exists() and not overwrite:raise ValueError('请更换内部代号或目标曲包：'+spec.folder_name)
        service.require_write();return export_song_package(spec)
    spec.output_root=folder_export;return export_song_folder(spec)
