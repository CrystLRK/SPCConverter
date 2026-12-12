"""Index outer packs without extracting all payloads; materialize one song."""
from pathlib import Path, PurePosixPath
from contextlib import contextmanager
import json
import stat
import tempfile
import zipfile
from automatic_ids import _configuration_json
from library_service import no_links
from disk_budget import copy_stream, ensure_space

def checked_name(name):
    name=name.replace('\\','/');relative=PurePosixPath(name)
    reserved={'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}
    if relative.is_absolute() or '..' in relative.parts or not relative.parts or any(
        part.endswith((' ','.')) or part.split('.')[0].casefold() in reserved or
        any(c in ':<>"|?*' or ord(c)<32 for c in part) for part in relative.parts):
        raise ValueError('曲包成员路径无效：'+name)
    return relative.as_posix()


class SongReference:
    def __init__(self, package, prefix=None, member=None):
        self.package=package;self.prefix=prefix;self.member=member
    def __str__(self):return str(self.package.path)+'!'+(self.member or self.prefix or '')
    def __eq__(self,other):return isinstance(other,SongReference) and str(self)==str(other)
    @contextmanager
    def materialize(self):
        package=self.package;package.check()
        with tempfile.TemporaryDirectory(prefix='spc-pack-song-') as temp:
            root=Path(temp)
            if self.member:
                info=package.members[self.member]
                output=root/Path(self.member).name
                with zipfile.ZipFile(package.path) as archive,archive.open(info.filename) as source:
                    copy_stream(source,output,info.file_size)
                yield output
            else:
                song_root=root/(PurePosixPath(self.prefix.rstrip('/')).name if self.prefix else package.path.stem)
                selected=[(name,info) for name,info in package.members.items() if name.startswith(self.prefix)]
                ensure_space(root,sum(info.file_size for _,info in selected))
                with zipfile.ZipFile(package.path) as archive:
                    for name,info in selected:
                        output=song_root/name[len(self.prefix):]
                        with archive.open(info.filename) as source:copy_stream(source,output,info.file_size)
                yield song_root


class IndexedPackage:
    def __init__(self,path):
        self.path=Path(path).resolve();no_links(self.path)
        self.stamp=self.fingerprint();self.members={};self.config={};self.paths=[]
        self.temporary=tempfile.TemporaryDirectory(prefix='spc-pack-metadata-')
        self.root=Path(self.temporary.name);self.title_hint=self.path.stem
        try:
            keys=set()
            with zipfile.ZipFile(self.path) as archive:
                for info in archive.infolist():
                    name=checked_name(info.filename);relative=PurePosixPath(name)
                    if stat.S_ISLNK(info.external_attr>>16):raise ValueError('曲包含符号链接：'+name)
                    if info.is_dir():continue
                    name=relative.as_posix();key=name.casefold()
                    if key in keys:raise ValueError('曲包成员重名：'+name)
                    keys.add(key);self.members[name]=info
                for name in self.members:
                    if any(str(parent).casefold() in keys for parent in PurePosixPath(name).parents if str(parent)!='.'):
                        raise ValueError('曲包文件与目录冲突：'+name)
                configs=[name for name in self.members if PurePosixPath(name).name in ('pack.json','pack_config.json')]
                parents={str(PurePosixPath(n).parent) for n in configs}
                if len(parents)>1:raise ValueError('包含多个曲包配置，请分别导入。')
                if configs:
                    name=next((n for n in configs if n.endswith('pack.json')),configs[0]);info=self.members[name]
                    if info.file_size>1024*1024:raise ValueError('曲包配置超过 1 MiB。')
                    self.config=_configuration_json(archive.read(info.filename).decode('utf-8-sig'))
                    if not isinstance(self.config,dict) or self.config.get('schemaVersion',1)!=1:raise ValueError('曲包配置格式无效。')
                    prefix=str(PurePosixPath(name).parent);prefix='' if prefix=='.' else prefix+'/'
                    def pictures(value):
                        if isinstance(value,str) and value:
                            path=PurePosixPath(value.replace('\\','/'))
                            if path.is_absolute() or '..' in path.parts:raise ValueError('曲包图片路径越界。')
                            info=self.members.get(prefix+path.as_posix())
                            if info is None:raise ValueError('曲包图片不存在：'+value)
                            output=self.root/path.as_posix()
                            if not output.exists():
                                with archive.open(info.filename) as stream:copy_stream(stream,output,info.file_size)
                        elif isinstance(value,(list,dict)):
                            for child in (value.values() if isinstance(value,dict) else value):pictures(child)
                    pictures(self.config.get('visuals',{}))
                song_roots=[]
                for name in self.members:
                    if PurePosixPath(name).name in ('if','infalsus.studio.json'):
                        parent=str(PurePosixPath(name).parent);prefix='' if parent=='.' else parent+'/'
                        if prefix not in song_roots:song_roots.append(prefix)
                for prefix in song_roots:
                    if not any(prefix!=other and prefix.startswith(other) for other in song_roots):
                        self.paths.append(SongReference(self,prefix=prefix))
                for name in self.members:
                    if name.lower().endswith(('.zip','.falsum')) and not any(name.startswith(prefix) for prefix in song_roots):
                        self.paths.append(SongReference(self,member=name))
            if not self.paths:raise ValueError('曲包内未找到歌曲。')
        except BaseException:self.close();raise
    def fingerprint(self):
        value=self.path.stat();return value.st_size,value.st_mtime_ns,value.st_ctime_ns
    def check(self):
        no_links(self.path)
        if self.stamp!=self.fingerprint():raise ValueError('曲包文件已变化，请重新添加。')
    def close(self):self.temporary.cleanup()
