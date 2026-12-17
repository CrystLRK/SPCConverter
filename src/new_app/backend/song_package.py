from __future__ import annotations

import json
import ntpath
import os
import re
import shutil
import struct
import tempfile
import time
import zlib
from dataclasses import dataclass, field, replace
from pathlib import Path, PureWindowsPath
from typing import Any

from anomaly_media import check_merge_targets, merge_slots, stage_sources
from audio_resolution import detect_audio_format
from automatic_ids import AutomaticSongId, validate_automatic_id
from config_profiles import (
    ProfileDefinition,
    load_profiles,
    profile_label_map,
    render_template,
)
from pack_library import (
    DEFAULT_PACK_FOLDER,
    DEFAULT_PACK_ID,
    DEFAULT_PACK_STYLE,
    DEFAULT_PACK_TITLE,
    PackDirectory,
    read_pack_directory,
    scan_pack_directories,
)
from showtext_validation import validate_showtext_sidecar
from spc_converter import (
    ConversionError,
    convert_file,
    detect_format,
    read_source,
    verify_path,
)


from song_models import CURRENT_PROFILE, DifficultyInput, SongPackageSpec, ExportResult
LEGACY_PROFILE = "legacy_collection"
TEMPLATE_PROFILE = "simple_example"

PROFILE_LABELS = profile_label_map(load_profiles())

DIFFICULTY_SLOTS = (
    ("0", "MIN"),
    ("1", "EVO"),
    ("2", "ULT"),
    ("3", "FBD"),
)








def _safe_stem(value: str, fallback: str = "custom_song") -> str:
    value = (value or "").strip()
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", "_", value).strip("._")
    return value or fallback


def _safe_folder(value: str, fallback: str = "Custom Song") -> str:
    value = (value or "").strip()
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value)
    value = re.sub(r"\s+", " ", value).strip(" .")
    return value or fallback


def _normalized_song_spec(spec: SongPackageSpec) -> SongPackageSpec:
    """Normalize the folder separately from the authored song identity."""
    folder = _safe_folder(spec.folder_name or spec.chart_id, "custom_song").lower()
    if spec.automatic_id is not None:
        if not spec.automatic_id.matches(spec.chart_id):
            raise ConversionError("自动内部代号与导出参数不一致")
        chart_id = spec.automatic_id.value
    else:
        chart_id = spec.chart_id or folder
    validate_automatic_id(chart_id)
    return replace(
        spec,
        folder_name=folder,
        chart_id=chart_id,
        base_name=_safe_stem(spec.base_name or chart_id, "custom_song").lower(),
    )


def chart_filename(identity: str, slot: int) -> str:
    validate_automatic_id(identity)
    if slot not in range(4):
        raise ConversionError(f"难度槽位必须在 0..3，实际为 {slot}")
    filename = f"{identity}{slot}.spc"
    if (PureWindowsPath(filename).name != filename or ntpath.isreserved(filename)
            or len(filename.encode("utf-16-le")) // 2 > 255):
        raise ConversionError(f"内部代号无法直接用作 Windows 谱面文件名：{identity!r}")
    return filename


def chart_reference(filename: str) -> str:
    # The game trims the whole reference. Keep an authored leading space
    # inside the path component without changing the physical name or key.
    return "./" + filename if filename != filename.lstrip() else filename


def physical_chart_names(spec: SongPackageSpec, slots) -> dict[int, str]:
    identity = _normalized_song_spec(spec).chart_id
    return {slot: chart_filename(identity, slot) for slot in slots}


def _unique_backup(path: Path) -> Path:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    candidate = path.with_name(f"{path.name}.backup_{stamp}")
    suffix = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.backup_{stamp}_{suffix}")
        suffix += 1
    return candidate


def _write_placeholder_png(path: Path, width: int, height: int) -> None:
    """Write a small dependency-free gradient PNG."""
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            # Dark magenta-to-blue gradient with a subtle grid.
            r = 36 + int(48 * (x / max(1, width - 1)))
            g = 24 + int(20 * (y / max(1, height - 1)))
            b = 74 + int(90 * (y / max(1, height - 1)))
            if x % 64 < 2 or y % 64 < 2:
                r, g, b = 105, 55, 125
            rows.extend((r, g, b))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(rows), 9))
        + chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def _copy_jacket(source: Path | None, target: Path, width: int, height: int) -> None:
    if source is None:
        _write_placeholder_png(target, width, height)
        return
    if not source.is_file():
        raise ConversionError("封面文件不存在：" + str(source))
    with source.open("rb") as stream:
        signature = stream.read(8)
    if signature == b"\x89PNG\r\n\x1a\n":
        shutil.copy2(source, target)
        return
    try:
        from PIL import Image  # type: ignore

        with Image.open(source) as image:
            image.convert("RGBA").save(target, "PNG")
    except Exception as exc:
        raise ConversionError("封面无法转换为 PNG：" + str(source)) from exc


