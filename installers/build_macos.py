"""Build an offline Hylian Survivors setup app on macOS."""
import argparse
import io
from pathlib import Path
import platform
import plistlib
import subprocess
import sys
import tarfile
import tempfile

from setup_common import DIST, SOURCE, install_wheels, stage_ainb, stage_source, verified_download

PYTHON_VERSION = '3.13.18'
PYTHON_ABI = 'cp313'
PYTHON_RELEASE = '20261110'
MACOS_MINIMUM = '13.0'
APP_NAME = 'HylianSurvivors-Setup'
RUNTIMES = {
    'arm64': ('aarch64', 'macosx_11_0_arm64',
              '7a2384641584ab9984221fcb0fc9265df465922af71be71410529e2a9c3f0540'),
    'x86_64': ('x86_64', 'macosx_10_13_x86_64',
               'd27d59a722db9f69926eb6d9564071247221f45a04da920ea7f3001c97e32f9b'),
}


def stage_runtime(resources, arch):
    target, wheel_platform, digest = RUNTIMES[arch]
    print(f'Fetching bundled Python for macOS {arch}.', flush=True)
    name = f'cpython-{PYTHON_VERSION}%2B{PYTHON_RELEASE}-{target}-apple-darwin-install_only_stripped.tar.gz'
    url = f'https://github.com/astral-sh/python-build-standalone/releases/download/{PYTHON_RELEASE}/{name}'
    data = verified_download(url, digest)
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        archive.extractall(resources, filter='data')
    library = resources / 'python' / 'lib' / 'python3.13'
    install_wheels(resources / 'requirements.txt', library / 'site-packages',
                   abi=PYTHON_ABI, platforms=(wheel_platform,))


def write_plist(contents, arch):
    with (contents / 'Info.plist').open('wb') as output:
        plistlib.dump({
            'CFBundleExecutable': APP_NAME,
            'CFBundleIdentifier': 'io.github.raald.hylian-survivors-setup',
            'CFBundleName': 'Hylian Survivors Setup',
            'CFBundlePackageType': 'APPL',
            'CFBundleShortVersionString': '1.0',
            'CFBundleVersion': '1',
            'LSMinimumSystemVersion': MACOS_MINIMUM,
            'LSArchitecturePriority': [arch],
            'NSHighResolutionCapable': True,
        }, output)


def check_runtime(resources):
    python = resources / 'python' / 'bin' / 'python3.13'
    compiler = resources / 'third-party' / 'AINB'
    probe = ('import sys; sys.path.insert(0, sys.argv[1]); '
             'import evfl, mmh3, zstandard, ainb.expression')
    subprocess.run([python, '-I', '-B', '-c', probe, compiler], check=True)
    subprocess.run([python, '-I', '-B', resources / 'install.py', '--help'], check=True)


def build_app(app, work, arch):
    contents = app / 'Contents'
    resources, binaries = contents / 'Resources', contents / 'MacOS'
    resources.mkdir(parents=True)
    binaries.mkdir()
    stage_source(resources)
    stage_ainb(resources, work)
    stage_runtime(resources, arch)
    write_plist(contents, arch)
    subprocess.run(['/usr/bin/xcrun', 'swiftc', '-O', '-target', f'{arch}-apple-macos{MACOS_MINIMUM}',
                    '-o', binaries / APP_NAME, SOURCE / 'Setup.swift'], check=True)
    check_runtime(resources)
    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', app], check=True)
    subprocess.run(['/usr/bin/codesign', '--verify', '--strict', app], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DIST / f'{APP_NAME}.app',
                        help='Path for the new .app bundle')
    args = parser.parse_args()
    if sys.platform != 'darwin':
        parser.error('Build on macOS with the Xcode command-line tools installed.')
    arch = platform.machine()
    if arch not in RUNTIMES:
        parser.error(f'Unsupported macOS architecture {arch}.')
    output = args.out.absolute()
    if output.suffix.lower() != '.app' or output.exists() or output.is_symlink():
        parser.error('Choose a new .app path for --out.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.installer-build-') as directory:
        work = Path(directory)
        staged = work / output.name
        build_app(staged, work, arch)
        staged.rename(output)
    print(f'Created {output} for {arch}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        sys.exit(f'Setup build failed. {error}')
