"""Build the Hylian Survivors Python installer ZIP without bundling Python."""

import argparse
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

from setup_common import DIST, SOURCE, stage_ainb, stage_source

PACKAGE = 'HylianSurvivors-install'


def build(output):
    output = output.resolve()
    if output.suffix.lower() != '.zip':
        raise ValueError('Choose a .zip filename for --out.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.installer-build-', dir=output.parent) as temp:
        work = Path(temp)
        payload = work / PACKAGE
        payload.mkdir()
        stage_source(payload)
        stage_ainb(payload, work)
        for name in ('install-win.ps1', 'INSTALL.txt'):
            shutil.copyfile(SOURCE / name, payload / name)

        archive = work / output.name
        with ZipFile(archive, 'w', compression=ZIP_DEFLATED) as zipped:
            for path in sorted(payload.rglob('*')):
                if path.is_file():
                    zipped.write(path, path.relative_to(work).as_posix())
        archive.replace(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=DIST / f'{PACKAGE}.zip', help='Output ZIP path')
    args = parser.parse_args()
    print(f'Created {build(args.out)}')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f'Setup build failed. {error}')
