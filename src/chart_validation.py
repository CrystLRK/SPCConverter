from __future__ import annotations

from scene_program import SceneError, validate_chart_scene
from special_screen import validate_payload as validate_special_screen

from fractions import Fraction
import math
from typing import Any, Mapping


MASK32 = 0xFFFFFFFF
MASK64 = 0xFFFFFFFFFFFFFFFF
TIMING_GROUP_MASK = 0x1FFFFFFF
TIMING_GROUP_FLOAT_EXACT_MAX = 1 << 24
NOINPUT_BIT = 0x80000000
NOCLIP_BIT = 0x40000000

TRACKMOVE_MAGIC = 0x54524B
SHOWTEXT_MAGIC = 0x545854
AUDIOOFFSET_MAGIC = 0x414F46
SCENECONTROL_MAGIC = 0x53434E
SCENE_HIDEGROUP = 2
SCENE_SCREEN = 3
SCENE_GROUP_ALPHA = 5
SCENE_ANOMALY_SCREEN = 6
HIDEGROUP_FLAGS = (SCENECONTROL_MAGIC << 8) | SCENE_HIDEGROUP
NORMAL_SCREEN_FLAGS = (SCENECONTROL_MAGIC << 8) | SCENE_SCREEN
GROUP_ALPHA_FLAGS = (SCENECONTROL_MAGIC << 8) | SCENE_GROUP_ALPHA
ANOMALY_SCREEN_FLAGS = (SCENECONTROL_MAGIC << 8) | SCENE_ANOMALY_SCREEN
SIGNED_INT_MAX = (1 << 31) - 1
SCREEN_EFFECT_IDS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10}
SETCOLOR_MAGIC = 0x434F4C
LINE_MAGIC = 0x4C494E
ARC_MAGIC = 0x415243
FLICK3D_MAGIC = 0x464C33
BOMBAREA_MAGIC = 0x424D41
TIMINGGROUP_ANGLE_MAGIC = 0x544741
SUPPORTED_MARKERS = {
    TRACKMOVE_MAGIC,
    SHOWTEXT_MAGIC,
    AUDIOOFFSET_MAGIC,
    SCENECONTROL_MAGIC,
    SETCOLOR_MAGIC,
    LINE_MAGIC,
    ARC_MAGIC,
    FLICK3D_MAGIC,
    BOMBAREA_MAGIC,
    TIMINGGROUP_ANGLE_MAGIC,
}


class ChartValidationError(ValueError):
    pass


def _fail(path: str, message: str) -> None:
    raise ChartValidationError(f"{path}: {message}")


def _integer(value: Any, path: str) -> int:
    if isinstance(value, bool):
        _fail(path, "必须是整数")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        _fail(path, f"必须是整数，得到 {value!r}")
    # Do not route our own rejection through an exception handler. Comparing
    # exact numeric values also keeps large int/Fraction/Decimal precision.
    if not isinstance(value, (int, str)) and value != number:
        _fail(path, f"必须是整数值，得到 {value!r}")
    return number


