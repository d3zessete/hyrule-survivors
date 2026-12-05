"""Build and install HylianSurvivors from the player's own ROMFS."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
PACKAGE_NAME = 'HylianSurvivors'
LEGACY_PACKAGES = ('MarketRowBehindWindmill-adult', 'LakeHyliaHousing-adult')
REGISTRY_FILES = (
    'RSDB/ActorInfo.Product.111.rstbl.byml.zs',
    'RSDB/GameActorInfo.Product.111.rstbl.byml.zs',
    'System/Resource/ResourceSizeTable.Product.111.Nin_Ounce_NVN2.rsizetable.zs',
)
REQUIRED_ROMFS = ('Pack/ZsDic.pack.zs', 'GameData/GameDataList.Product.110.byml.zs', *REGISTRY_FILES)

# The Windows embeddable runtime gets its import paths from a ._pth file.
RUN_SCRIPT = '''
import runpy
import sys

sys.path[:0] = sys.argv[1:4]
sys.argv = sys.argv[4:]
runpy.run_path(sys.argv[0], run_name='__main__')
'''


def stock_event(romfs, name):
    for suffix in ('.bfevfl.zs', '.bfevfl'):
        path = romfs / 'Event' / 'EventFlow' / (name + suffix)
        if path.is_file():
            return path
    raise ValueError(f'Missing {name} in Event/EventFlow. Select the complete, unmodified Longshot romfs.')


def filesystem_path(path):
    """Use extended Win32 paths for resolved Windows filesystem locations."""
    if not isinstance(path, PureWindowsPath):
        return path
    text = str(path)
    if text.startswith(('\\\\?\\', '\\\\.\\')):
        return path
    if text.startswith('\\\\'):
        return type(path)('\\\\?\\UNC\\' + text[2:])
    return type(path)('\\\\?\\' + text)


def run_build_step(script, command, **options):
    print(f'Running {script.name}', flush=True)
    detail = ''
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding='utf-8', errors='replace', **options) as process:
        for line in process.stdout:
            print(line, end='', flush=True)
            if line.strip():
                detail = line.strip()
        code = process.wait()
    if code:
        message = f'{script.name} failed with exit code {code}.'
        raise ValueError(f'{message} {detail}' if detail else message)


def check_build_assets(payload):
    manifest = payload / 'build-assets.json'
    if not manifest.is_file():
        raise ValueError('The installer is missing build-assets.json. Use a complete installer package.')
    for name in json.loads(manifest.read_text(encoding='utf-8')):
        if not (payload / name).is_file():
            raise ValueError(f'The installer is missing {name}. Use a complete installer package.')


def build(romfs, work):
    check_build_assets(HERE)
    warp = stock_event(romfs, 'WarpEvent')
    stock_event(romfs, 'Dm_SY_Ocarina')
    source = work / 'mod-source'
    shutil.copytree(HERE / 'mod-source', source)
    row = source / 'MarketRowBehindWindmill' / 'tools'
    lake = source / 'LakeHyliaHousing' / 'tools'
    for folder in (row, lake):
        (folder / 'assets').mkdir()

    # Load the complete pinned AINB source, including its expression compiler.
    paths = (HERE / 'third-party' / 'AINB', row, lake)
    env = dict(os.environ, PYTHONPATH='', PYTHONNOUSERSITE='1', PYTHONHASHSEED='0',
               TEMP=str(work), TMP=str(work), TMPDIR=str(work))
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    out = work / 'built'
    steps = (
        (row / 'elevator_ai.py', '--compile'),
        (row / 'character_idle.py',),
        (row / 'character_patrol.py',),
        (row / 'character_talk.py',),
        (row / 'fairy_waystone.py',),
        (lake / 'lake_talk.py',),
        (row / 'carpenter_prototype.py', '--romfs', romfs),
        (row / 'farore_well_flow.py', '--romfs', romfs, '--warp', warp),
        # The encounter compiler reads the generated warp flow and supplies the boss templates.
        (row / 'encounters.py', '--romfs', romfs),
        (row / 'adult_world.py', '--romfs', romfs, '--out', out, '--require-lakeside-song'),
    )
    for script, *args in steps:
        command = [sys.executable, '-X', 'utf8', '-B', '-u', '-c', RUN_SCRIPT, *paths, script, *args]
        # Windows can use extended paths in the absolute arguments without
        # requiring CreateProcess to adopt a potentially long current directory.
        run_build_step(script, command, cwd=None if os.name == 'nt' else work, env=env, creationflags=creationflags)
    return out / PACKAGE_NAME


def check_package(package):
    report = json.loads((package / 'BUILD.json').read_text(encoding='utf-8'))
    if report.get('package') != PACKAGE_NAME:
        raise ValueError(f'The build did not produce {PACKAGE_NAME}')
    romfs = package / 'romfs'
    files = {p.relative_to(romfs).as_posix() for p in romfs.rglob('*') if p.is_file()}
    expected = set(report['outputs'])
    if not files:
        raise ValueError(f'The build produced no ROMFS files for {PACKAGE_NAME}')
    if files != expected:
        missing, unexpected = expected - files, files - expected
        sample = min(missing or unexpected)
        raise ValueError(f'Build output is incomplete for {PACKAGE_NAME} '
                         f'({len(missing)} missing, {len(unexpected)} unexpected). Check {sample}.')
    for path in REGISTRY_FILES:
        if path not in files or hashlib.sha256((romfs / path).read_bytes()).hexdigest() != report['shared_registry_sha256'].get(path):
            raise ValueError(f'Build registry failed verification: {path}')


def install(package, mods, *, keep_previous=True):
    lock = mods / '.hylian-survivors-install.lock'
    try:
        handle = lock.open('x')
    except FileExistsError:
        raise ValueError(f'An install is already applying changes. If it has stopped, remove {lock} and retry.') from None

    saved = []
    backup = None
    destination = mods / PACKAGE_NAME
    legacy = [mods / name for name in LEGACY_PACKAGES]
    keep_backup = keep_previous
    try:
        targets = [destination, *legacy]
        for target in targets:
            if target.is_symlink() or target.is_junction() or (target.exists() and not target.is_dir()):
                raise ValueError(f'The destination must be a regular folder. Move {target} aside and retry.')

        previous = [target for target in targets if target.exists()]
        if previous:
            # Keep the first migration recoverable from any setup frontend.
            keep_backup = keep_backup or any(target in legacy for target in previous)
            if keep_backup:
                backups = mods.parent / 'HylianSurvivors-backups'
                backups.mkdir(exist_ok=True)
                backup = Path(tempfile.mkdtemp(prefix='previous-', dir=backups))
                print(f'Saving previous installs in {backup}', flush=True)
            else:
                backup = Path(tempfile.mkdtemp(prefix='.hs-previous-', dir=mods))
                print(f'Replacing {destination}', flush=True)
            for target in previous:
                copy = backup / target.name
                target.rename(copy)
                saved.append((copy, target))

        package.rename(destination)
    except BaseException:
        for copy, target in reversed(saved):
            copy.rename(target)
        if backup is not None:
            backup.rmdir()
        raise
    else:
        if backup is not None and not keep_backup:
            try:
                shutil.rmtree(backup)
            except OSError:
                print(f'Could not delete the previous install in {backup}.', file=sys.stderr, flush=True)
    finally:
        handle.close()
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', type=Path, help='Complete, unmodified Longshot romfs folder')
    parser.add_argument('--mods', type=Path, help=f'Mods folder where {PACKAGE_NAME} will be installed')
    parser.add_argument('--create-mods', action='store_true', help='Create the selected mods folder if needed')
    args = parser.parse_args()
    if (args.romfs is None) != (args.mods is None):
        parser.error('Supply both --romfs and --mods.')
    if args.create_mods and args.mods is None:
        parser.error('--create-mods requires --romfs and --mods.')
    if args.romfs is None:
        mods = HERE.parent
        romfs = mods.parent / 'romfs'
        if mods.name.casefold() != 'mods' or not filesystem_path(romfs).is_dir():
            raise ValueError('Put HylianSurvivors-install inside mods, next to the game romfs folder.')
    else:
        romfs = args.romfs.resolve()
        mods = args.mods.resolve()
        if not filesystem_path(mods).is_dir() and (not args.create_mods or filesystem_path(mods).exists()):
            raise ValueError('Choose an existing mods folder.')
        if mods.is_relative_to(romfs) or any(
                romfs.is_relative_to((mods / name).resolve()) for name in (PACKAGE_NAME, *LEGACY_PACKAGES)):
            raise ValueError('The selected mods folder overlaps the stock romfs. Choose a separate mods folder.')
    display_mods = mods
    romfs, mods = filesystem_path(romfs), filesystem_path(mods)
    for path in REQUIRED_ROMFS:
        if not (romfs / path).is_file():
            raise ValueError(f'Missing {path}. Select the complete, unmodified Longshot romfs with Product.111 actor tables.')
    for name in ('WarpEvent', 'Dm_SY_Ocarina'):
        stock_event(romfs, name)
    if args.create_mods:
        mods.mkdir(exist_ok=True)
    print(f'Installing {PACKAGE_NAME} in {display_mods}', flush=True)
    # Stage under mods so the completed folder can be moved into place on the same volume.
    with tempfile.TemporaryDirectory(prefix='.hs-build-', dir=mods) as temp:
        package = build(romfs, Path(temp))
        check_package(package)
        install(package, mods, keep_previous=args.mods is None)
    print(f'Installed {display_mods / PACKAGE_NAME}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        print(f'Installation failed. {error}', file=sys.stderr)
        sys.exit(1)