def _copy_background(source: Path, target_dir: Path, slot: int) -> str:
    if not source.is_file():
        raise ConversionError("背景文件不存在：" + str(source))
    if source.suffix.lower() == ".mp4":
        name = f"background_{slot}.mp4"
        shutil.copy2(source, target_dir / name)
        return name
    name = f"background_{slot}.png"
    _copy_jacket(source, target_dir / name, 1920, 1080)
    return name


def _copy_song_background(source: Path, target_dir: Path) -> str:
    if not source.is_file():
        raise ConversionError("歌曲背景文件不存在：" + str(source))
    if source.suffix.lower() == ".mp4":
        name = "background.mp4"
        shutil.copy2(source, target_dir / name)
        return name
    name = "background.png"
    _copy_jacket(source, target_dir / name, 1920, 1080)
    return name


def _audio_suffix(source: Path) -> str:
    detected = detect_audio_format(source)
    if detected is not None:
        return {
            "OGG": ".ogg",
            "WAV": ".wav",
            "MP3": ".mp3",
        }[detected]
    suffix = source.suffix.lower()
    if suffix not in (".ogg", ".wav", ".mp3"):
        raise ConversionError("音频格式应为 ogg/wav/mp3：" + str(source))
    return suffix


def _song_schema_values(
    spec: SongPackageSpec,
    chart_stems: dict[int, str],
    background_names: dict[int, str | None],
    audio_name: str,
    jacket_large_name: str,
    jacket_small_name: str,
    preview_end: float,
) -> dict[str, Any]:
    difficulties: dict[str, dict[str, Any]] = {}
    for item in sorted(
        (entry for entry in spec.difficulties if entry.chart is not None),
        key=lambda entry: entry.slot,
    ):
        name = DIFFICULTY_SLOTS[item.slot][1]
        background = background_names.get(item.slot)
        difficulties[name] = {
            "chart": chart_stems[item.slot] + ".spc",
            "rating": int(item.rating),
            "levelSectionIndicator": str(
                item.level_section_indicator or item.rating
            ),
            "background": background,
        }

    first_background = next(
        (
            value
            for value in background_names.values()
            if value
        ),
        None,
    )
    preview = None
    if spec.preview_audio is not None:
        preview = {
            "audio": "preview" + _audio_suffix(spec.preview_audio),
            "start": spec.preview_audio_start,
            "end": spec.preview_audio_end,
        }
    return {
        "schema_version": 1,
        "song_id": spec.chart_id,
        "song_title": spec.song_title,
        "artist": spec.artist,
        "chart_designer": spec.chart_designer,
        "jacket_designer": spec.jacket_designer,
        "audio_file": audio_name,
        "preview_start": float(spec.preview_start_seconds),
        "preview_end": float(preview_end),
        "preview": preview,
        "background": first_background,
        "jacket_large_file": jacket_large_name,
        "jacket_small_file": jacket_small_name,
        "difficulties": difficulties,
    }


def _pack_config(
    pack_id: str,
    title: str,
    artist: str = "",
    description: str = "",
    style_pack_slug: str = DEFAULT_PACK_STYLE,
    sort_order: int = 0,
) -> dict[str, Any]:
    if not pack_id.strip():
        raise ConversionError("曲包 id 不能为空")
    if not title.strip():
        raise ConversionError("曲包 title 不能为空")
    config: dict[str, Any] = {
        "schemaVersion": 1,
        "id": pack_id.strip(),
        "name": title.strip(),
        "stylePackSlug": style_pack_slug.strip() or DEFAULT_PACK_STYLE,
        "sortOrder": int(sort_order),
    }
    artist_text = artist.strip()
    if artist_text:
        config["artist"] = artist_text
    description_text = description.strip()
    if description_text:
        config["description"] = description_text
    return config


def _audio_duration(source: Path) -> float | None:
    try:
        from mutagen import File as MutagenFile  # type: ignore

        media = MutagenFile(str(source))
        if media is not None and media.info is not None:
            value = float(media.info.length)
            if value > 0:
                return value
    except Exception:
        pass
    if source.suffix.lower() == ".wav":
        try:
            import wave

            with wave.open(str(source), "rb") as handle:
                return handle.getnframes() / float(handle.getframerate())
        except Exception:
            pass
    return None


