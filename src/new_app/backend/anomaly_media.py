"""Optional MP4 metadata on the four existing difficulty slots of a song."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
from typing import Any


def expand_slots(value: Any) -> list[Any]:
    if value is None or isinstance(value, str):
        return [value] * 4
    if isinstance(value, list) and len(value) == 4:
        return value.copy()
    raise ValueError("if.anomaly 需要包内 MP4 路径或四个难度槽。")


def relative_mp4(value: Any) -> Path:
    if not isinstance(value, str):
        raise ValueError("异象片头需要包内 MP4 路径。")
    parts = value.replace("\\", "/").split("/")
    if any(not part or part.endswith((".", " ")) or
           re.search(r'[<>:"|?*\x00-\x1f]', part) for part in parts):
        raise ValueError("异象片头路径含非法路径段。")
    path = Path(*parts)
    if path.suffix.lower() != ".mp4":
        raise ValueError("异象片头只接受 MP4。")
    return path


def _reject_links(path: Path) -> None:
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            return
        if (stat.S_ISLNK(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("异象片头路径不能包含链接：" + str(component))


@contextmanager
def _open_mp4(path: Path):
    _reject_links(path)
    if path.suffix.lower() != ".mp4" or not path.is_file():
        raise ValueError("找不到可读的异象片头 MP4：" + str(path))
    with path.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size == 0:
            raise ValueError("异象片头 MP4 文件为空：" + str(path))
        yield stream


def read_warnings(folder: Path, value: Any) -> dict[int, str]:
    """Unavailable optional media does not invalidate a playable chart."""
    try:
        slots = expand_slots(value)
    except ValueError as exc:
        return dict.fromkeys(range(4), str(exc))
    warnings = {}
    for slot, reference in enumerate(slots):
        if reference is None:
            continue
        try:
            with _open_mp4(folder / relative_mp4(reference)):
                pass
        except (ValueError, OSError) as exc:
            warnings[slot] = str(exc)
    return warnings


def _digest(stream) -> str:
    digest = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(block)
    return digest.hexdigest()


def _check_staged_target(target: Path, digest: str) -> bool:
    _reject_links(target)
    if not target.exists():
        return False
    with _open_mp4(target) as source:
        if _digest(source) != digest:
            raise ValueError("异象片头文件名与现有资源冲突：" + target.name)
    return True


def copy_source(source: Path, stage: Path) -> str:
    """Copy author media into the private stage and verify its content."""
    with _open_mp4(source) as media:
        digest = _digest(media)
        name = f"anomaly-{digest}.mp4"
        target = stage / name
        if not _check_staged_target(target, digest):
            media.seek(0)
            with target.open("xb") as output:
                shutil.copyfileobj(media, output, length=1024 * 1024)
            _check_staged_target(target, digest)
        return name


def stage_sources(sources: Path | list[Path | None], stage: Path,
                  selected_slots: set[int]) -> str | list[str | None]:
    if isinstance(sources, Path):
        return copy_source(sources, stage)
    if not isinstance(sources, list) or len(sources) != 4:
        raise ValueError("异象片头需要一个 MP4 文件或四个难度槽。")
    names = {}
    slots = []
    for slot, source in enumerate(sources):
        if slot not in selected_slots:
            slots.append(None)
            continue
        if source is not None and not isinstance(source, Path):
            raise ValueError("异象片头需要本地 MP4 文件。")
        if source is not None and source not in names:
            names[source] = copy_source(source, stage)
        slots.append(names.get(source))
    return slots


def check_merge_targets(stage: Path, incoming: Any) -> None:
    """Prevent staged video from overwriting an unrelated file in an old package."""
    for name in set(expand_slots(incoming)) - {None}:
        digest = name.removeprefix("anomaly-").removesuffix(".mp4")
        _check_staged_target(stage / name, digest)


def merge_slots(previous: Any, incoming: Any, selected_slots: set[int]) -> Any:
    if len(selected_slots) == 4:
        return incoming
    try:
        result = expand_slots(previous)
    except ValueError:
        result = [None] * 4
    fresh = expand_slots(incoming)
    for slot in selected_slots:
        result[slot] = fresh[slot]
    return result
