"""Per-song batch publication, persistent backup and restart recovery."""
from pathlib import Path
import datetime
import json
import os
import shutil
import uuid
from library_service import no_links
from edit_transaction import manifest, writer_lock, write_bytes, check_pack_guards
from disk_budget import copy_tree, ensure_space, tree_size
from automatic_ids import _configuration_json
from song_package import merge_difficulty_style, validate_configured_charts


def journal(entry, record):
    write_bytes(entry / 'batch-receipt.json', json.dumps(record, ensure_ascii=False, indent=2).encode('utf-8'))


def validate(service, entry, record):
    no_links(entry)
    if entry.parent != service.backups or record.get('operation') != 'batch-import':
        raise ValueError('请检查批量导入记录。')
    target = Path(record['target']); no_links(target)
    if target.parent.parent != service.root or record.get('source') != str(target):
        raise ValueError('请检查导入目标目录。')
    if record['state'] not in ('preparing', 'publishing', 'committed', 'rolled_back', 'restored', 'aborted'):
        raise ValueError('请检查导入记录状态。')
    return target


def history(service):
    result = []
    if service.backups.is_dir():
        for entry in sorted(service.backups.glob('batch_*'), reverse=True):
            path = entry / 'batch-receipt.json'; no_links(path)
            if path.is_file():
                record = json.loads(path.read_text(encoding='utf-8'))
                validate(service, entry, record); result.append((entry, record))
    return result


def rollback(service, entry, record):
    target = validate(service, entry, record)
    service.require_write()
    parked = entry / 'parked'
    if record['state'] == 'preparing':
        record['state'] = 'aborted'; journal(entry, record); return
    if parked.exists():
        if target.exists():
            if manifest(target) != record['after']:
                raise ValueError('导入目标已有后续修改，请检查备份：' + str(entry))
            os.replace(target, entry / 'discarded')
        if not target.parent.is_dir():
            raise ValueError('请先恢复所属曲包：' + target.parent.name)
        os.replace(parked, target)
    elif record['before'] is None:
        if target.exists():
            if manifest(target) != record['after']:
                raise ValueError('导入目标已变化，请检查备份：' + str(entry))
            os.replace(target, entry / 'discarded')
    elif not target.is_dir() or manifest(target) != record['before']:
        raise ValueError('原歌曲已有变化，请检查备份：' + str(entry))
    record['state'] = 'rolled_back'; journal(entry, record)


def publish(service, target, prepared, guards, expected, fail=None, *, native_slots=None):
    """Prepared folder is converted outside Charts. Never write scores."""
    with writer_lock(service):
        service.require_write(); service._target(target, 'song', False)
        from edit_transaction import pending
        if pending(service):
            service.recovery_required = True
            raise ValueError('请先恢复未完成的编辑。')
        check_pack_guards(service, {'pack_guards': guards})
        actual = manifest(target) if target.exists() else None
        if actual != expected:
            raise ValueError('歌曲已有变化，请重新确认覆盖。')
        # Both copies coexist with the current target and converted folder.
        # Same-volume renames add no payload; existing bytes are not counted twice.
        ensure_space(service.backups, tree_size(prepared) + (tree_size(target) if actual is not None else 0))
        entry = service.backups / ('batch_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8])
        entry.mkdir(exist_ok=False)
        record = dict(operation='batch-import', kind='song', source=str(target), target=str(target),
                      created=datetime.datetime.now().isoformat(), state='preparing',
                      before=actual, after=manifest(prepared), pack_guards=guards)
        journal(entry, record)
        try:
            if actual is not None:
                copy_tree(target, entry / 'before')
                if manifest(entry / 'before') != actual:
                    raise ValueError('备份期间歌曲已有变化。')
            copy_tree(prepared, entry / 'stage')
            stage = entry / 'stage'
            if manifest(stage) != record['after']:
                raise ValueError('导入暂存校验失败。')
            config_path = stage / 'if'
            config_text = config_path.read_text(encoding='utf-8-sig')
            config = json.loads(config_text) if native_slots is None else _configuration_json(config_text)
            if native_slots is not None and actual is not None:
                previous = _configuration_json((entry / 'before' / 'if').read_text(encoding='utf-8-sig'))
                if not isinstance(previous, dict):
                    raise ValueError('现有歌曲配置无法解析。')
                merged = dict(config)
                merge_difficulty_style(merged, previous, config, native_slots)
                if merged != config:
                    write_bytes(config_path, json.dumps(merged, ensure_ascii=False, indent=2).encode('utf-8'))
                    record['after'] = manifest(stage)
                    config = merged
            validate_configured_charts(stage, config)
            service.require_write(); check_pack_guards(service, record)
            if (manifest(target) if target.exists() else None) != actual:
                raise ValueError('歌曲已有变化，请重新确认覆盖。')
            if fail: fail('prepared')
            record['state'] = 'publishing'; journal(entry, record)
            if target.exists(): os.replace(target, entry / 'parked')
            if fail: fail('parked')
            service.require_write(); check_pack_guards(service, record)
            if target.exists(): raise ValueError('目标目录已被占用。')
            os.replace(entry / 'stage', target)
            if fail: fail('published')
            if manifest(target) != record['after']: raise ValueError('导入后校验失败。')
            record['state'] = 'committed'; journal(entry, record)
            return target, entry
        except Exception:
            try: rollback(service, entry, record)
            except Exception:
                service.recovery_required = True
                raise
            raise


def restore(service, entry):
    with writer_lock(service):
        record = json.loads((entry / 'batch-receipt.json').read_text(encoding='utf-8'))
        target = validate(service, entry, record)
        if record['state'] != 'committed': raise ValueError('该记录已处理。')
        service._target(target, 'song'); check_pack_guards(service, record)
        if manifest(target) != record['after']: raise ValueError('歌曲已有后续修改，请先检查恢复目标。')
        if record['before'] is not None and manifest(entry / 'before') != record['before']:
            raise ValueError('原歌曲备份校验失败。')
        ensure_space(service.backups, tree_size(target) +
                     (tree_size(entry / 'before') if record['before'] is not None else 0))
        # Reverse action has its own journal, including the absent-before case.
        reverse = service.backups / ('batch_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8])
        reverse.mkdir()
        undo = dict(record, state='preparing', before=record['after'], after=record['before'],
                    created=datetime.datetime.now().isoformat())
        journal(reverse, undo)
        try:
            copy_tree(target, reverse / 'before')
            if manifest(reverse / 'before') != record['after']: raise ValueError('恢复前备份校验失败。')
            if record['before'] is not None:
                copy_tree(entry / 'before', reverse / 'stage')
                if manifest(reverse / 'stage') != record['before']: raise ValueError('恢复暂存校验失败。')
            service.require_write(); check_pack_guards(service, record)
            if manifest(target) != record['after']: raise ValueError('歌曲已有后续修改。')
            undo['state'] = 'publishing'; journal(reverse, undo)
            os.replace(target, reverse / 'parked')
            if record['before'] is not None: os.replace(reverse / 'stage', target)
            undo['state'] = 'committed' if record['before'] is not None else 'restored'
            journal(reverse, undo)
            record['state'] = 'restored'; journal(entry, record)
            return target
        except Exception:
            try: rollback(service, reverse, undo)
            except Exception:
                service.recovery_required = True
                raise
            raise
