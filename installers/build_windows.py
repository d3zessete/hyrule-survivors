"""Build an offline Hyrule Survivors setup executable for x64 Windows."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from setup_common import DIST, SOURCE, install_wheels, stage_ainb, stage_source, unpack

PYTHON_VERSION = '3.13.16'
PYTHON_ABI = 'cp313'
PYTHON_SHA256 = '97dae5274cc54867065e8d5a3226e48c35017ed332a0fdb0e27d5b5821961297'


def create_bundle(work):
    payload = work / 'payload'
    payload.mkdir()
    stage_source(payload)
    stage_ainb(payload, work)

    print('Fetching the portable Windows Python runtime.', flush=True)
    runtime = payload / 'python'
    url = f'https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip'
    unpack(url, PYTHON_SHA256, runtime)
    locations = runtime / f'python{PYTHON_ABI.removeprefix("cp")}._pth'
    with locations.open('a', encoding='utf-8') as paths:
        paths.write('\nLib/site-packages\n')
    install_wheels(payload / 'requirements.txt', runtime / 'Lib' / 'site-packages',
                   abi=PYTHON_ABI, platforms=('win_amd64',))

    bundle = work / 'HylianSurvivors.zip'
    with ZipFile(bundle, 'w', compression=ZIP_DEFLATED) as archive:
        for path in sorted(payload.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(payload))
    return bundle


def compile_launcher(compiler, bundle, output):
    subprocess.run([
        compiler, '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/codepage:65001',
        '/reference:System.Core.dll', '/reference:System.Windows.Forms.dll', '/reference:System.Drawing.dll',
        '/reference:System.IO.Compression.FileSystem.dll', '/reference:System.Web.Extensions.dll',
        f'/resource:{bundle},HylianSurvivors.zip', f'/out:{output}',
        *(SOURCE / name for name in ('Setup.cs', 'SetupPlan.cs', 'SetupRunner.cs')),
    ], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DIST / 'HylianSurvivors-Setup.exe',
                        help='Where to save the setup executable')
    args = parser.parse_args()
    if os.name != 'nt':
        parser.error('Run this builder on Windows.')
    compiler = Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Microsoft.NET' / 'Framework64' / 'v4.0.30319' / 'csc.exe'
    if not compiler.is_file():
        parser.error('The Windows .NET Framework C# compiler was not found.')
    output = args.out.absolute()
    if output.suffix.lower() != '.exe':
        parser.error('Choose an .exe filename for --out.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix='.installer-build-') as directory:
        work = Path(directory)
        bundle = create_bundle(work)
        staged = work / output.name
        compile_launcher(compiler, bundle, staged)
        staged.replace(output)
    print(f'Created {output}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Setup build failed. {error}')
