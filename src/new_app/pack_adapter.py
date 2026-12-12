"""Read current Extension pack defaults without rewriting legacy configs."""
from pathlib import Path
from automatic_ids import _configuration_json
from pack_library import PackDirectory, PackScan, InvalidPackDirectory
from identity_contract import ordinal, valid_id


def read_pack(folder):
    for directory in (folder, *folder.parents):
        if directory.is_symlink() or directory.is_junction():
            raise ValueError('请重新选择曲包目录。')
    path = folder / 'pack.json'
    if not path.is_file():
        path = folder / 'pack_config.json'
    raw = _configuration_json(path.read_text(encoding='utf-8-sig'))
    if not isinstance(raw, dict) or raw.get('schemaVersion', 1) != 1:
        raise ValueError('请检查曲包配置。')
    identity = valid_id(raw.get('id', folder.name))
    value = raw.get('name', raw.get('title', folder.name))
    if isinstance(value, list):
        value = next((v for v in value if isinstance(v, str) and v.strip()), '')
    elif isinstance(value, dict):
        value = next((value.get(k) for k in ('sc', 'tc', 'en', 'ja', 'ko')
                      if isinstance(value.get(k), str) and value[k].strip()), '')
    if not isinstance(value, str) or not value.strip():
        raise ValueError('请填写曲包名称。')
    return PackDirectory(folder, identity, value, str(raw.get('artist') or ''),
        str(raw.get('description') or ''), str(raw.get('stylePackSlug') or 'act-4'),
        int(raw.get('sortOrder', 0)))


def scan_packs(root):
    parsed = []; invalid = []
    if root.is_dir():
        for folder in sorted(root.iterdir(), key=lambda p: ordinal(p.name)):
            if not folder.is_dir() or folder.name.startswith('.'):
                continue
            try:
                parsed.append(read_pack(folder))
            except (OSError, ValueError, TypeError) as error:
                invalid.append(InvalidPackDirectory(folder, str(error)))
    counts = {}
    for pack in parsed:
        key = ordinal(pack.pack_id); counts[key] = counts.get(key, 0) + 1
    valid = []
    for pack in parsed:
        if counts[ordinal(pack.pack_id)] != 1:
            invalid.append(InvalidPackDirectory(pack.folder, '曲包 ID 重复。'))
        else:
            valid.append(pack)
    return PackScan(tuple(sorted(valid, key=lambda p: (p.sort_order, ordinal(p.title)))), tuple(invalid))
