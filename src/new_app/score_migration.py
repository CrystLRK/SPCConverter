"""Identity-only custom score migration. Best records are copied intact."""
import copy
from identity_contract import ordinal, base_name


def member(obj, name, default=None):
    key = next((k for k in obj if ordinal(k) == ordinal(name)), None)
    return obj[key] if key is not None else default


def set_member(obj, name, value):
    key = next((k for k in obj if ordinal(k) == ordinal(name)), name)
    obj[key] = value


def key(entry):
    # Tuple equality matches the length-delimited .NET composite identity.
    return tuple(ordinal(member(entry, k, '')) for k in ('packId', 'songId', 'difficulty'))


def validate(document):
    if not isinstance(document, dict) or member(document, 'schemaVersion') != 1:
        raise ValueError('请检查自制谱成绩文件版本。')
    entries = member(document, 'entries', [])
    if not isinstance(entries, list):
        raise ValueError('请检查自制谱成绩条目。')
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or not all(isinstance(member(entry, field), str)
                and member(entry, field).strip() for field in ('packId', 'songId', 'difficulty', 'baseName')):
            raise ValueError('请检查自制谱成绩身份。')
        identity = key(entry)
        if identity in seen:
            raise ValueError('自制谱成绩存在重复记录，请先处理。')
        seen.add(identity)
        best = member(entry, 'best')
        if not isinstance(best, dict):
            raise ValueError('请检查自制谱成绩数据。')
        for group in ('tap', 'hold', 'skyArea', 'flick'):
            counts = member(best, group, {})
            if not isinstance(counts, dict):
                raise ValueError('请检查自制谱判定数据。')
            for name in ('none', 'miss', 'nearEarly', 'nearLate', 'perfectEarly', 'perfectLate', 'shiny'):
                value = member(counts, name, 0)
                if type(value) is not int or not 0 <= value <= 65535:
                    raise ValueError('请检查自制谱判定数值。')
        if member(entry, 'difficulty') not in ('MIN', 'EVO', 'ULT', 'FBD'):
            raise ValueError('请检查自制谱成绩难度。')
        for name, low, high in [('lamp', 0, 255), ('clear', 0, 255), ('maxCombo', 0, 65535),
                                ('pace', -32768, 32767), ('score', 0, 2**64 - 1),
                                ('secondsSinceEpochUtc', 0, 2**64 - 1)]:
            value = member(best, name, 0)
            if type(value) is not int or not low <= value <= high:
                raise ValueError('请检查自制谱成绩数值。')
    return document


class ScoreConflicts(ValueError):
    def __init__(self, conflicts):
        super().__init__('请选择成绩处理方式。')
        self.conflicts = conflicts


def migrate(document, old_pack, new_pack, old_song=None, new_song=None, choices=None):
    validate(document)
    result = copy.deepcopy(document)
    entries = member(result, 'entries', [])
    original = {key(e): e for e in entries}
    moving = []
    for entry in entries:
        if ordinal(member(entry, 'packId')) != ordinal(old_pack):
            continue
        if old_song is not None and ordinal(member(entry, 'songId')) != ordinal(old_song):
            continue
        updated = copy.deepcopy(entry)
        set_member(updated, 'packId', new_pack)
        if new_song is not None:
            set_member(updated, 'songId', new_song)
            set_member(updated, 'baseName', base_name(new_song))
        moving.append((entry, updated))
    if not moving:
        return result
    moving_keys = {key(old) for old, updated in moving}
    collisions = []
    for old, updated in moving:
        destination = key(updated)
        if destination in original and destination not in moving_keys:
            token = '|'.join(str(len(v)) + ':' + v for v in destination)
            if not choices or choices.get(token) not in ('source', 'target'):
                collisions.append({'token': token, 'source': old, 'target': original[destination]})
    if collisions:
        raise ScoreConflicts(collisions)
    output = [e for e in entries if key(e) not in moving_keys]
    for old, updated in moving:
        destination = key(updated)
        target = next((e for e in output if key(e) == destination), None)
        if target is not None:
            token = '|'.join(str(len(v)) + ':' + v for v in destination)
            if choices[token] == 'target':
                continue
            output.remove(target)
        output.append(updated)
    set_member(result, 'entries', output)
    validate(result)
    return result