def _profile_context(
    spec: SongPackageSpec,
    chart_stems: dict[int, str],
    background_names: dict[int, str | None],
    audio_name: str,
    jacket_large_name: str,
    jacket_small_name: str,
    preview_end: float,
) -> dict[str, Any]:
    chart_id = spec.chart_id or spec.folder_name
    context: dict[str, Any] = {
        "folder_name": _safe_stem(spec.folder_name or chart_id, "custom_song"),
        "base_name": _safe_stem(spec.base_name or chart_id, "custom_song"),
        "template_song_id": int(spec.template_song_id),
        "gameplay_background": spec.gameplay_background or None,
        "character_identifier": spec.character_identifier,
    }
    context.update(
        _song_schema_values(
            spec,
            chart_stems,
            background_names,
            audio_name,
            jacket_large_name,
            jacket_small_name,
            preview_end,
        )
    )
    fallback_title = _safe_stem(
        spec.song_title or spec.folder_name or spec.chart_id,
        "Untitled",
    )
    context["song_title"] = spec.song_title.strip() or fallback_title
    context["artist"] = spec.artist.strip() or "Unknown"
    context["chart_designer"] = (
        spec.chart_designer.strip() or "Unknown"
    )
    context["jacket_designer"] = (
        spec.jacket_designer.strip() or "Unknown"
    )
    context["preview_audio_file"] = (
        "preview" + _audio_suffix(spec.preview_audio)
        if spec.preview_audio is not None
        else None
    )
    if spec.preview_audio_start is not None:
        context["preview_start"] = float(
            spec.preview_audio_start
        )
    if spec.preview_audio_end is not None:
        context["preview_end"] = max(
            float(spec.preview_audio_end),
            float(context["preview_start"]) + 0.1,
        )
    context["chart_id"] = chart_id
    by_slot = {item.slot: item for item in spec.difficulties if item.chart is not None}
    first_present = next((by_slot[s] for s in range(4) if s in by_slot), None)
    for slot in range(4):
        item = by_slot.get(slot)
        chart_stem = chart_stems.get(slot)
        chart_file = chart_reference(chart_stem + ".spc") if chart_stem else None
        chart_reference_stem = chart_file[:-4] if chart_file else None
        background_file = background_names.get(slot)
        difficulty = None
        if item is not None:
            difficulty = {
                "externalChartId": chart_reference_stem,
                "levelSectionIndicator": str(item.level_section_indicator),
                "rating": int(item.rating),
                "backgroundFile": background_file,
            }
            if item.chart_designer.strip():
                difficulty["chartDesigner"] = item.chart_designer
            if item.jacket_designer.strip():
                difficulty["jacketDesigner"] = item.jacket_designer
        context.update({
            f"difficulty_present_{slot}": item is not None,
            f"difficulty_{slot}": difficulty,
            f"chart_{slot}": chart_file,
            f"chart_file_{slot}": chart_file,
            f"chart_stem_{slot}": chart_reference_stem,
            f"rating_{slot}": int(item.rating) if item else None,
            f"section_{slot}": (
                str(item.level_section_indicator or item.rating)
                if item else None
            ),
            f"chart_designer_{slot}": (
                (item.chart_designer or spec.chart_designer or "Unknown")
                if item else None
            ),
            f"jacket_designer_{slot}": (
                (item.jacket_designer or spec.jacket_designer or "Unknown")
                if item else None
            ),
            f"background_{slot}": background_file,
            f"background_file_{slot}": background_file,
        })
    if first_present is not None:
        first_slot = first_present.slot
        for alias, source in (
            ("chart", f"chart_{first_slot}"),
            ("chart_file", f"chart_file_{first_slot}"),
            ("chart_stem", f"chart_stem_{first_slot}"),
            ("rating", f"rating_{first_slot}"),
            ("section", f"section_{first_slot}"),
            ("chart_designer_first", f"chart_designer_{first_slot}"),
            ("jacket_designer_first", f"jacket_designer_{first_slot}"),
            ("background_file", f"background_file_{first_slot}"),
        ):
            context[alias] = context[source]
    else:
        for alias in (
            "difficulty", "chart", "chart_file", "chart_stem", "rating", "section",
            "chart_designer_first", "jacket_designer_first",
            "background_file",
        ):
            context[alias] = None
    return context


def _config_file_name(value: str) -> str:
    name = (value or "").strip()
    if not name or Path(name).name != name or name in (".", ".."):
        raise ConversionError("配置文件名不能包含目录：" + repr(value))
    return name


