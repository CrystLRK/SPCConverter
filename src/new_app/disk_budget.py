"""Space admission for the actual destination volume, with bounded writes."""
from pathlib import Path
import os
import shutil
from library_service import no_links

CHUNK = 1024 * 1024
RESERVE = 16 * 1024 * 1024


class DiskSpaceError(OSError): pass


def ensure_space(path, needed):
    path = Path(path).resolve(); nearest = path
    while not nearest.exists(): nearest = nearest.parent
    if nearest.is_file(): nearest = nearest.parent
    free = shutil.disk_usage(nearest).free
    if free < needed + RESERVE:
        raise DiskSpaceError(f'磁盘空间不足：{path}\n需要 {needed + RESERVE:,} 字节，可用 {free:,} 字节。')


def copy_stream(source, target, expected):
    target = Path(target); no_links(target)
    ensure_space(target, expected); target.parent.mkdir(parents=True, exist_ok=True)
    written = 0; created = False
    try:
        with target.open('xb') as output:
            created = True
            while True:
                data = source.read(CHUNK)
                if not data: break
                written += len(data)
                if written > expected: raise ValueError('实际解包数据超过成员声明：' + target.name)
                ensure_space(target, len(data)); output.write(data)
        if written != expected: raise ValueError('成员数据长度不符：' + target.name)
    except BaseException:
        if created: target.unlink(missing_ok=True)
        raise


def tree_size(root):
    result = 0
    for folder, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            path = Path(folder)/name; no_links(path)
            if path.is_file(): result += path.stat().st_size
    return result


def copy_tree(source, target):
    source=Path(source);target=Path(target);no_links(source);no_links(target)
    ensure_space(target, tree_size(source));target.mkdir(parents=True,exist_ok=False)
    for folder,dirs,files in os.walk(source,followlinks=False):
        relative=Path(folder).relative_to(source)
        for name in dirs:
            no_links(Path(folder)/name);(target/relative/name).mkdir()
        for name in files:
            path=Path(folder)/name;no_links(path)
            with path.open('rb') as stream:copy_stream(stream,target/relative/name,path.stat().st_size)
