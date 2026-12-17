"""The source tree and the Windows build use the same compiler inputs."""
from pathlib import Path
import sys


INPUTS = {
    'ordinal': 'dotnet-ordinal-upper.json',
    'screen': 'special-screen/infalsus-107.json',
    'scene': 'scene/infalsus-107-scene-1.json',
}


def rule_bytes(name: str) -> bytes:
    if getattr(sys, 'frozen', False):
        from _converter_rules import TABLES
        return TABLES[name]
    return (Path(__file__).resolve().parents[1] / 'data' / INPUTS[name]).read_bytes()
