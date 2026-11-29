"""Build the existing GUI/CLI Windows layout into a new, isolated folder."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


def build(output: Path, work: Path) -> Path:
    repo = Path(__file__).resolve().parents[1]
    source = repo / "src"
    tree = ast.parse((source / "spc_converter.py").read_text(encoding="utf-8"))
    version = next(ast.literal_eval(n.value) for n in tree.body
                   if isinstance(n, ast.Assign) and any(
                       isinstance(t, ast.Name) and t.id == "VERSION" for t in n.targets))
    parts = tuple(int(v) for v in version.split("."))
    if len(parts) != 3:
        raise ValueError("Expected a three-part release version")
    output, work = output.resolve(), work.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("Release output must be a new or empty directory")
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    info = work / "version-info.txt"
    numeric = repr((*parts, 0))
    info.write_text(
        "VSVersionInfo(ffi=FixedFileInfo(filevers=" + numeric + ",prodvers=" + numeric
        + ",mask=0x3f,flags=0,OS=0x40004,fileType=1,subtype=0,date=(0,0)),kids=["
        + "StringFileInfo([StringTable('040904B0',[StringStruct('FileDescription','SPCConverter'),"
        + f"StringStruct('FileVersion','{version}'),StringStruct('ProductName','SPCConverter'),"
        + f"StringStruct('ProductVersion','{version}')])]),"
        + "VarFileInfo([VarStruct('Translation',[1033,1200])])])\n", encoding="utf-8")
    for kind, name, entry in (("cli", "SPCConverterCLI", "spc_converter.py"),
                              ("gui", "SPCConverter", "gui_launcher.py")):
        command = [sys.executable, "-B", "-X", "utf8", "-m", "PyInstaller", "--noconfirm",
                   "--onedir", "--console" if kind == "cli" else "--windowed",
                   "--name", name, "--paths", str(source), "--version-file", str(info),
                   "--distpath", str(work / ("dist-" + kind)),
                   "--workpath", str(work / ("work-" + kind)),
                   "--specpath", str(work / ("spec-" + kind))]
        if kind == "gui":
            for module in ("tkinter", "tkinter.ttk", "tkinter.filedialog", "tkinter.messagebox",
                           "PIL", "PIL.Image", "mutagen"):
                command.extend(("--hidden-import", module))
        subprocess.run([*command, str(source / entry)], check=True, cwd=repo)
    package = output / "SPCConverter"
    shutil.copytree(work / "dist-cli/SPCConverterCLI", package)
    shutil.copytree(work / "dist-gui/SPCConverter", package, dirs_exist_ok=True)
    for name in ("config_profiles.json", "LICENSE"):
        shutil.copy2(repo / name, package / name)
    text = (repo / "README.md").read_text(encoding="utf-8")
    (package / "README.md").write_bytes(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8"))
    shutil.copytree(repo / "data", package / "data")
    archive = output / f"SPCConverter-windows-{version}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(package.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(output).as_posix())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest().upper()
    (output / "SPCConverter-SHA256SUMS.txt").write_text(
        digest + "  " + archive.name + "\n", encoding="ascii")
    (work / "build-receipt.json").write_text(json.dumps({
        "version": version, "source": str(repo), "output": str(output),
        "archive": archive.name, "sha256": digest,
    }, indent=2) + "\n", encoding="utf-8")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    print(build(args.output, args.work))
