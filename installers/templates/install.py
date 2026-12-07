"""Build and install HylianSurvivors from the player's own ROMFS."""
import argparse
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback


HERE = Path(__file__).resolve().parent
PACKAGE_NAME = 'HylianSurvivors'
LONGSHOT_PACKAGE_NAME = 'HyruleSurvivors'
LONGSHOT_MANUAL_PACKAGE_NAME = 'HyruleSurvivors-mod'
LONGSHOT_OUTPUT_NAMES = (LONGSHOT_PACKAGE_NAME, LONGSHOT_MANUAL_PACKAGE_NAME)
LONGSHOT_MOD_ID = 'local/hyrulesurvivors'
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


class SetupProgress:
    """Keep the Windows console current while tools are quiet. Raw output goes to a log."""

    def __init__(self, stream):
        self.stream = stream
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.tick, daemon=True)
        self.phase = None
        self.started = None
        self.status = None

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join()

    def emit(self, event):
        print('HS_SETUP ' + json.dumps(event), file=self.stream, flush=True)

    def show(self, phase, text, percent=None):
        with self.lock:
            if self.phase != phase:
                self.phase = phase
                self.started = time.monotonic()
            self.status = {'type': 'progress', 'phase': phase, 'text': text, 'percent': percent}
            self.render()

    def render(self):
        if self.status is not None:
            self.emit(dict(self.status, seconds=int(time.monotonic() - self.started)))

    def tick(self):
        while not self.stop.wait(1):
            with self.lock:
                self.render()

    def notice(self, kind, text):
        with self.lock:
            self.emit({'type': kind, 'text': text})

    def complete(self, phase, text):
        with self.lock:
            self.emit({'type': 'complete', 'phase': phase, 'text': text,
                       'seconds': int(time.monotonic() - self.started)})
            self.status = None


def run_build_step(script, command, *, on_line=None, **options):
    print(f'Running {script.name}', flush=True)
    detail = ''
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          encoding='utf-8', errors='replace', **options) as process:
        for line in process.stdout:
            print(line, end='', flush=True)
            if line.strip():
                detail = (on_line(line.strip()) or detail) if on_line else line.strip()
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


def build(romfs, work, progress=None):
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
    for index, (script, *args) in enumerate(steps):
        if progress and index in (0, 6, 9):
            progress.show('build', {
                0: 'Preparing character and dialogue assets',
                6: 'Building quests and encounters',
                9: 'Assembling mod files',
            }[index])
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


def install(package, mods, *, keep_previous=True, standalone=False, output_name=PACKAGE_NAME):
    lock = mods / '.hylian-survivors-install.lock'
    try:
        handle = lock.open('x')
    except FileExistsError:
        raise ValueError(f'An install is already applying changes. If it has stopped, remove {lock} and retry.') from None

    saved = []
    backup = None
    destination = mods / output_name
    legacy = [] if standalone else [mods / name for name in LEGACY_PACKAGES]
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
                backups = mods / '.hylian-survivors-backups' if standalone else mods.parent / 'HylianSurvivors-backups'
                if backups.is_symlink() or backups.is_junction():
                    raise ValueError(f'The backup location must be a regular folder. Move {backups} aside and retry.')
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


def validate_romfs(romfs):
    for path in REQUIRED_ROMFS:
        if not (romfs / path).is_file():
            raise ValueError(f'Missing {path}. Select the complete, unmodified game with Product.111 actor tables.')
    for name in ('WarpEvent', 'Dm_SY_Ocarina'):
        stock_event(romfs, name)


@contextmanager
def extraction_folder(path):
    """Own only a freshly created extraction directory, never a pre-existing one."""
    path.mkdir()
    try:
        yield path
    finally:
        try:
            shutil.rmtree(path)
        except OSError as error:
            print(f'Could not remove temporary RomFS at {path}: {error}', file=sys.stderr, flush=True)


def extract_nup(nup, builder, extraction, progress=None):
    print(f'Extracting your .nup into {extraction / "romfs"}', flush=True)
    command = [builder, 'extract-romfs', '--game', nup, '--out', extraction, '--output']
    if progress is None:
        run_build_step(builder, [*command, 'text'])
    else:
        run_build_step(builder, [*command, 'json'], on_line=lambda line: report_extraction(line, progress))
    romfs = extraction / 'romfs'
    if not romfs.is_dir():
        raise ValueError('Longshot did not create an extracted romfs folder.')
    return romfs


