"""Build the offline Hylian Survivors AppImage on x86-64 Linux."""
import argparse
import io
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile

from setup_common import DIST, SOURCE, install_wheels, stage_ainb, stage_source, verified_download


PYTHON_VERSION = '3.13.18'
PYTHON_RELEASE = '20261110'
PYTHON_SHA256 = 'f2d2199eb25880e07863b391cf7124e7ffa1338b0d65600dfcec117c4223a7fb'
APPIMAGETOOL_VERSION = '1.9.1'
APPIMAGETOOL_SHA256 = 'ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0'
RUNTIME_REVISION = 'caf24f9f712084686bfc24a70b75e50df0aefb9c'
RUNTIME_LICENSE_SHA256 = 'aa154fc9070614bbe7921f89db11efd1dba7a1f3a41685958110e2230f9c0ca1'
APPIMAGE_NAME = 'HylianSurvivors-Setup-linux-x86_64.AppImage'

APP_RUN = '''#!/bin/sh
bundle=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit 1
unset PYTHONHOME PYTHONPATH
if [ "$#" -gt 0 ]; then
    exec "$bundle/python/bin/python3.13" -I -B -u -X utf8 "$bundle/install.py" "$@"
fi
exec "$bundle/python/bin/python3.13" -I -B -u -X utf8 "$bundle/SetupLinux.py"
'''

DESKTOP_ENTRY = '''[Desktop Entry]
Type=Application
Name=Hylian Survivors Setup
Exec=AppRun
Icon=hylian-survivors-setup
Categories=Utility;
Terminal=false
'''


def stage_app(app, work):
    app.mkdir()
    stage_source(app)
    stage_ainb(app, work)
    for name in ('SetupLinux.py', 'hylian-survivors-setup.png'):
        shutil.copyfile(SOURCE / name, app / name)
    (app / 'hylian-survivors-setup.desktop').write_text(DESKTOP_ENTRY, encoding='utf-8')
    launcher = app / 'AppRun'
    launcher.write_text(APP_RUN, encoding='utf-8')
    launcher.chmod(0o755)

    print('Fetching bundled Python for Linux x86-64.', flush=True)
    name = f'cpython-{PYTHON_VERSION}%2B{PYTHON_RELEASE}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz'
    url = f'https://github.com/astral-sh/python-build-standalone/releases/download/{PYTHON_RELEASE}/{name}'
    data = verified_download(url, PYTHON_SHA256)
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        archive.extractall(app, filter='data')
    library = app / 'python' / 'lib' / 'python3.13'
    install_wheels(app / 'requirements.txt', library / 'site-packages', abi='cp313',
                   platforms=('manylinux_2_17_x86_64', 'manylinux_2_28_x86_64'))
    subprocess.run([
        app / 'python' / 'bin' / 'python3.13', '-I', '-B', '-c',
        'import sys, tkinter, evfl, mmh3, zstandard; '
        'tkinter.Tcl(); sys.path.insert(0, sys.argv[1]); import ainb.expression',
        str(app / 'third-party' / 'AINB'),
    ], check=True)


def build_appimage(app, work, output):
    print('Fetching appimagetool.', flush=True)
    url = f'https://github.com/AppImage/appimagetool/releases/download/{APPIMAGETOOL_VERSION}/appimagetool-x86_64.AppImage'
    binary = verified_download(url, APPIMAGETOOL_SHA256)
    tool = work / 'appimagetool'
    tool.write_bytes(binary)
    tool.chmod(0o755)
    # Reuse the tested type-2 runtime from the pinned appimagetool release.
    offset = int(subprocess.check_output([tool, '--appimage-offset'], text=True).strip())
    runtime = work / 'runtime-x86_64'
    runtime.write_bytes(binary[:offset])
    notices = app / 'third-party' / 'AppImage'
    notices.mkdir()
    license_url = f'https://raw.githubusercontent.com/AppImage/type2-runtime/{RUNTIME_REVISION}/LICENSE'
    (notices / 'LICENSE').write_bytes(verified_download(license_url, RUNTIME_LICENSE_SHA256))
    (notices / 'SOURCE.txt').write_text(
        f'https://github.com/AppImage/type2-runtime/tree/{RUNTIME_REVISION}\n', encoding='utf-8')
    subprocess.run([
        tool, '--appimage-extract-and-run', '--no-appstream', '--runtime-file', runtime,
        '--mksquashfs-opt=-processors', '--mksquashfs-opt=2', app, output,
    ], env={**os.environ, 'ARCH': 'x86_64'}, check=True)
    output.chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DIST / APPIMAGE_NAME, help='Output AppImage path')
    args = parser.parse_args()
    if sys.platform != 'linux' or platform.machine() != 'x86_64' or sys.version_info < (3, 12):
        parser.error('Build on x86-64 Linux using Python 3.12 or later.')
    output = args.out.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.installer-build-', dir=output.parent) as temp:
        work = Path(temp)
        app = work / 'HylianSurvivors.AppDir'
        staged_output = work / APPIMAGE_NAME
        stage_app(app, work)
        build_appimage(app, work, staged_output)
        staged_output.replace(output)
    print(f'Created {output}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f'Setup build failed. {error}', file=sys.stderr)
        sys.exit(1)
