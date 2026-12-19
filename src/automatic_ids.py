"""CustomSong-compatible automatic metadata identity, separate from file names."""
from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path


def validate_automatic_id(value: str) -> str:
    # Match Char.IsWhiteSpace rather than Python's wider C0 isspace set.
    if not isinstance(value, str) or not value or all(
        c in "\t\n\v\f\r\u0085" or unicodedata.category(c) in {"Zs", "Zl", "Zp"}
        for c in value
    ):
        raise ValueError("自动内部代号必须是非空白字符串")
    value.encode("utf-8", errors="strict")
    return value


@dataclass(frozen=True)
class AutomaticSongId:
    value: str
    source: str

    def __post_init__(self) -> None:
        validate_automatic_id(self.value)

    def matches(self, value: str) -> bool:
        return value == self.value


def _configuration_json(text: str) -> object:
    """Read comments/trailing commas without touching quoted string contents."""
    chars = list(text)
    quoted = escaped = False
    i = 0
    while i < len(chars):
        c = chars[i]
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
            i += 1
            continue
        if c == '"':
            quoted = True
        elif c == "/" and i + 1 < len(chars):
            if chars[i + 1] == "/":
                chars[i] = chars[i + 1] = " "
                i += 2
                while i < len(chars) and chars[i] not in "\r\n":
                    chars[i] = " "
                    i += 1
                continue
            if chars[i + 1] == "*":
                chars[i] = chars[i + 1] = " "
                i += 2
                while i + 1 < len(chars) and not (chars[i] == "*" and chars[i + 1] == "/"):
                    if chars[i] not in "\r\n":
                        chars[i] = " "
                    i += 1
                if i + 1 >= len(chars):
                    raise ValueError("if 配置的注释未结束")
                chars[i] = chars[i + 1] = " "
                i += 2
                continue
        i += 1
    quoted = escaped = False
    for i, c in enumerate(chars):
        if quoted:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                quoted = False
        elif c == '"':
            quoted = True
        elif c == ",":
            j = i + 1
            while j < len(chars) and chars[j] in " \t\r\n":
                j += 1
            if j < len(chars) and chars[j] in "}]":
                chars[i] = " "
    return json.loads("".join(chars))


def directory_automatic_id(folder: Path, fallback_name: str | None = None) -> AutomaticSongId:
    info = folder / "if"
    if info.exists():
        data = _configuration_json(info.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("if 配置根节点必须是对象")
        return AutomaticSongId(data.get("id"), str(info))
    return AutomaticSongId(fallback_name if fallback_name is not None else folder.name, str(folder))