def report_extraction(line, progress):
    try:
        event = json.loads(line)
    except ValueError:
        return line  # Keep a readable error from a builder that could not start JSON output.
    if not isinstance(event, dict):
        return line
    kind = event.get('type')
    if kind == 'progress':
        fraction = event.get('fraction')
        # JSON may come from an older builder. Ignore unknown or invalid fields.
        if isinstance(fraction, (int, float)) and 0 <= fraction <= 1:
            progress.show('extract', 'Extracting RomFS from your game image', int(fraction * 100))
    elif kind == 'warning':
        progress.notice('warning', event.get('text') or 'Longshot reported a warning during extraction.')
    elif kind == 'error':
        return event.get('text') or 'Longshot could not extract the game image.'
    return None


def add_to_longshot_profile(builder, profile, package):
    # Let Longshot copy/register the file-only mod and update the profile's enabled list.
    command = [builder, '--profile', profile, '--output', 'text', 'mod']
    try:
        run_build_step(builder, [*command, 'add', package, '--replace'])
        # Replacing an existing import preserves its switch state, even if it was off.
        run_build_step(builder, [*command, 'enable', LONGSHOT_MOD_ID])
    except (OSError, ValueError) as error:
        raise ValueError(f'Could not install into the selected profile. {error} '
                         f'The finished mod is still in {package}. Use Add a folder on the Launcher Mods page.') from error


