"""Conversion contracts; legacy imports remain available in spc_converter."""
from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

FormatName = Literal["v0", "v1", "json"]


TargetFormat = Literal["auto", "v0", "v1", "json"]


class ConversionError(RuntimeError):
    pass


@dataclass
class SourceChart:
    path: Path
    kind: FormatName
    standard: dict
    raw: dict | None = None
    embedded_key: str | None = None


@dataclass
class ConvertResult:
    source: Path
    output: Path
    source_format: str
    target_format: str
    source_key: str | None
    target_key: str | None
    notes: int
    events: int
    warnings: list[str] = field(default_factory=list)

# Retain original public type and generated-method identities.
for _model in (ConversionError, SourceChart, ConvertResult):
    _model.__module__ = "spc_converter"
    for _member in vars(_model).values():
        if callable(_member) and getattr(_member, "__module__", None) == __name__:
            _member.__module__ = "spc_converter"
del _model, _member
