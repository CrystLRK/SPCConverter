"""if JSON shapes from StartupIfConfigReader; no metadata regeneration."""
from pathlib import Path
import math
import re
from decimal import Decimal
from identity_contract import valid_id


def nonempty(value, label):
    if not isinstance(value, str) or not value.strip(): raise ValueError(label + ' 需要非空文字。')


def faces(value, label, required=False):
    if value is None:
        if required: raise ValueError('if 缺少 ' + label + '。')
        return
    if isinstance(value, str): nonempty(value,label); return
    if isinstance(value, dict):
        rows=[child for key,child in value.items() if key.strip().lower() in ('sc','tc','en','ja','ko')]
        if not rows: raise ValueError(label + ' 缺少语言字段。')
        for row in rows:
            if isinstance(row,list) and len(row)==4:
                for child in row:
                    if child is not None:nonempty(child,label)
            else:nonempty(row,label)
        if required and not any(isinstance(r,str) or any(c is not None for c in r) for r in rows):raise ValueError(label+' 为空。')
        return
    if isinstance(value,list) and len(value) in (4,5):
        if len(value)==5 and all(isinstance(r,list) and len(r)==4 for r in value):
            for row in value:
                for child in row:
                    if child is not None:nonempty(child,label)
        else:
            for child in value:
                if len(value)==4 and child is None:continue
                nonempty(child,label)
        if required and not any(any(c is not None for c in row) if isinstance(row,list) else row is not None for row in value):raise ValueError(label+' 为空。')
        return
    raise ValueError(label + ' 需要文字、语言配置或四/五项数组。')


def resource(value, label, extensions, required=False):
    if value is None:
        if required:raise ValueError('if 缺少 '+label+'。')
        return
    values = value if isinstance(value,list) else [value]
    if isinstance(value,list) and len(value)!=4:raise ValueError(label+' 需要四个槽位。')
    if required and not values[0]:raise ValueError(label+' 第一槽不能为空。')
    for child in values:
        if child is None:continue
        nonempty(child,label);path=Path(child)
        if path.is_absolute() or '..' in path.parts or ':' in child or path.suffix.lower() not in extensions:
            raise ValueError(label+' 路径格式无效。')


def validate_constant(value):
    if value is None:
        return
    if (type(value) not in (int, float) or value <= 0 or
            not Decimal(str(value)).is_finite() or Decimal(str(value)).as_tuple().exponent < -1 or
            value > 79228162514264337593543950335):
        raise ValueError('定数请填写正数，最多一位小数，或留空。')


def parse_constant(text):
    text = str(text).strip()
    if not text:
        return None
    if not re.fullmatch(r'[0-9]+(?:\.[0-9])?', text):
        raise ValueError('定数请填写正数，最多一位小数，或留空。')
    value = int(text) if '.' not in text else float(text)
    validate_constant(value)
    if Decimal(str(value)) != Decimal(text):
        raise ValueError('定数超出可精确保存范围。')
    return value


def validate(raw):
    if not isinstance(raw,dict):raise ValueError('if 必须为 JSON 对象。')
    if raw.get('schemaVersion') is not None and (isinstance(raw['schemaVersion'],bool) or str(raw['schemaVersion'])!='1'):
        raise ValueError('if 配置版本无效。')
    valid_id(raw.get('id'))
    for key in ('name','composer'):faces(raw.get(key),key,True)
    for key in ('illust','charter'):faces(raw.get(key),key)
    for key in ('song','preview_audio'):resource(raw.get(key),key,{'.ogg','.wav','.mp3'},key=='song')
    for key in ('jacket','jacket_large','jacket_small'):resource(raw.get(key),key,{'.png','.jpg','.jpeg'})
    resource(raw.get('background'),'background',{'.png','.jpg','.jpeg','.webp','.mp4'})
    if 'constant' in raw:
        constants = raw['constant']
        if not isinstance(constants, list) or len(constants) != 4:
            raise ValueError('constant 需要四个难度槽位。')
        for value in constants:
            validate_constant(value)
    for key in ('lv','sp','level_section_indicator'):
        value=raw.get(key)
        if value is None:continue
        values=value if isinstance(value,list) else [value]
        if isinstance(value,list) and len(value)!=4:raise ValueError(key+' 需要四个槽位。')
        for child in values:
            if child is None:continue
            if key=='lv':
                if isinstance(child,bool) or not isinstance(child,(str,int)):raise ValueError('lv 需要整数。')
                try:number=int(child)
                except ValueError:raise ValueError('lv 需要整数。') from None
                if number < -2147483648 or number>2147483647 or isinstance(value,list) and number<0:raise ValueError('lv 数值无效。')
            elif key=='sp':
                if isinstance(child,bool) or not isinstance(child,(str,int,float)):raise ValueError('sp 需要文字或数字。')
            else:nonempty(child,key)
    value=raw.get('preview_seconds')
    if value is not None:
        if not isinstance(value,list):raise ValueError('preview_seconds 需要数组。')
        windows=[value] if len(value)==2 and not isinstance(value[0],list) else value
        if not 1<=len(windows)<=4 or windows[0] is None:raise ValueError('预览时间格式无效。')
        for window in windows:
            if window is None:continue
            if not isinstance(window,list) or len(window)!=2:raise ValueError('预览区间需要开始和结束。')
            try:
                if any(isinstance(v,bool) for v in window):raise ValueError()
                start,end=map(float,window)
            except (TypeError,ValueError):raise ValueError('预览时间需要数字。') from None
            if not math.isfinite(start) or not math.isfinite(end) or end<start:raise ValueError('预览时间范围无效。')