def describe_package(package, *, longshot):
    # Keep display metadata outside RomFS. Longshot 4 uses TOML; older tools use JSON.
    for name in ('README.md', 'preview.jpg', 'mod.toml' if longshot else 'mod.json'):
        shutil.copyfile(HERE / 'mod-info' / name, package / name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--romfs', type=Path, help='Complete, unmodified game romfs folder')
    source.add_argument('--nup', type=Path, help='Your own supported game .nup image')
    parser.add_argument('--longshot-builder', type=Path, help='Installed Longshot builder, required for --nup')
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument('--mods', type=Path, help=f'Mods folder where {PACKAGE_NAME} will be installed')
    destination.add_argument('--output-dir', type=Path, help=f'Existing folder in which to create {PACKAGE_NAME} only')
    parser.add_argument('--output-name', choices=(PACKAGE_NAME, *LONGSHOT_OUTPUT_NAMES), default=PACKAGE_NAME,
                        help='Folder name for --output-dir')
    parser.add_argument('--extract-dir', type=Path, help='New temporary folder beside the standalone mod, for --nup')
    parser.add_argument('--longshot-profile', type=Path, help='Also install the result into this Longshot profile')
    parser.add_argument('--setup-log', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--create-mods', action='store_true', help='Create the selected mods folder if needed')
    args = parser.parse_args()
    if args.setup_log is None:
        return run_installer(parser, args)
    with (args.setup_log.open('x', encoding='utf-8', buffering=1) as log,
          SetupProgress(sys.stdout) as progress, redirect_stdout(log), redirect_stderr(log)):
        try:
            run_installer(parser, args, progress)
        except Exception as error:
            traceback.print_exc()
            progress.notice('error', str(error))
            return 1


def run_installer(parser, args, progress=None):
    supplied_source = args.romfs or args.nup
    supplied_destination = args.mods or args.output_dir
    if (supplied_source is None) != (supplied_destination is None):
        parser.error('Supply --romfs or --nup together with --mods or --output-dir.')
    if (args.nup is None) != (args.longshot_builder is None):
        parser.error('Supply --longshot-builder with --nup only.')
    if args.create_mods and args.mods is None:
        parser.error('--create-mods requires --mods.')
    standalone = args.output_dir is not None
    if args.output_name != PACKAGE_NAME and not standalone:
        parser.error('--output-name requires --output-dir.')
    if args.extract_dir is not None and (not standalone or args.nup is None):
        parser.error('--extract-dir requires --nup and --output-dir.')
    profile = None
    if args.longshot_profile is not None:
        if not standalone or args.nup is None:
            parser.error('--longshot-profile requires --nup and --output-dir.')
        profile = filesystem_path(args.longshot_profile.resolve())
        if not (profile / 'profile.json').is_file():
            raise ValueError('The selected Longshot profile is missing profile.json.')
        profile_mods = profile / 'mods'
        if profile_mods.exists() and not profile_mods.is_dir():
            raise ValueError('The selected profile has a file named mods. Choose a different profile or move the file.')
    nup = builder = None
    extraction = None
    if supplied_source is None:
        installer = HERE.parent if HERE.name.casefold() == 'install-scripts' else HERE
        mods = installer.parent
        romfs = mods.parent / 'romfs'
        if mods.name.casefold() != 'mods' or not filesystem_path(romfs).is_dir():
            raise ValueError('Put the entire installer folder inside mods, next to the game romfs folder.')
    else:
        selected = supplied_source.resolve()
        mods = supplied_destination.resolve()
        if not filesystem_path(mods).is_dir() and (not args.create_mods or filesystem_path(mods).exists()):
            raise ValueError('Choose an existing output folder.')
        targets = (args.output_name,) if standalone else (PACKAGE_NAME, *LEGACY_PACKAGES)
        if any(selected.is_relative_to((mods / name).resolve()) for name in targets):
            raise ValueError('The selected game source is inside a folder this setup would replace. Move it first.')
        romfs = None
        if args.nup is not None:
            nup = filesystem_path(selected)
            builder = filesystem_path(args.longshot_builder.resolve())
            if selected.suffix.casefold() != '.nup' or not nup.is_file():
                raise ValueError('Choose an existing .nup image.')
            if not builder.is_file():
                raise ValueError('Choose an installed Longshot builder that supports extract-romfs.')
            if args.extract_dir is not None:
                # Resolve the parent, but don't follow or replace an existing target.
                folder = args.extract_dir
                if folder.parent.resolve() != mods or folder.name.casefold() == args.output_name.casefold():
                    raise ValueError('The temporary RomFS folder must be a new folder beside the mod.')
                extraction = filesystem_path(mods / folder.name)
        else:
            romfs = selected
            if mods.is_relative_to(romfs):
                raise ValueError('The output folder is inside the stock romfs. Choose a separate output folder.')
    display_mods = mods
    mods = filesystem_path(mods)
    if romfs is not None:
        romfs = filesystem_path(romfs)
        validate_romfs(romfs)
    if args.create_mods:
        mods.mkdir(exist_ok=True)
    # Stage on the destination volume so publication is a rename.
    with tempfile.TemporaryDirectory(prefix='.hs-build-', dir=mods) as temp:
        work = Path(temp)
        build_options = {'progress': progress} if progress else {}
        if nup is None:
            if progress:
                progress.show('build', 'Preparing files for the mod')
            print(f'Building {args.output_name} from your RomFS folder.', flush=True)
            package = build(romfs, work, **build_options)
        else:
            with extraction_folder(extraction or work / 'source') as folder:
                if progress:
                    progress.show('extract', 'Opening your game image', 0)
                    romfs = extract_nup(nup, builder, folder, progress)
                else:
                    romfs = extract_nup(nup, builder, folder)
                validate_romfs(romfs)
                if progress:
                    progress.complete('extract', 'RomFS extracted')
                    progress.show('build', 'Preparing files for the mod')
                print(f'Building {args.output_name} from the extracted RomFS.', flush=True)
                package = build(romfs, work, **build_options)
                if progress:
                    progress.show('build', 'Removing temporary RomFS')
        if progress:
            progress.show('build', 'Verifying and saving mod files')
        check_package(package)
        describe_package(package, longshot=(profile is not None or args.output_name in LONGSHOT_OUTPUT_NAMES))
        install(package, mods, keep_previous=args.mods is None, standalone=standalone, output_name=args.output_name)
    if progress:
        progress.complete('build', 'Mod built and verified')
    if profile is not None:
        if progress:
            progress.show('install', 'Copying and enabling the mod for your profile')
        add_to_longshot_profile(builder, profile, mods / args.output_name)
        if progress:
            progress.complete('install', 'Mod installed into Longshot')
    print(f'{"Created" if standalone else "Installed"} {display_mods / args.output_name}')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(f'Installation failed. {error}', file=sys.stderr)
        sys.exit(1)
