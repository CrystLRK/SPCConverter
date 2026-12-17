"""Build the Windows x64 release without launching it."""
from pathlib import Path
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile

from backend.rule_data import INPUTS

BASE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def compiler_tables():
    tables = {}
    for name, relative in INPUTS.items():
        data = (BASE / 'data' / relative).read_bytes()
        if not isinstance(json.loads(data), dict):
            raise ValueError('Invalid compiler input: ' + relative)
        tables[name] = data
    return tables


def main():
    package = importlib.util.find_spec('fmod_toolkit')
    if package is None or package.origin is None:
        raise RuntimeError('Install fmod_toolkit before building the release')
    dll = Path(package.origin).parent / 'libfmod/Windows/x64/fmod.dll'
    if not dll.is_file():
        raise FileNotFoundError(dll)
    relative_dll = Path('fmod_toolkit/libfmod/Windows/x64/fmod.dll')
    command = [
        sys.executable, '-X', 'utf8', '-m', 'PyInstaller',
        '--noconfirm', '--onedir', '--windowed',
        '--name', 'SPCConverterNEW', '--paths', str(BASE / 'backend'),
        '--add-data', f'{BASE / "config_profiles.json"};.',
        '--add-data', f'{BASE / "BACKEND_SNAPSHOT.json"};.',
        '--collect-all', 'UnityPy',
        '--collect-all', '_soundfile_data',
        '--copy-metadata', 'soundfile',
        '--hidden-import', 'fmod_toolkit', '--hidden-import', 'pyfmodex',
        '--add-binary', f'{dll};{relative_dll.parent.as_posix()}',
        '--distpath', str(BASE / 'dist'),
        '--workpath', str(BASE / 'build'),
        '--specpath', str(BASE / 'build-spec'),
    ]
    # Python module discovery does not collect package-local JSON or CPU-selected
    # extension variants. Include their runtime files at the original paths.
    runtime_assets = []
    for name in ('UnityPy', 'fmod_toolkit', 'pyfmodex', 'archspec',
                 'astc_encoder', 'etcpak', 'texture2ddecoder', '_soundfile_data'):
        spec = importlib.util.find_spec(name)
        if spec is None or spec.origin is None:
            raise RuntimeError('Missing build dependency: ' + name)
        package_root = Path(spec.origin).parent
        command.extend(['--collect-submodules', name])
        if name == '_soundfile_data':
            command.extend(['--add-data', f'{package_root / "COPYING"};_soundfile_data'])
        for asset in sorted(package_root.rglob('*')):
            if not asset.is_file() or asset.suffix.lower() not in ('.dll', '.pyd', '.json', '.tpk'):
                continue
            relative = Path(name) / asset.relative_to(package_root)
            flag = '--add-binary' if asset.suffix.lower() in ('.dll', '.pyd') else '--add-data'
            command.extend([flag, f'{asset};{relative.parent.as_posix()}'])
            runtime_assets.append((asset, relative))
        if name == 'archspec':
            for filename in ('COPYRIGHT', 'LICENSE-APACHE', 'LICENSE-MIT', 'NOTICE'):
                asset = package_root / 'json' / filename
                command.extend(['--add-data', f'{asset};archspec/json'])
    # Compile the exact rule bytes into PYZ. Never unpack them beside the app.
    tables = compiler_tables()
    with tempfile.TemporaryDirectory(dir=BASE, prefix='rules-') as directory:
        module = Path(directory) / '_converter_rules.py'
        module.write_text('TABLES = ' + repr(tables) + '\n', encoding='ascii')
        command.extend(['--paths', directory, '--hidden-import', '_converter_rules',
                        str(BASE / 'entry.py')])
        with (BASE / 'BUILD_RELEASE.txt').open('w', encoding='utf-8') as log:
            subprocess.run(command, cwd=BASE, stdout=log, stderr=subprocess.STDOUT, check=True)
    distribution = BASE / 'dist/SPCConverterNEW'
    packaged_dll = distribution / '_internal' / relative_dll
    if not packaged_dll.is_file() or digest(packaged_dll) != digest(dll):
        raise RuntimeError('Frozen FMOD dependency is missing or changed')
    asset_checks = []
    for source, relative in runtime_assets:
        packaged = distribution / '_internal' / relative
        if not packaged.is_file() or digest(packaged) != digest(source):
            raise RuntimeError('Missing or changed runtime resource: ' + relative.as_posix())
        asset_checks.append({'path': relative.as_posix(), 'sha256': digest(packaged)})
    if any((root / 'data').exists() for root in (distribution, distribution / '_internal')):
        raise RuntimeError('Unexpected external compiler tables')
    shutil.copy2(BASE / 'config_profiles.json', distribution / 'config_profiles.json')
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(distribution / 'SPCConverterNEW.exe'))
    pyz_name = next(name for name in archive.toc if name.endswith('.pyz'))
    pyz = archive.open_embedded_archive(pyz_name)
    modules = pyz.toc
    required = ['rule_data', '_converter_rules', 'identity_contract', 'special_screen', 'scene_program',
                'falsum_sources', 'falsum_export', 'falsum_gui', 'soundfile', '_soundfile',
                'UnityPy.export.Texture2DConverter', 'UnityPy.export.AudioClipConverter',
                'fmod_toolkit', 'fmod_toolkit.importer', 'pyfmodex', 'pyfmodex.fmodex']
    missing = [name for name in required if name not in modules]
    if missing:
        raise RuntimeError('Missing frozen modules: ' + ', '.join(missing))
    constants = pyz.extract('_converter_rules').co_consts
    if any(data not in constants for data in tables.values()):
        raise RuntimeError('Embedded compiler input differs from source')
    report = {'distribution': str(distribution), 'dll_path': relative_dll.as_posix(),
              'compiler_inputs': {k: hashlib.sha256(v).hexdigest().upper() for k, v in tables.items()},
              'dll_sha256': digest(dll), 'dll_bytes': dll.stat().st_size,
              'frozen_modules_present': required, 'runtime_assets': asset_checks,
              'application_launched': False}
    (BASE / 'RELEASE_BUILD_CHECK.json').write_text(
        json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
