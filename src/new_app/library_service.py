"""Native demo's real custom-library operations; original converter stays frozen."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib,json,os,uuid,datetime
import psutil
from automatic_ids import _configuration_json
from pack_library import PackDirectory, discover_game_installs
from pack_adapter import scan_packs
from song_package import create_pack_folder

def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def text(value, fallback=''):
    if isinstance(value,str): return value
    if isinstance(value,list): return next((text(v) for v in value if text(v)),fallback)
    if isinstance(value,dict): return text(value.get('zh-CN') or value.get('en') or next(iter(value.values()),''),fallback)
    return fallback

def resource(folder: Path,value) -> Path | None:
    value=text(value)
    if not value: return None
    p=Path(value)
    if p.is_absolute() or '..' in p.parts: return None
    p=(folder/p).resolve()
    return p if p.is_relative_to(folder.resolve()) and p.is_file() else None

def game_running() -> bool:
    for process in psutil.process_iter(['name']):
        if (process.info.get('name') or '').casefold()=='infalsus.exe': return True
    return False

@dataclass(frozen=True)
class Song:
    folder: Path
    title: str
    artist: str
    identity: str
    levels: str
    jacket: Path | None
    background: Path | None
    config_digest: str
    error: str=''
    indicators: str=''

@dataclass(frozen=True)
class LibraryPack:
    info: PackDirectory
    songs: tuple[Song,...]

def read_song(folder: Path) -> Song:
    config=folder/'if'
    try:
        raw=_configuration_json(config.read_text(encoding='utf-8-sig'))
        if not isinstance(raw,dict): raise ValueError('if root must be an object')
        from song_package import DIFFICULTY_SLOTS
        labels={int(k):v for k,v in DIFFICULTY_SLOTS}
        def slots(value,all_slots=False):
            if isinstance(value,list):return (value+[None]*4)[:4]
            return [value]*4 if all_slots else [None,None,None,value]
        charts=slots(raw.get('chart'));levels=slots(raw.get('lv'));specials=slots(raw.get('sp'))
        sections=slots(raw.get('level_section_indicator'),True);summary=[];indicators=[]
        for slot in (3,2,1,0):
            if not charts[slot]:continue
            value=levels[slot]
            try:rating=int(value) if value is not None and not isinstance(value,bool) else -1
            except (TypeError,ValueError):rating=-1
            summary.append(f'{labels[slot]} {rating if rating>=0 else "?"}')
            explicit=sections[slot];special=specials[slot]
            indicator=explicit if explicit is not None and str(explicit).strip() else special
            if indicator is None or not str(indicator).strip():indicator=str(rating) if rating>=0 else '?'
            indicators.append(str(indicator))
        return Song(folder,text(raw.get('name'),folder.name),text(raw.get('composer'),'Unknown'),text(raw.get('id'),folder.name),' / '.join(summary),resource(folder,raw.get('jacket_large') or raw.get('jacket')),resource(folder,raw.get('background')),digest(config),indicators=' / '.join(indicators))
    except Exception as ex:
        return Song(folder,folder.name,'','', '',None,None,digest(config) if config.is_file() else '',str(ex))

def atomic_json(path: Path,value) -> None:
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    os.replace(temp,path)

def no_links(path: Path) -> None:
    for p in [path,*path.parents]:
        if p.is_symlink() or p.is_junction(): raise ValueError('Refusing a symbolic link or junction: '+str(p))

class LibraryService:
    def __init__(self,game_root: Path,guard=None):
        no_links(game_root)
        self.game_root=game_root.resolve()
        self.root=self.game_root/'Charts'
        if not (self.game_root/'infalsus.exe').is_file() or not (self.game_root/'GameAssembly.dll').is_file():
            raise ValueError('请选择含 infalsus.exe 与 GameAssembly.dll 的正式游戏目录。')
        no_links(self.root)
        self.backups=self.game_root/'SPCConverter Backups'
        self.guard=guard or game_running
        self.recovery_required=False
        self._recovering=False

    def require_write(self):
        if self.recovery_required and not self._recovering:raise ValueError('请先恢复未完成的编辑。')
        no_links(self.root);no_links(self.backups)

    def require_score_write(self):
        self.require_write()
        if self.guard():
            raise ValueError('这次操作需要改写自制谱成绩。请退出 In Falsus 后重试。')

    def launch_game(self):
        if self.guard():
            return False
        exe = self.game_root / 'infalsus.exe'
        no_links(exe)
        if not exe.is_file() or not (self.game_root / 'GameAssembly.dll').is_file():
            raise ValueError('游戏文件已变动，请重新选择游戏目录。')
        install = next((item for item in discover_game_installs()
                        if item.install_dir == self.game_root), None)
        if self.guard():
            return False
        if install is not None:
            os.startfile(f'steam://rungameid/{install.app_id}')
        else:
            os.startfile(str(exe), cwd=str(self.game_root))
        return True

    def scan(self):
        scan=scan_packs(self.root);packs=[];errors=[]
        for item in scan.invalid: errors.append(f'{item.folder.name}: {item.reason}')
        for pack in scan.packs:
            try:
                no_links(pack.folder)
                songs=[]
                for folder in sorted(pack.folder.iterdir(),key=lambda p:p.name.casefold()):
                    if folder.name.startswith('.') or not folder.is_dir() or not (folder/'if').is_file(): continue
                    no_links(folder);songs.append(read_song(folder))
                packs.append(LibraryPack(pack,tuple(songs)))
            except Exception as ex:errors.append(f'{pack.folder.name}: {ex}')
        return packs,errors

    def _target(self,target: Path,kind: str,existing=True) -> Path:
        no_links(target)
        target=target.resolve()
        if kind=='pack':
            if target.parent!=self.root or target==self.root: raise ValueError('Invalid custom pack boundary')
            if existing and not ((target/'pack.json').is_file() or (target/'pack_config.json').is_file()):raise ValueError('Missing custom pack configuration')
        elif kind=='song':
            if target.parent.parent!=self.root: raise ValueError('Invalid custom song boundary')
            if not ((target.parent/'pack.json').is_file() or (target.parent/'pack_config.json').is_file()):raise ValueError('Missing parent custom pack configuration')
            if existing and not (target/'if').is_file():raise ValueError('Missing custom song configuration')
        else:raise ValueError('Invalid deletion kind')
        return target

    def create_pack(self,title: str,folder: str,pack_id: str):
        self.require_write()
        if not title.strip() or not pack_id.strip():raise ValueError('请填写曲包名称与内部代号。')
        if folder!=folder.strip(' .') or not folder or any(c in folder for c in '<>:"/\\|?*') or Path(folder).name!=folder or folder in ('.','..'):
            raise ValueError('曲包文件夹名称无效。')
        if folder.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}:raise ValueError('曲包文件夹名称为 Windows 保留名称。')
        self._target(self.root/folder,'pack',False)
        self.require_write()
        return create_pack_folder(self.root,folder,pack_id,title)

    def remove(self,target: Path,kind: str,expected_digest: str | None=None):
        self.require_write();target=self._target(target,kind)
        if expected_digest is not None and digest(target/'if')!=expected_digest:raise ValueError('歌曲配置已变化，请刷新后重新确认删除。')
        for directory,dirs,files in os.walk(target,followlinks=False):
            for name in dirs+files:no_links(Path(directory)/name)
        entry=self.backups/(datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8])
        entry.mkdir(parents=True,exist_ok=False)
        receipt={'kind':kind,'source':str(target),'charts_root':str(self.root),'created':datetime.datetime.now().isoformat(),'state':'prepared'}
        atomic_json(entry/'receipt.json',receipt)
        self.require_write();self._target(target,kind)
        os.replace(target,entry/'content')
        try:receipt['state']='removed';atomic_json(entry/'receipt.json',receipt)
        except Exception:
            if not target.exists():os.replace(entry/'content',target)
            raise
        return entry

    def history(self):
        no_links(self.backups)
        if not self.backups.is_dir():return []
        result=[]
        for p in sorted(self.backups.iterdir(),reverse=True):
            if not p.is_dir() or not (p/'content').is_dir():continue
            try:
                no_links(p);r=json.loads((p/'receipt.json').read_text(encoding='utf-8'))
                if Path(r['charts_root'])==self.root:result.append((p,r))
            except (OSError,ValueError,KeyError):continue
        return result

    def restore(self,entry: Path):
        self.require_write();no_links(entry)
        entry=entry.resolve()
        if entry.parent!=self.backups:raise ValueError('Invalid backup boundary')
        data=json.loads((entry/'receipt.json').read_text(encoding='utf-8'))
        if Path(data['charts_root'])!=self.root:raise ValueError('Backup belongs to another library')
        target=self._target(Path(data['source']),data['kind'],False)
        if target.exists():raise ValueError('请先移开原位置的同名目录，再恢复。')
        if not target.parent.is_dir():raise ValueError('请先恢复所属曲包，再恢复歌曲。')
        self.require_write();os.replace(entry/'content',target)
        try:data['state']='restored';atomic_json(entry/'receipt.json',data)
        except OSError:pass
        return target
