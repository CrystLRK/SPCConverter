"""Durable, recoverable object/score publication for the native library editor."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import shutil
import uuid
from contextlib import contextmanager
import msvcrt
from library_service import no_links, digest


def manifest(folder):
    no_links(folder)
    if not folder.is_dir():
        raise ValueError('请重新打开编辑对象。')
    result = {}
    for directory, dirs, files in os.walk(folder, followlinks=False):
        for name in dirs + files:
            path = Path(directory) / name; no_links(path)
            if path.is_file():
                result[path.relative_to(folder).as_posix()] = digest(path)
    return result


def scores(service):
    result = {}
    for name in ('custom-results.json', 'custom-results.json.bak'):
        path = service.game_root / 'InFalsusChartExt' / name; no_links(path)
        result[name] = digest(path) if path.is_file() else None
    return result


def write_bytes(path, data):
    path.parent.mkdir(parents=True, exist_ok=True); no_links(path.parent)
    temporary = path.with_name('.' + path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temporary.open('xb') as stream:
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def journal(entry, record):
    write_bytes(entry / 'edit-receipt.json', json.dumps(record, ensure_ascii=False,
        indent=2).encode('utf-8'))


def check_paths(service, record, live=True):
    if record['kind'] not in ('song', 'pack') or set(record['scores_before']) != {'custom-results.json', 'custom-results.json.bak'}:
        raise ValueError('请检查编辑事务记录。')
    source = Path(record['source']); target = Path(record['target'])
    for path in (source, target):
        no_links(path)
        if record['kind'] == 'pack':
            if path.parent != service.root: raise ValueError('请检查编辑目标目录。')
        else:
            if path.parent.parent != service.root: raise ValueError('歌曲路径已变化。')
            configs = (path.parent / 'pack.json', path.parent / 'pack_config.json')
            if live and not any(p.is_file() for p in configs):
                raise ValueError('原曲包已删除或改名，请先恢复曲包：' + path.parent.name)
            if path.parent != source.parent and not any(str(p) in record.get('pack_guards', {}) for p in configs):
                raise ValueError('请检查目标曲包。')
    return source, target


def check_pack_guards(service, record):
    for filename, expected in record.get('pack_guards', {}).items():
        path = Path(filename); no_links(path)
        if path.parent.parent != service.root or path.name not in ('pack.json','pack_config.json'):
            raise ValueError('请检查曲包配置路径。')
        if not path.is_file() or digest(path) != expected:
            raise ValueError('曲包信息已有变化，请重新打开编辑。')


def rollback(service, entry, record):
    service.require_write()
    source, target = check_paths(service, record)
    parked = entry / 'parked'
    if parked.exists():
        if target.exists():
            if manifest(target) != record['after']:
                raise ValueError('保存目标已有后续修改，请检查备份记录。')
            discarded = entry / 'discarded'
            if discarded.exists():
                raise ValueError('请检查未完成的恢复记录。')
            os.replace(target, discarded)
        if source.exists():
            raise ValueError('原目录已被占用，请先处理。')
        os.replace(parked, source)
    elif not source.exists() or manifest(source) != record['before']:
        raise ValueError('请检查原目录与事务备份。')
    if record['score_update']:
        current = scores(service)
        for name, original in record['scores_before'].items():
            if current[name] not in (original, record['scores_after'][name]):
                raise ValueError('成绩已有后续修改，请先处理恢复冲突。')
        for name, original in record['scores_before'].items():
            path = service.game_root / 'InFalsusChartExt' / name
            if original is None:
                path.unlink(missing_ok=True)
            else:
                before = entry / 'scores-before' / name
                if digest(before) != original:
                    raise ValueError('成绩备份校验失败。')
                write_bytes(path, before.read_bytes())
    record['state'] = 'rolled_back'; journal(entry, record)


@contextmanager
def writer_lock(service):
    service.require_write(); service.backups.mkdir(parents=True, exist_ok=True)
    lock_path = service.backups / '.edit.lock'; no_links(lock_path)
    with lock_path.open('a+b') as stream:
        if lock_path.stat().st_size == 0: stream.write(b'0'); stream.flush()
        stream.seek(0)
        try: msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError: raise ValueError('另一个编辑正在保存，请稍后重试。') from None
        try: yield
        finally:
            stream.seek(0); msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def publish(service, snapshot, target, prepare, score_data=None, fail=None):
    with writer_lock(service):
        return _publish(service, snapshot, target, prepare, score_data, fail)


def _publish(service, snapshot, target, prepare, score_data=None, fail=None):
    service.require_write()
    check_pack_guards(service, snapshot)
    source = snapshot['folder']
    if manifest(source) != snapshot['manifest'] or scores(service) != snapshot['scores']:
        raise ValueError('内容已有变化，请重新打开编辑。')
    if target.exists() and target != source:
        raise ValueError('请更换文件夹名。')
    entry = service.backups / ('edit_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8])
    entry.mkdir(parents=True, exist_ok=False); no_links(entry)
    stage = entry / 'stage'
    record = {'kind': snapshot['kind'], 'source': str(source), 'target': str(target),
        'pack_guards': snapshot.get('pack_guards', {}),
        'created': datetime.datetime.now().isoformat(), 'state': 'preparing',
        'before': snapshot['manifest'], 'scores_before': snapshot['scores'],
        'scores_after': snapshot['scores'], 'score_update': score_data is not None}
    score_changes = ({name: score_data for name in snapshot['scores']}
                     if isinstance(score_data, bytes) else score_data)
    check_paths(service, record); journal(entry, record)
    try:
        shutil.copytree(source, entry / 'before')
        if manifest(entry / 'before') != snapshot['manifest']:
            raise ValueError('内容已有变化，请重新打开编辑。')
        shutil.copytree(entry / 'before', stage)
        for name, value in snapshot['scores'].items():
            if value is not None:
                original = service.game_root / 'InFalsusChartExt' / name
                destination = entry / 'scores-before' / name
                destination.parent.mkdir(exist_ok=True)
                shutil.copy2(original, destination)
                if digest(destination) != value:
                    raise ValueError('成绩已有变化，请重新打开编辑。')
        prepare(stage)
        record['after'] = manifest(stage)
        if score_changes is not None:
            if set(score_changes) != set(snapshot['scores']):
                raise ValueError('请检查成绩事务文件。')
            record['scores_after'] = {name: hashlib.sha256(data).hexdigest() if data is not None else None
                                      for name, data in score_changes.items()}
        service.require_write()
        check_pack_guards(service, record)
        if manifest(source) != snapshot['manifest'] or scores(service) != snapshot['scores']:
            raise ValueError('内容已有变化，请重新打开编辑。')
        record['state'] = 'publishing'; journal(entry, record)
        if fail: fail('prepared')
        check_pack_guards(service, record)
        os.replace(source, entry / 'parked')
        if fail: fail('parked')
        record['state'] = 'parked'; journal(entry, record)
        if target.exists():
            raise ValueError('目标目录已被占用，请更换名称。')
        service.require_write(); check_pack_guards(service, record); os.replace(stage, target)
        if fail: fail('object_published')
        record['state'] = 'object_published'; journal(entry, record)
        if score_changes is not None:
            for name in snapshot['scores']:
                service.require_write()
                check_pack_guards(service, record)
                current = scores(service)
                if current[name] != snapshot['scores'][name]:
                    raise ValueError('成绩已有变化，请重新打开编辑。')
                path = service.game_root / 'InFalsusChartExt' / name
                if score_changes[name] is None: path.unlink(missing_ok=True)
                else: write_bytes(path, score_changes[name])
                if fail: fail('score_' + name)
        if manifest(target) != record['after'] or scores(service) != record['scores_after']:
            raise ValueError('保存后校验失败，请检查备份。')
        record['state'] = 'committed'; journal(entry, record)
        return target, entry
    except Exception:
        if record['state'] == 'preparing':
            record['state'] = 'aborted'; journal(entry, record)
        else:
            try: rollback(service, entry, record)
            except Exception:
                service.recovery_required = True
                raise
        raise


def history(service):
    result = []
    if not service.backups.is_dir(): return result
    no_links(service.backups)
    for entry in sorted(service.backups.glob('edit_*'), reverse=True):
        no_links(entry)
        path = entry / 'edit-receipt.json'
        if path.is_file():
            record = json.loads(path.read_text(encoding='utf-8'))
            check_paths(service, record, live=False)
            result.append((entry, record))
    from batch_transaction import history as batch_history
    result.extend(batch_history(service))
    for _, record in result:
        try:
            if record['state'] != 'committed': raise ValueError('记录状态：' + record['state'])
            if record.get('operation') == 'batch-import':
                service._target(Path(record['target']), 'song')
            else: check_paths(service, record)
            check_pack_guards(service, record)
            record['restore_status'] = '可检查恢复'
        except ValueError as error: record['restore_status'] = str(error)
    return result


def pending(service):
    return [(entry, r) for entry, r in history(service)
            if r['state'] not in ('committed', 'restored', 'rolled_back', 'aborted')]


def recover(service):
    service._recovering = True
    try:
        with writer_lock(service):
            for entry, record in pending(service):
                if record.get('operation') == 'batch-import':
                    from batch_transaction import rollback as rollback_batch
                    rollback_batch(service, entry, record)
                    continue
                if record['state'] == 'preparing':
                    record['state'] = 'aborted'; journal(entry, record)
                else:
                    rollback(service, entry, record)
        service.recovery_required = False
    finally:
        service._recovering = False


def restore(service, entry):
    entry = entry.resolve(); no_links(entry)
    if entry.parent != service.backups: raise ValueError('请重新选择备份。')
    if (entry / 'batch-receipt.json').is_file():
        from batch_transaction import restore as restore_batch
        return restore_batch(service, entry)
    record = json.loads((entry / 'edit-receipt.json').read_text(encoding='utf-8'))
    source, target = check_paths(service, record)
    check_pack_guards(service, record)
    if record['state'] != 'committed' or manifest(target) != record['after']:
        raise ValueError('内容已有后续修改，请先检查恢复目标。')
    if record['score_update'] and scores(service) != record['scores_after']:
        raise ValueError('成绩已有后续进度，请先处理恢复冲突。')
    if source.exists() and source != target: raise ValueError('请先移开原位置的同名目录。')
    service.require_write()
    # A reverse transaction keeps a complete current image before reverting.
    snapshot = {'folder': target, 'kind': record['kind'], 'manifest': record['after'],
                'pack_guards': record.get('pack_guards', {}),
                'scores': scores(service)}
    def prepare(stage):
        for child in list(stage.iterdir()):
            if child.is_dir(): shutil.rmtree(child)
            else: child.unlink()
        shutil.copytree(entry / 'before', stage, dirs_exist_ok=True)
        if manifest(stage) != record['before']: raise ValueError('备份内容校验失败。')
    score_changes = None
    if record['score_update']:
        score_changes = {}
        for name, value in record['scores_before'].items():
            before = entry / 'scores-before' / name
            if value is not None and digest(before) != value:
                raise ValueError('成绩备份校验失败。')
            score_changes[name] = before.read_bytes() if value is not None else None
    result, reverse = publish(service, snapshot, source, prepare, score_changes)
    record['state'] = 'restored'; journal(entry, record)
    return result