def _finite(value: Any, path: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ChartValidationError(f"{path}: 必须是数值，得到 {value!r}") from exc
    if not math.isfinite(number):
        _fail(path, f"必须是有限数值，得到 {value!r}")
    return number


def _group_flags(value: Any, path: str) -> tuple[int, int, bool, bool]:
    raw = _integer(value, path) & MASK64
    high = (raw >> 32) & MASK32
    group = high & TIMING_GROUP_MASK
    noinput = bool(high & NOINPUT_BIT)
    noclip = bool(high & NOCLIP_BIT)
    unknown = high & ~(
        TIMING_GROUP_MASK | NOINPUT_BIT | NOCLIP_BIT
    ) & MASK32
    if unknown:
        _fail(path, f"包含未知 group 高位 0x{unknown:08X}")
    if group == 0 and (noinput or noclip):
        _fail(path, "timinggroup 模式位存在但 group id 为 0")
    if group > TIMING_GROUP_FLOAT_EXACT_MAX:
        _fail(
            path,
            "timinggroup id 超过 float 精确整数范围 "
            f"({TIMING_GROUP_FLOAT_EXACT_MAX})，无法无损编码",
        )
    return raw & MASK32, group, noinput, noclip


def _fractions(value: Any, path: str) -> list[Fraction]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        _fail(path, "fractions 必须包含四个分数对")
    result: list[Fraction] = []
    for index, pair in enumerate(value):
        pair_path = f"{path}[{index}]"
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            _fail(pair_path, "分数对必须是两个整数")
        numerator = _integer(pair[0], f"{pair_path}[0]")
        denominator = _integer(pair[1], f"{pair_path}[1]")
        if denominator == 0:
            _fail(pair_path, "分母不能为 0")
        result.append(Fraction(numerator, denominator))
    return result


def _note_type(note: Mapping[str, Any], path: str) -> int:
    note_type = _integer(note.get("type"), f"{path}.type")
    if note_type not in (1, 2, 3, 4, 5):
        _fail(f"{path}.type", f"不支持的 note type {note_type}")
    return note_type


def _validate_note(note: Any, index: int) -> None:
    path = f"notes[{index}]"
    if not isinstance(note, Mapping):
        _fail(path, "note 必须是对象")
    note_type = _note_type(note, path)
    start_ms = _integer(note.get("timeMs"), f"{path}.timeMs")
    end_ms = _integer(note.get("endMs"), f"{path}.endMs")
    if start_ms < 0:
        _fail(f"{path}.timeMs", "不能为负数")
    if note_type != 3 and end_ms < start_ms:
        _fail(f"{path}.endMs", "不能早于 timeMs")

    fractions = _fractions(note.get("fractions"), f"{path}.fractions")
    flags = _integer(note.get("flags", 0), f"{path}.flags") & MASK32
    line = _integer(note.get("line", 0), f"{path}.line")

    if note_type in (1, 2) and flags & 0x10000000:
        allowed = (0x10000000, 0x10008000) if note_type == 1 else (0x10000000,)
        center, end_center, width, end_width = note["fractions"]
        if (flags not in allowed or note.get("track") != 1 or (note_type == 1 and end_ms != start_ms)
                or center != end_center or width != end_width or center[1] != width[1]
                or width[0] <= 0 or width[1] <= 0 or end_ms > 2147483647
                or not -2147483648 <= center[0] <= 2147483647
                or max(width) > 2147483647):
            _fail(path, "自由地键需要一致的中心、正宽度和正分母")
    elif note_type == 1 and flags & 0x04000000:
        if flags not in (0x04000000, 0x0C000000):
            _fail(f"{path}.flags", "skynote 不能混用其它音符标记")
        if end_ms != start_ms or _integer(note.get("track"), f"{path}.track") != 4:
            _fail(path, "skynote 必须是 Sky 层的瞬时音符")
        if fractions[2] <= 0:
            _fail(f"{path}.fractions", "skynote 宽度必须大于0")
        if flags & 0x08000000:
            if fractions[1] != fractions[3] or not math.isfinite(float(fractions[1])):
                _fail(f"{path}.fractions", "3D skynote 高度必须有限且一致")
        elif fractions[0] != fractions[1] or fractions[2] != fractions[3]:
            _fail(f"{path}.fractions", "skynote 必须有一致中心和正宽度")
    elif note_type in (1, 2):
        lane_number = fractions[0] * 4
        if lane_number.denominator != 1 or not 0 <= lane_number <= 5:
            _fail(f"{path}.fractions[0]", "地键轨道必须在 0..5")
        width_number = fractions[2] * 4
        if width_number.denominator != 1 or width_number < 0:
            _fail(f"{path}.fractions[2]", "地键宽度不能为负数")
    elif note_type == 4:
        direction = _integer(
            note.get("flick", (flags >> 8) & 0xFF),
            f"{path}.flick",
        )
        if direction not in (4, 16):
            _fail(f"{path}.flick", "只支持右 4 或左 16")
    elif note_type == 5:
        left_ease = _integer(
            note.get("leftEase", 0), f"{path}.leftEase")
        right_ease = _integer(
            note.get("rightEase", 0), f"{path}.rightEase")
        if left_ease not in (0, 1, 2):
            _fail(f"{path}.leftEase", "必须是 0、1 或 2")
        if right_ease not in (0, 1, 2):
            _fail(f"{path}.rightEase", "必须是 0、1 或 2")
    else:
        magic = (flags >> 8) & 0xFFFFFF
        if magic not in SUPPORTED_MARKERS:
            _fail(path, f"不支持的 type3 marker magic 0x{magic:06X}")
        if magic == TRACKMOVE_MAGIC:
            ease = flags & 0xFF
            if ease not in (0, 1, 2, 3):
                _fail(f"{path}.flags", "trackmove ease 必须在 0..3")
        elif magic == SCENECONTROL_MAGIC:
            mode = flags & 0xFF
            if mode not in (1, 2, SCENE_SCREEN, 4, SCENE_GROUP_ALPHA,
                            SCENE_ANOMALY_SCREEN, 7):
                _fail(f"{path}.flags", "不支持的 scenecontrol mode")
            if mode == 7:
                (alpha, den), (target, unit), (duration, one), *spare = note["fractions"]
                if (not 0 <= alpha <= 255 or den != 255 or not 0 <= target <= 4
                        or unit != 1 or any(tuple(x) != (0, 1) for x in spare)
                        or end_ms != 0 or not 0 <= duration <= 2147483647 or one != 1 or line != 0 or note.get("track") != 4):
                    _fail(path, "无效的 huddisplay 参数")
            if mode == SCENE_SCREEN:
                try:
                    validate_special_screen(
                        int(note.get("line", 0)), end_ms,
                        [float(v[0]) / float(v[1]) for v in note["fractions"]])
                except ValueError as exc:
                    _fail(path, str(exc))
        elif magic == SETCOLOR_MAGIC:
            mode = flags & 0xFF
            if mode not in (0, 1):
                _fail(f"{path}.flags", "setcolor mode 必须是 0 或 1")
        elif magic == LINE_MAGIC:
            ease = flags & 0xFF
            if ease not in (0, 1, 2, 3, 4, 5, 6, 7):
                _fail(f"{path}.flags", "line ease 必须在 0..7")
            if end_ms < start_ms:
                _fail(f"{path}.endMs", "line duration 不能为负数")
            for pair_index, name in enumerate(
                    ("startX", "startY", "endX", "endY")):
                if not math.isfinite(float(fractions[pair_index])):
                    _fail(
                        f"{path}.fractions[{pair_index}]",
                        f"line {name} 必须是有限数值",
                    )
        elif magic == ARC_MAGIC:
            ease = flags & 0xFF
            if ease not in (0, 1, 2, 3, 4, 5, 6, 7):
                _fail(f"{path}.flags", "arc ease 必须在 0..7")
            if end_ms < start_ms:
                _fail(f"{path}.endMs", "arc duration 不能为负数")
            for pair_index, name in enumerate(
                    ("startX", "startY", "endX", "endY")):
                if not math.isfinite(float(fractions[pair_index])):
                    _fail(
                        f"{path}.fractions[{pair_index}]",
                        f"arc {name} 必须是有限数值",
                    )
        elif magic == FLICK3D_MAGIC:
            direction = flags & 0xFF
            if direction not in (4, 16):
                _fail(f"{path}.flags", "3D flick direction 只能是 4 或 16")
            if not math.isfinite(float(fractions[2])):
                _fail(f"{path}.fractions[2]", "3D flick y 必须是有限数值")
        elif magic == BOMBAREA_MAGIC:
            target = _integer(note.get("line"), f"{path}.line")
            if target < 0:
                _fail(f"{path}.line", "bombarea 目标 note id 不能为负数")
        elif magic == TIMINGGROUP_ANGLE_MAGIC:
            group = _integer(note.get("line"), f"{path}.line")
            if not 1 <= group <= TIMING_GROUP_MASK:
                _fail(f"{path}.line", "timinggroup angle group 必须在 1..掩码范围")
            if note.get("timeMs") != 0 or note.get("endMs") != 0:
                _fail(path, "timinggroup angle 元数据时间必须为 0")
            for slot, name in ((2, "noshadow"), (3, "ignoremirror")):
                if tuple(note["fractions"][slot]) not in ((0, 1), (1, 1)):
                    _fail(f"{path}.fractions[{slot}]", f"{name} 必须为 0/1 或 1/1")
            for pair_index, name in enumerate(("anglex", "angley")):
                if fractions[pair_index].denominator != 1:
                    _fail(
                        f"{path}.fractions[{pair_index}]",
                        f"{name} 必须是整数",
                    )

    if note_type != 3:
        _group_flags(line, f"{path}.line")


def _validate_event(event: Any, index: int) -> None:
    path = f"events[{index}]"
    if not isinstance(event, Mapping):
        _fail(path, "event 必须是对象")
    event_type = _integer(event.get("type"), f"{path}.type")
    time_ms = _integer(event.get("timeMs"), f"{path}.timeMs")
    if time_ms < 0:
        _fail(f"{path}.timeMs", "不能为负数")

    if event_type == 0:
        _finite(event.get("value"), f"{path}.value")
    elif event_type in (1, 2):
        bpm = _finite(event.get("bpm"), f"{path}.bpm")
        if bpm == 0:
            _fail(f"{path}.bpm", "必须大于 0")
        _finite(event.get("speed", 0.0), f"{path}.speed")
    elif event_type == 3:
        flags = _integer(event.get("flags", 0), f"{path}.flags")
        lane = flags & 0xFF
        if lane > 5:
            _fail(f"{path}.flags", "lane index 必须在 0..5")
        if flags & ~0x1FF:
            _fail(f"{path}.flags", "包含未知 lane 标志位")
    elif event_type == 5:
        group = _integer(event.get("speed"), f"{path}.speed")
        if not 1 <= group <= TIMING_GROUP_FLOAT_EXACT_MAX:
            _fail(
                f"{path}.speed",
                "timinggroup id 必须在 1.."
                f"{TIMING_GROUP_FLOAT_EXACT_MAX}，否则 float 编码会丢整数",
            )
        _finite(event.get("value"), f"{path}.value")
        group_bpm = _finite(event.get("groupBpm", 0.0), f"{path}.groupBpm")
        if abs(group_bpm) > 3.4028234663852886e38:
            _fail(f"{path}.groupBpm", "超出有限 binary32 范围")
    else:
        _fail(f"{path}.type", f"不支持的 event type {event_type}")


def validate_new_scene_controls(notes: list[dict[str, Any]]) -> None:
    """Check grouped targets and SCN 5/6 in standard and binary inputs."""
    normal_screen = False
    anomaly_screen = False
    anomaly_declaration = False
    for index, note in enumerate(notes):
        flags = int(note.get("flags", 0)) & MASK32
        if flags == HIDEGROUP_FLAGS:
            path = f"notes[{index}]"
            group = _integer(note.get("line"), f"{path}.line")
            if not 1 <= group <= TIMING_GROUP_MASK:
                _fail(f"{path}.line", "hidegroup 需要非主组编号")
            continue
        if flags == NORMAL_SCREEN_FLAGS:
            normal_screen = normal_screen or int(note["type"]) == 3
            continue
        if flags not in (GROUP_ALPHA_FLAGS, ANOMALY_SCREEN_FLAGS):
            continue

        path = f"notes[{index}]"
        if int(note["type"]) != 3:
            _fail(f"{path}.type", "SCN 5/6 必须使用 type 3 容器")
        time_ms = _integer(note.get("timeMs"), f"{path}.timeMs")
        end_ms = _integer(note.get("endMs"), f"{path}.endMs")
        group = _integer(note.get("line"), f"{path}.line")
        if _integer(note.get("track"), f"{path}.track") != 4:
            _fail(f"{path}.track", "SCN 5/6 必须使用 Sky 层")
        if not 0 <= time_ms <= SIGNED_INT_MAX:
            _fail(f"{path}.timeMs", "SCN 5/6 时间超出非负 int32 范围")
        pairs = tuple(
            tuple(_integer(value, f"{path}.fractions[{i}][{j}]")
                  for j, value in enumerate(pair))
            for i, pair in enumerate(note["fractions"])
        )
        if any(not -SIGNED_INT_MAX - 1 <= n <= SIGNED_INT_MAX or
               not -SIGNED_INT_MAX - 1 <= d <= SIGNED_INT_MAX or d == 0
               for n, d in pairs):
            _fail(f"{path}.fractions", "SCN 5/6 需要可编码的 int32 分数对")

        if flags == GROUP_ALPHA_FLAGS:
            if not 1 <= group <= TIMING_GROUP_MASK or end_ms != 0:
                _fail(path, "alpha 需要非主组编号和固定为 0 的 End")
            (alpha, alpha_den), (duration, duration_den), spare2, spare3 = pairs
            if (not 0 <= alpha <= 255 or alpha_den != 255 or duration < 0
                    or duration_den != 1 or spare2 != (0, 1) or spare3 != (0, 1)):
                _fail(f"{path}.fractions", "alpha 载荷必须为 (alphaByte,255)、"
                      "(durationMs,1) 及两个 (0,1)")
            continue

        if group == 0:
            if time_ms != 0 or end_ms != 0 or pairs != ((0, 1),) * 4:
                _fail(path, "ONLY_ANOMALY 空声明必须使用全零载荷")
            if anomaly_declaration:
                _fail(path, "ONLY_ANOMALY 空声明只能出现一次")
            anomaly_declaration = True
        else:
            if not 0 < group <= MASK64 or not 0 <= end_ms <= SIGNED_INT_MAX:
                _fail(path, "ONLY_ANOMALY SCREEN 组字段或过渡时间越界")
            try:
                validate_special_screen(group, end_ms, [n / d for n, d in pairs])
            except ValueError as exc:
                _fail(path, str(exc))
            anomaly_screen = True

    if normal_screen and (anomaly_screen or anomaly_declaration):
        _fail("notes", "普通 SCREEN (SCN 3) 不能与 ONLY_ANOMALY (SCN 6) 混用")
    if anomaly_declaration and anomaly_screen:
        _fail("notes", "有 SCREEN 事件时不能同时写 ONLY_ANOMALY 空声明")


def validate_standard_chart(
    obj: Mapping[str, Any],
) -> None:
    if not isinstance(obj, Mapping):
        raise ChartValidationError("标准谱面根节点必须是对象")
    notes = obj.get("notes")
    events = obj.get("events", [])
    if not isinstance(notes, list):
        _fail("notes", "必须是数组")
    if not isinstance(events, list):
        _fail("events", "必须是数组")
    group_records = {}
    for index, note in enumerate(notes):
        _validate_note(note, index)
        if note["type"] == 3 and (int(note.get("flags", 0)) >> 8) & 0xFFFFFF == TIMINGGROUP_ANGLE_MAGIC:
            value = note["fractions"]
            if group_records.setdefault(note["line"], value) != value:
                _fail(f"notes[{index}]", "同一时间组的角度或开关冲突")
        note_index = _integer(
            note.get("index"), f"notes[{index}].index")
        if note_index != index:
            _fail(
                f"notes[{index}].index",
                f"必须等于数组位置 {index}，得到 {note_index}",
            )
    validate_new_scene_controls(notes)
    for index, event in enumerate(events):
        _validate_event(event, index)
        event_id = _integer(
            event.get("id"), f"events[{index}].id")
        if event_id != index:
            _fail(
                f"events[{index}].id",
                f"必须等于数组位置 {index}，得到 {event_id}",
            )
    if "noteCount" not in obj:
        _fail("noteCount", "缺少 noteCount")
    if "eventCount" not in obj:
        _fail("eventCount", "缺少 eventCount")
    note_count = _integer(obj.get("noteCount"), "noteCount")
    event_count = _integer(obj.get("eventCount"), "eventCount")
    if note_count != len(notes):
        _fail(
            "noteCount",
            f"必须等于 notes 数组长度 {len(notes)}，得到 {note_count}",
        )
    if event_count != len(events):
        _fail(
            "eventCount",
            f"必须等于 events 数组长度 {len(events)}，得到 {event_count}",
        )

    bpm = _finite(obj.get("bpm", 0.0), "bpm")
    meter = _finite(obj.get("meter", 0.0), "meter")
    if bpm <= 0:
        _fail("bpm", "必须大于 0")
    if meter <= 0:
        _fail("meter", "必须大于 0")
    try:
        validate_chart_scene(obj)
    except SceneError as exc:
        raise ChartValidationError(str(exc)) from exc


def initialize_timing_group_tracks(obj: dict, warn=None) -> dict:
    """Complete missing effective group-speed coverage; never change the main group.

    Source text checks actual TRACK statements before flattening. Already-flat
    data can only identify type5 effective-speed coverage, not its source syntax.
    The returned chart shares immutable input records; caller-owned data is not edited.
    """
    first: dict[int, int] = {}
    for note in obj["notes"]:
        if int(note["type"]) == 3 and ((int(note.get("flags", 0)) >> 8) & 0xFFFFFF) not in (LINE_MAGIC, ARC_MAGIC, FLICK3D_MAGIC):
            continue
        group = (int(note["line"]) >> 32) & TIMING_GROUP_MASK
        if group:
            time = int(note["timeMs"])
            first[group] = min(first.get(group, time), time)
    earliest: dict[int, int] = {}
    for event in obj.get("events", []):
        if int(event["type"]) == 5:
            group, time = int(event["speed"]), int(event["timeMs"])
            earliest[group] = min(earliest.get(group, time), time)
    additions = []
    next_id = max((int(e["id"]) for e in obj.get("events", [])), default=-1) + 1
    for group, time in sorted(first.items()):
        if group in earliest and earliest[group] <= time:
            continue
        additions.append({"id": next_id, "type": 5, "timeMs": time,
                          "value": 1.0, "speed": float(group), "groupBpm": 0.0})
        next_id += 1
        message = f"timinggroup({group}) 首音符同刻或之前缺少有效流速事件，已在 {time}ms 补 TRACK=1"
        if warn is not None: warn(message)
        else: print("  [WARN] " + message)
    if not additions:
        return obj
    result = dict(obj)
    result["events"] = sorted(list(obj.get("events", [])) + additions, key=lambda e: e["timeMs"])
    result["eventCount"] = len(result["events"])
    return result
