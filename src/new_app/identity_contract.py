"""Extension identity contracts, independent of filename normalization."""
from pathlib import Path
import json
import sys
import unicodedata
from automatic_ids import validate_automatic_id

_base = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
_upper = {int(k): v for k, v in json.loads(
    (_base / 'data/dotnet-ordinal-upper.json').read_text(encoding='utf-8-sig')).items()}


def ordinal(value):
    return ''.join(chr(_upper.get(ord(c), ord(c))) for c in value)


def base_name(identity):
    units = identity.encode('utf-16-le')
    chars = [int.from_bytes(units[i:i + 2], 'little') for i in range(0, len(units), 2)]
    return 'IFCE_' + ''.join(chr(c) if c < 128 and
        (chr(c).isalnum() or chr(c) in '_-') else '_' for c in chars)


def valid_id(value):
    validate_automatic_id(value)
    whitespace = lambda c: c in '\t\n\v\f\r\u0085' or unicodedata.category(c) in {'Zs', 'Zl', 'Zp'}
    start = 0; end = len(value)
    while start < end and whitespace(value[start]): start += 1
    while end > start and whitespace(value[end - 1]): end -= 1
    return value[start:end]


def folder_name(value):
    if not value or value != value.strip(' .') or value in ('.', '..') or any(
            c in '<>:"/\\|?*' or ord(c) < 32 for c in value):
        raise ValueError('请填写有效的文件夹名。')
    stem = value.split('.')[0].upper()
    if stem in {'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$',
                *('COM' + c for c in '123456789¹²³'), *('LPT' + c for c in '123456789¹²³')}:
        raise ValueError('请更换文件夹名。')
    return value
