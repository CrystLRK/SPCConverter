"""Song input/result contracts; legacy song_package aliases stay identical."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from automatic_ids import AutomaticSongId

CURRENT_PROFILE = "current_loader"


@dataclass
class DifficultyInput:
    slot: int
    chart: Path | None = None
    rating: int = 1
    level_section_indicator: str = ""
    chart_designer: str = ""
    jacket_designer: str = ""
    background: Path | None = None
    only_anomaly: bool | None = None
    studio_sky_alpha: bool = False
    constant: float | None = None


@dataclass
class SongPackageSpec:
    output_root: Path
    folder_name: str
    chart_id: str
    base_name: str
    song_title: str
    artist: str
    chart_designer: str
    jacket_designer: str
    audio: Path
    jacket_large: Path | None
    jacket_small: Path | None
    background: Path | None = None
    pack_folder_name: str = "User Charts"
    pack_id: str = "user-charts"
    pack_title: str = "User Charts"
    pack_artist: str = ""
    pack_description: str = ""
    style_pack_slug: str = "act-4"
    pack_sort_order: int = 0
    pack_jacket: Path | None = None
    template_song_id: int = 10
    gameplay_background: str | None = None
    character_identifier: str | None = None
    preview_start_seconds: float = 0.0
    preview_end_seconds: float | None = None
    preview_audio: Path | None = None
    preview_audio_start: float | None = None
    preview_audio_end: float | None = None
    difficulties: list[DifficultyInput] = field(default_factory=list)
    profile: str = CURRENT_PROFILE
    profile_config: Path | None = None
    overwrite: bool = False
    automatic_id: AutomaticSongId | None = None
    anomaly: Path | list[Path | None] | None = None
    difficulty_style: list[dict[str, object] | None] | None = None
    anomaly_edits: dict[int, Path | None] | None = None
    copyright: str = ""


@dataclass
class ExportResult:
    pack_folder: Path | None
    pack_config: Path | None
    folder: Path
    config: Path
    audio: Path
    jacket_large: Path
    jacket_small: Path
    charts: list[Path]
    profile: str
    warnings: list[str] = field(default_factory=list)

# Preserve module-qualified paths used by existing callers and pickle.
for _model in (DifficultyInput, SongPackageSpec, ExportResult):
    _model.__module__ = "song_package"
    for _member in vars(_model).values():
        if callable(_member) and getattr(_member, "__module__", None) == __name__:
            _member.__module__ = "song_package"
del _model, _member