def create_pack_folder(
    output_root: Path,
    folder_name: str,
    pack_id: str,
    title: str,
    *,
    artist: str = "",
    description: str = "",
    style_pack_slug: str = DEFAULT_PACK_STYLE,
    sort_order: int = 0,
    jacket: Path | None = None,
) -> PackDirectory:
    """Create one pack without exporting or modifying any song."""
    root = output_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    safe_name = _safe_folder(folder_name, DEFAULT_PACK_FOLDER)
    target = root / safe_name
    if target.exists():
        raise ConversionError(f"曲包文件夹已存在：{target}")

    scan = scan_pack_directories(root)
    for pack in scan.packs:
        if pack.pack_id.casefold() == pack_id.strip().casefold():
            raise ConversionError(
                f"曲包 id 已被使用：{pack.pack_id} ({pack.folder})"
            )
    for item in scan.invalid:
        if item.reason.casefold().startswith("曲包 id 重复"):
            raise ConversionError(
                f"现有曲包存在重复 id，无法安全创建：{item.folder}：{item.reason}"
            )

    config = _pack_config(
        pack_id,
        title,
        artist,
        description,
        style_pack_slug,
        sort_order,
    )
    temp = Path(tempfile.mkdtemp(prefix=".spc-pack-", dir=root))
    try:
        if jacket is not None:
            jacket_name = "pack_songSelect.png"
            _copy_jacket(jacket, temp / jacket_name, 512, 512)
            config["visuals"] = {
                "songSelect": jacket_name,
                "selected": jacket_name,
            }
        (temp / "pack.json").write_text(
            json.dumps(config, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        os.replace(temp, target)
    except Exception:
        shutil.rmtree(temp, ignore_errors=True)
        raise
    return read_pack_directory(target)


def ensure_default_pack(output_root: Path) -> tuple[PackDirectory, bool]:
    """Return the default pack, creating it only when it does not exist."""
    root = output_root.resolve()
    target = root / DEFAULT_PACK_FOLDER
    if target.exists():
        try:
            return read_pack_directory(target), False
        except ValueError as exc:
            raise ConversionError(
                f"默认曲包目录已存在但不可用：{target}：{exc}"
            ) from exc
    return (
        create_pack_folder(
            root,
            DEFAULT_PACK_FOLDER,
            DEFAULT_PACK_ID,
            DEFAULT_PACK_TITLE,
            style_pack_slug=DEFAULT_PACK_STYLE,
            sort_order=0,
        ),
        True,
    )


def build_config(
    spec: SongPackageSpec,
    chart_stems: dict[int, str],
    background_names: dict[int, str | None],
    audio_name: str,
    jacket_large_name: str,
    jacket_small_name: str,
    preview_end: float,
    profile: ProfileDefinition | None = None,
) -> dict[str, Any]:
    spec = _normalized_song_spec(spec)
    if profile is None:
        profiles = load_profiles(spec.profile_config)
        profile = profiles.get(spec.profile)
    if profile is None:
        raise ConversionError(
            "未知配置结构："
            + spec.profile
            + "。请检查程序目录下的 config_profiles.json"
        )
    context = _profile_context(
        spec, chart_stems, background_names, audio_name,
        jacket_large_name, jacket_small_name, preview_end,
    )
    config = render_template(profile.template, context)
    # Omit blank input so a difficulty-only merge keeps the existing credit.
    if profile.config_file == "if" and spec.copyright.strip():
        config["copyright"] = spec.copyright.strip()
    constants = [None] * 4
    for item in spec.difficulties:
        if item.slot in chart_stems and item.constant is not None:
            from if_validation import validate_constant
            validate_constant(item.constant)
            constants[item.slot] = item.constant
    if any(constants):
        config["constant"] = constants
    if spec.difficulty_style is not None:
        if not isinstance(spec.difficulty_style, list) or len(spec.difficulty_style) != 4:
            raise ConversionError("difficulty_style 需要四个槽位。")
        merge_difficulty_style(config, {}, {"difficulty_style": spec.difficulty_style}, set(range(4)))
    return config


def _validate_export_spec(
    spec: SongPackageSpec,
) -> tuple[list[DifficultyInput], ProfileDefinition, list[str]]:
    selected = [d for d in spec.difficulties if d.chart is not None]
    if not selected:
        raise ConversionError("至少添加一个谱面")
    warnings: list[str] = []
    importable: list[DifficultyInput] = []
    seen_slots: set[int] = set()
    for item in selected:
        if item.slot not in range(4):
            raise ConversionError(
                f"难度槽位必须在 0..3，实际为 {item.slot}")
        if item.slot in seen_slots:
            raise ConversionError(f"难度槽位 {item.slot} 重复")
        seen_slots.add(item.slot)
        chart_filename(spec.chart_id, item.slot)
        try:
            rating = int(item.rating)
        except (TypeError, ValueError) as exc:
            raise ConversionError(
                f"难度槽位 {item.slot} 的 rating 必须是整数") from exc
        if rating < 0:
            raise ConversionError(
                f"难度槽位 {item.slot} 的 rating 不能为负数")
        label = DIFFICULTY_SLOTS[item.slot][1]
        if item.chart is None or not item.chart.is_file():
            warnings.append(
                f"{label} 谱面文件不存在，按空难度跳过："
                f"{item.chart or '(未提供路径)'}"
            )
            continue
        detect_format(item.chart)
        source = read_source(item.chart)
        notes = source.standard.get("notes", [])
        if not notes:
            warnings.append(
                f"{label} 谱面 note_count=0，按空难度跳过：{item.chart}"
            )
            continue
        importable.append(item)
    if not importable:
        details = "\n".join(warnings) if warnings else "没有可导入难度"
        raise ConversionError("所有选择难度均为空，已停止导入：\n" + details)
    if not spec.audio.is_file():
        raise ConversionError("音频文件不存在：" + str(spec.audio))
    if spec.background is not None and not spec.background.is_file():
        raise ConversionError("歌曲背景文件不存在：" + str(spec.background))
    for item in importable:
        if item.background is not None and not item.background.is_file():
            raise ConversionError("背景文件不存在：" + str(item.background))

    profiles = load_profiles(spec.profile_config)
    profile = profiles.get(spec.profile)
    if profile is None:
        raise ConversionError(
            "未知配置结构："
            + spec.profile
            + "。请检查程序目录下的 config_profiles.json"
        )
    return importable, profile, warnings


def export_song_folder(spec: SongPackageSpec) -> ExportResult:
    spec = _normalized_song_spec(spec)
    selected, profile, warnings = _validate_export_spec(spec)
    output_root = spec.output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    folder_name = _safe_folder(
        spec.folder_name or spec.chart_id,
        "Custom Song",
    )
    target = output_root / folder_name
    return _export_song(
        spec,
        selected,
        profile,
        output_root,
        target,
        None,
        warnings,
    )


def export_song_package(spec: SongPackageSpec) -> ExportResult:
    spec = _normalized_song_spec(spec)
    selected, profile, warnings = _validate_export_spec(spec)
    pack_folder_name = _safe_folder(
        spec.pack_folder_name or "User Charts",
        "User Charts",
    )
    folder_name = _safe_folder(
        spec.folder_name or spec.chart_id,
        "Custom Song",
    )
    output_root = spec.output_root.resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    pack_folder = output_root / pack_folder_name
    if not pack_folder.is_dir():
        raise ConversionError(f"目标曲包不存在：{pack_folder}")
    try:
        read_pack_directory(pack_folder)
    except ValueError as exc:
        raise ConversionError(str(exc)) from exc
    target = pack_folder / folder_name
    return _export_song(
        spec,
        selected,
        profile,
        output_root,
        target,
        pack_folder,
        warnings,
    )


def _export_song(
    spec: SongPackageSpec,
    selected: list[DifficultyInput],
    profile: ProfileDefinition,
    output_root: Path,
    target: Path,
    pack_folder: Path | None,
    warnings: list[str],
) -> ExportResult:
    config_file = _config_file_name(profile.config_file)
    existing = [
        p for p in target.parent.iterdir()
        if p.name.casefold() == target.name.casefold()
    ]
    if len(existing) > 1:
        raise ConversionError("歌曲目录存在仅大小写不同的身份冲突：" + target.name)
    old_target = existing[0] if existing else target
    temp = Path(tempfile.mkdtemp(prefix=".spc-package-", dir=output_root))
    backup: Path | None = None
    merge_stage: Path | None = None
    preserve_recovery = False
    try:
        audio_name = "audio" + _audio_suffix(spec.audio)
        shutil.copy2(spec.audio, temp / audio_name)
        if spec.preview_audio is not None:
            if not spec.preview_audio.is_file():
                raise ConversionError(
                    "预览音频不存在：" + str(spec.preview_audio)
                )
            shutil.copy2(
                spec.preview_audio,
                temp / ("preview" + _audio_suffix(spec.preview_audio)),
            )
        jacket_large_name = "jacketLarge.png"
        jacket_small_name = "jacketSmall.png"
        _copy_jacket(spec.jacket_large, temp / jacket_large_name, 512, 512)
        _copy_jacket(spec.jacket_small, temp / jacket_small_name, 256, 256)
        song_background_name = (
            _copy_song_background(spec.background, temp)
            if spec.background is not None
            else None
        )

        chart_stems: dict[int, str] = {}
        # 歌曲级背景参与 if.background 的四个槽位；分难度背景再覆盖。
        background_names: dict[int, str | None] = {
            slot: song_background_name for slot in range(4)
        }
        chart_paths: list[Path] = []
        for item in sorted(selected, key=lambda d: d.slot):
            name = chart_filename(spec.chart_id, item.slot)
            stem_path = temp / name
            convert_file(
                item.chart,
                "v1",
                output=stem_path,
                target_key=name,
                overwrite=True,
                copy_sidecars=True,
                only_anomaly=item.only_anomaly,
                studio_sky_alpha=item.studio_sky_alpha,
            )
            chart_stems[item.slot] = stem_path.stem
            chart_paths.append(stem_path)
            if item.background is not None:
                background_names[item.slot] = _copy_background(
                    item.background, temp, item.slot
                )
            else:
                background_names[item.slot] = song_background_name

        duration = _audio_duration(spec.audio)
        preview_end = spec.preview_end_seconds
        if preview_end is None:
            preview_end = min(30.0, duration) if duration else 30.0
        config = build_config(
            spec,
            chart_stems,
            background_names,
            audio_name,
            jacket_large_name,
            jacket_small_name,
            max(float(preview_end), float(spec.preview_start_seconds) + 0.1),
            profile=profile,
        )
        if spec.anomaly is not None or spec.anomaly_edits:
            if config_file != "if":
                raise ConversionError("异象片头需要输出歌曲 if 配置。")
            selected_slots = {item.slot for item in selected}
            if spec.anomaly_edits:
                anomaly_slots = selected_slots.intersection(spec.anomaly_edits)
                media = [spec.anomaly_edits.get(slot) for slot in range(4)]
            else:
                anomaly_slots = selected_slots if old_target.exists() and pack_folder is not None else set(range(4))
                media = spec.anomaly
            if anomaly_slots:
                config["anomaly"] = stage_sources(media, temp, anomaly_slots)
        (temp / config_file).write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        publish_source = temp
        if old_target.exists() and pack_folder is not None:
            merge_stage = Path(
                tempfile.mkdtemp(
                    prefix=".spc-merge-",
                    dir=output_root,
                )
            )
            shutil.copytree(
                old_target,
                merge_stage,
                dirs_exist_ok=True,
            )
            incoming_config = json.loads(
                (temp / config_file).read_text(encoding="utf-8")
            )
            old_config_path = merge_stage / config_file
            old_config = None
            if old_config_path.is_file():
                try:
                    old_config = json.loads(
                        old_config_path.read_text(encoding="utf-8")
                    )
                except Exception as exc:
                    raise ConversionError(
                        f"现有歌曲配置无法解析，未写入任何文件："
                        f"{old_config_path}：{exc}"
                    ) from exc
            if isinstance(old_config, dict) and isinstance(old_config.get("chart"), str):
                old_config["chart"] = [None, None, None, old_config["chart"]]
            merged_config = _merge_song_config(
                old_config,
                incoming_config,
                {item.slot for item in selected},
            )
            if isinstance(old_config, dict) and "constant" in old_config:
                # A replaced chart must not inherit a previous constant, even on blank input.
                previous = old_config["constant"]
                if not isinstance(previous, list) or len(previous) != 4:
                    raise ConversionError("原有歌曲的 constant 需要四个槽位。")
                constants = list(previous)
                incoming_constants = incoming_config.get("constant", [None] * 4)
                for item in selected:
                    constants[item.slot] = incoming_constants[item.slot]
                if any(value is not None for value in constants):
                    merged_config["constant"] = constants
                else:
                    merged_config.pop("constant", None)
            _prepare_chart_merge(
                merge_stage, old_config, incoming_config,
                {item.slot for item in selected}, chart_stems,
            )
            if isinstance(old_config, dict):
                style_edits = ({"difficulty_style": spec.difficulty_style}
                               if spec.difficulty_style is not None else incoming_config)
                merge_difficulty_style(
                    merged_config, old_config, style_edits, {item.slot for item in selected},
                )
            if "anomaly" in incoming_config:
                fresh_anomaly = incoming_config["anomaly"]
                check_merge_targets(merge_stage, fresh_anomaly)
                previous_anomaly = old_config.get("anomaly") if isinstance(old_config, dict) else None
                merged_config["anomaly"] = merge_slots(
                    previous_anomaly, fresh_anomaly, anomaly_slots,
                )
            shutil.copytree(
                temp,
                merge_stage,
                dirs_exist_ok=True,
            )
            (merge_stage / config_file).write_text(
                json.dumps(
                    merged_config,
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            publish_source = merge_stage

        _validate_song_publication(publish_source, chart_stems, config_file, spec.chart_id)

        if old_target.exists():
            if pack_folder is None and not spec.overwrite:
                raise ConversionError(
                    f"输出歌曲文件夹已存在：{target}（勾选覆盖后会先备份）"
                )
            backup = _unique_backup(target)
            os.replace(old_target, backup)
        try:
            os.replace(publish_source, target)
            _validate_song_publication(target, chart_stems, config_file, spec.chart_id)
            actual_name = next(
                p.name for p in target.parent.iterdir()
                if p.name.casefold() == target.name.casefold()
            )
            if actual_name != target.name:
                raise ConversionError("发布后歌曲目录名与目标不符：" + actual_name)
        except Exception as exc:
            restore_error: Exception | None = None
            if target.exists():
                # Keep the failed new publication separate from the old backup.
                try:
                    os.replace(target, publish_source)
                except Exception as recovery_exc:
                    restore_error = recovery_exc
            if backup is not None and not target.exists():
                try:
                    os.replace(backup, old_target)
                except Exception as recovery_exc:
                    restore_error = recovery_exc
            backup_hint = (
                f"；备份位于 {backup}" if backup is not None else ""
            )
            if restore_error is not None:
                preserve_recovery = True
                raise ConversionError(
                    "发布歌曲文件夹失败，且自动恢复旧目录失败"
                    + backup_hint
                    + f"；恢复错误：{restore_error}"
                ) from exc
            raise ConversionError(
                "发布歌曲文件夹失败，旧目录已恢复"
                + backup_hint
            ) from exc
        if backup is not None:
            shutil.rmtree(backup)
            backup = None
        if merge_stage is not None:
            shutil.rmtree(merge_stage, ignore_errors=True)
            merge_stage = None

        # A merge publishes merge_stage, leaving the conversion source temp.
        # Both are private, but failed recovery materials must be retained.
        if temp.exists():
            try:
                shutil.rmtree(temp)
            except OSError as exc:
                warnings.append(f"歌曲已发布，但本次转换临时目录清理失败：{temp}：{exc}")

        return ExportResult(
            pack_folder=pack_folder,
            pack_config=(
                pack_folder / "pack.json"
                if pack_folder is not None
                else None
            ),
            folder=target,
            config=target / config_file,
            audio=target / audio_name,
            jacket_large=target / jacket_large_name,
            jacket_small=target / jacket_small_name,
            charts=[target / p.name for p in chart_paths],
            profile=spec.profile,
            warnings=warnings,
        )
    except Exception:
        if not preserve_recovery:
            shutil.rmtree(temp, ignore_errors=True)
            if merge_stage is not None:
                shutil.rmtree(merge_stage, ignore_errors=True)
        raise


def _prepare_chart_merge(
    stage: Path, old: Any, incoming: Any, selected: set[int],
    chart_stems: dict[int, str],
) -> None:
    """Remove only replaced chart-owned outputs inside the private staging tree."""
    if isinstance(old, dict) and isinstance(incoming, dict):
        for key in ("id", "song_id", "chart_id"):
            previous, current = old.get(key), incoming.get(key)
            if isinstance(previous, str) and isinstance(current, str) and previous != current:
                raise ConversionError(
                    f"现有内部代号 {previous!r} 与目标 {current!r} 不一致；"
                    "为避免身份冲突或成绩关联变化，未发布，请先确认迁移。"
                )
    stems = set(chart_stems.values())
    retained_stems: set[str] = set()
    if isinstance(old, dict):
        charts = old.get("chart")
        if isinstance(charts, list) and len(charts) == 4:
            retained_stems.update(
                Path(name).stem.casefold()
                for slot, name in enumerate(charts)
                if slot not in selected and isinstance(name, str) and name
            )
            for slot in selected:
                if isinstance(charts[slot], str) and charts[slot]:
                    name = charts[slot]
                    if len(PureWindowsPath(name).parts) != 1 or PureWindowsPath(name).anchor:
                        raise ConversionError("既有谱面路径无法安全规范化：" + name)
                    stems.add(Path(name).stem)
        difficulties = old.get("difficulties")
        if isinstance(difficulties, dict):
            for slot, (_, label) in enumerate(DIFFICULTY_SLOTS):
                item = difficulties.get(label)
                name = item.get("externalChartId") if isinstance(item, dict) else None
                if slot not in selected and isinstance(name, str) and name:
                    retained_stems.add((name[:-4] if name.lower().endswith(".spc") else name).casefold())
            for slot in selected:
                entry = difficulties.get(DIFFICULTY_SLOTS[slot][1])
                name = entry.get("externalChartId") if isinstance(entry, dict) else None
                if isinstance(name, str) and name:
                    if len(PureWindowsPath(name).parts) != 1 or PureWindowsPath(name).anchor:
                        raise ConversionError("既有谱面路径无法安全规范化：" + name)
                    stems.add(name[:-4] if name.lower().endswith(".spc") else name)
    if retained_stems.intersection(stem.casefold() for stem in stems):
        raise ConversionError("选中与未选难度共用输出文件，请一并从源谱重新导入，未发布。")
    suffixes = (".spc", ".text.json", ".spc.text.json", ".scene.json",
                ".screen.json", ".screen-assets")
    owned = {(stem + suffix).casefold() for stem in stems for suffix in suffixes}
    entries = list(stage.iterdir())
    folded: set[str] = set()
    for entry in entries:
        if entry.name.casefold() in folded:
            raise ConversionError("既有目录包含仅大小写不同的重名项：" + entry.name)
        folded.add(entry.name.casefold())
    for entry in entries:
        if entry.name.casefold() not in owned:
            continue
        if not entry.resolve().is_relative_to(stage.resolve()) or entry.is_symlink():
            raise ConversionError("暂存文件归属不明确，未发布：" + entry.name)
        if entry.is_dir():
            shutil.rmtree(entry)
        else:
            entry.unlink()


def configured_chart_path(folder: Path, reference: str) -> tuple[Path, str]:
    path = PureWindowsPath(reference.strip())
    if path.anchor or not path.name or ".." in path.parts or any(
            ntpath.isreserved(part) for part in path.parts):
        raise ConversionError("谱面路径无效：" + reference)
    chart = folder.joinpath(*path.parts)
    if not chart.resolve().is_relative_to(folder.resolve()) or not chart.is_file():
        raise ConversionError("配置引用的谱面不存在或越界：" + reference)
    return chart, path.stem + ".spc"


def validate_configured_charts(
    folder: Path, config: dict, expected: dict[int, str] | None = None,
) -> None:
    title = config.get("id") or config.get("song_id") or config.get("chart_id") or folder.name
    charts = config.get("chart")
    if isinstance(charts, str):
        charts = [None, None, None, charts]
    elif charts is None and isinstance(config.get("difficulties"), dict):
        charts = []
        for _, label in DIFFICULTY_SLOTS:
            item = config["difficulties"].get(label)
            ref = item.get("externalChartId") if isinstance(item, dict) else None
            if isinstance(ref, str) and ref and not ref.lower().endswith(".spc"):
                ref += ".spc"
            charts.append(ref)
    if not isinstance(charts, list) or len(charts) != 4 or not any(charts):
        raise ConversionError("配置必须引用至少一个谱面，且难度槽位必须为四项。")
    for slot, reference in enumerate(charts):
        label = DIFFICULTY_SLOTS[slot][1]
        required = (expected or {}).get(slot)
        if required is not None and reference != chart_reference(required):
            raise ConversionError(f"{label} 的配置谱面名必须为 {required}，实际为 {reference!r}")
        if reference is None or reference == "":
            continue
        if not isinstance(reference, str):
            raise ConversionError(f"{label} 的谱面引用必须为字符串。")
        try:
            chart, key = configured_chart_path(folder, reference)
            if required is not None and chart.resolve().name != required:
                raise ConversionError("磁盘文件名与配置不一致：" + chart.resolve().name)
            verify_path(chart, key)
            validate_showtext_sidecar(chart, key)
        except (OSError, ValueError, ConversionError) as exc:
            raise ConversionError(f"{title} {label} {reference}：{exc}。请从可信源重新导入该难度。") from exc


def _validate_song_publication(
    folder: Path, chart_stems: dict[int, str], config_file: str, identity: str,
) -> None:
    config = json.loads((folder / config_file).read_text(encoding="utf-8-sig"))
    identities = [config[key] for key in ("id", "song_id", "chart_id") if key in config]
    if identities and any(value != identity for value in identities):
        raise ConversionError("配置内部代号与导入内部代号不一致。")
    validate_configured_charts(folder, config, {
        slot: stem + ".spc" for slot, stem in chart_stems.items()
    })


_DIFFICULTY_ARRAY_KEYS = {
    "background",
    "charter",
    "chart",
    "difficulty",
    "level",
    "lv",
    "rating",
    "sp",
    "level_section_indicator",
}


def merge_difficulty_style(
    result: dict[str, Any],
    old: dict[str, Any],
    incoming: dict[str, Any],
    selected_slots: set[int],
) -> None:
    """Apply sparse edits to selected slots of the top-level if field."""
    key = "difficulty_style"
    previous = old.get(key)
    edits = incoming.get(key)
    if not isinstance(edits, list) or len(edits) != 4:
        if key in old:
            result[key] = previous
        return

    has_previous_slots = isinstance(previous, list) and len(previous) == 4
    slots = list(previous) if has_previous_slots else [None] * 4
    for slot in selected_slots:
        patch = edits[slot]
        if not isinstance(patch, dict):
            continue
        entry = dict(slots[slot]) if isinstance(slots[slot], dict) else {}
        for field in ("name", "short_name", "color"):
            if field not in patch:
                continue
            value = patch[field]
            if value is None:
                entry.pop(field, None)
            elif field != "color" and isinstance(value, dict):
                supported = ("sc", "tc", "en", "ja", "ko")
                changes = {language.strip().lower(): text for language, text in value.items()
                           if language.strip().lower() in supported}
                if not changes:
                    continue
                old_value = entry.get(field)
                if isinstance(old_value, dict):
                    languages = {language: text for language, text in old_value.items()
                                 if language.strip().lower() not in changes}
                elif isinstance(old_value, str):
                    languages = dict.fromkeys(supported, old_value)
                else:
                    languages = {}
                for language, text in changes.items():
                    if text is None:
                        languages.pop(language, None)
                    else:
                        languages[language] = text
                if languages:
                    entry[field] = languages
                else:
                    entry.pop(field, None)
            else:
                entry[field] = value
        slots[slot] = entry or None
    if has_previous_slots or any(slot is not None for slot in slots):
        result[key] = slots
    elif key in old:
        result[key] = previous
    else:
        result.pop(key, None)


def _merge_song_config(
    old: Any,
    incoming: Any,
    selected_slots: set[int],
) -> Any:
    """Merge one imported song without dropping unselected difficulties."""
    if not isinstance(old, dict) or not isinstance(incoming, dict):
        return incoming
    merged = dict(old)
    for key, value in incoming.items():
        previous = merged.get(key)
        if key == "difficulties" and isinstance(value, dict):
            difficulties = (
                dict(previous) if isinstance(previous, dict) else {}
            )
            for slot in sorted(selected_slots):
                name = DIFFICULTY_SLOTS[slot][1]
                if name in value:
                    difficulties[name] = value[name]
            merged[key] = difficulties
        elif (
            key in _DIFFICULTY_ARRAY_KEYS
            and isinstance(value, list)
            and len(value) == 4
            and isinstance(previous, list)
            and len(previous) == 4
        ):
            items = list(previous)
            for slot in selected_slots:
                items[slot] = value[slot]
            merged[key] = items
        elif isinstance(value, dict) and isinstance(previous, dict):
            merged[key] = _merge_song_config(
                previous,
                value,
                selected_slots,
            )
        elif (
            isinstance(value, list)
            and isinstance(previous, list)
            and value
            and previous
            and all(isinstance(item, dict) for item in value)
            and all(isinstance(item, dict) for item in previous)
        ):
            items = list(previous)
            for index, item in enumerate(value):
                if index < len(items):
                    items[index] = _merge_song_config(
                        items[index],
                        item,
                        selected_slots,
                    )
                else:
                    items.append(item)
            merged[key] = items
        else:
            merged[key] = value
    return merged
