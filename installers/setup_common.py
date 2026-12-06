"""Stage the shared offline installer sources and Python dependencies."""
import hashlib
import io
import json
from pathlib import Path
import shutil
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SOURCE = HERE / 'templates'
DIST = HERE.parent / 'dist'
MOD_SOURCE = HERE.parent / 'mod-source'
AINB_REVISION = '976b59f9c56bc9a3906952e1ceab01d8d1edc817'
AINB_SHA256 = '87b2d5acebcd8c869fd62be1674e3cd5b0033a31d81f76de2cb903509cab01ad'


def verified_download(url, sha256):
    with urlopen(url, timeout=45) as response:
        binary = response.read()
    if hashlib.sha256(binary).hexdigest() != sha256:
        raise ValueError(f'The download failed its integrity check. {url}')
    return binary


def unpack(url, sha256, destination):
    with ZipFile(io.BytesIO(verified_download(url, sha256))) as archive:
        archive.extractall(destination)


def pinned_requirements(path):
    for line in path.read_text(encoding='utf-8').splitlines():
        requirement = line.split('#', 1)[0].strip()
        if not requirement:
            continue
        if requirement.startswith('-r '):
            yield from pinned_requirements(path.parent / requirement[3:].strip())
        else:
            package, pin, version = requirement.partition('==')
            if not (package and pin and version):
                raise ValueError(f'Expected a pinned dependency in {path}. Found {requirement!r}.')
            yield package, version


def install_wheels(requirements, destination, *, abi, platforms):
    supported_platforms = set(platforms)
    for name, version in pinned_requirements(requirements):
        print(f'Fetching {name} {version} for bundled Python.', flush=True)
        with urlopen(f'https://pypi.org/pypi/{name}/{version}/json', timeout=45) as response:
            release = json.load(response)
        candidates = []
        for dist in release['urls']:
            filename = dist['filename']
            if not filename.endswith('.whl'):
                continue
            _, python_tag, abi_tag, platform_tag = filename[:-4].rsplit('-', 3)
            if (python_tag, abi_tag, platform_tag) == ('py3', 'none', 'any') or (
                python_tag == abi_tag == abi
                and not supported_platforms.isdisjoint(platform_tag.split('.'))
            ):
                candidates.append(dist)
        if len(candidates) != 1:
            raise ValueError(f'Expected one {name} {version} wheel for {abi} on {", ".join(platforms)}.')
        wheel, = candidates
        unpack(wheel['url'], wheel['digests']['sha256'], destination)


def stage_source(payload):
    for name in ('install.py', 'requirements.txt', 'build-assets.json'):
        shutil.copyfile(SOURCE / name, payload / name)
    shutil.copytree(SOURCE / 'mod-info', payload / 'mod-info')
    for name, config in (('MarketRowBehindWindmill', 'row.json'), ('LakeHyliaHousing', 'housing.json')):
        source = MOD_SOURCE / name
        target = payload / 'mod-source' / name
        tools = target / 'tools'
        tools.mkdir(parents=True)
        for filename in (config, 'requirements.txt'):
            shutil.copyfile(source / filename, target / filename)
        for script in sorted((source / 'tools').glob('*.py')):
            if not script.name.startswith('test_'):
                shutil.copyfile(script, tools / script.name)

    for name in json.loads((SOURCE / 'build-assets.json').read_text(encoding='utf-8')):
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(MOD_SOURCE.parent / name, target)

    native_vendor = MOD_SOURCE / 'LakeHyliaHousing' / 'tools' / 'vendor'
    vendor = payload / 'mod-source' / 'LakeHyliaHousing' / 'tools' / 'vendor'
    vendor.mkdir()
    for name in ('byml.py', 'zsmod.py', 'zstool.py', 'LICENSE', 'ORIGIN.md'):
        shutil.copyfile(native_vendor / name, vendor / name)


def stage_ainb(payload, work):
    print('Fetching the AINB compiler source.', flush=True)
    unpack(f'https://codeload.github.com/dt-12345/ainb/zip/{AINB_REVISION}', AINB_SHA256, work)
    ainb = work / f'AINB-{AINB_REVISION}'
    compiler = payload / 'third-party' / 'AINB'
    shutil.copytree(ainb / 'ainb', compiler / 'ainb')
    for name in ('LICENSE', 'README.md'):
        shutil.copyfile(ainb / name, compiler / name)
