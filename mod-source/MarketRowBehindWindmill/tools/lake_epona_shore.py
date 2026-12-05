"""Keep the adult horse-only lake and river barriers."""

import math
import struct
import sys
from array import array

from farore_well import identity
from lake_details import place

BLOCKER = 'FldObj_AirWall_Horse_GenerateNavMesh'
LAKE_SURFACES = tuple(f'Obj_LakeHrl_WaterPlane_A_{i:02}' for i in (5, 6, 7))
WATER_ACTORS = {
    'HyruleField': (
        *LAKE_SURFACES,
        'Land_RiverRail_LakeHrl_A', 'Land_RiverRail_LakeHrl_B',
        *(f'Land_HrlField_ZoraRiver_A_{i:02}' for i in (1, 2, 3, 4, 5, 7)),
        'Land_LakeHrl_DriedupRiver_A_01',
        'Land_HrlField_KakarikoWaterPlane_A_01',
    ),
    'GerudoValley': (
        'Land_RiverRail_GerudoValley',
        *(f'Land_RiverRail_GerudoValley_{suffix}' for suffix in 'BCDEF'),
    ),
    'ZoraRiver': (
        'Land_RiverRail_ZoraRiver', 'Land_RiverRail_ZorarRiver_D',
        *(f'Land_RiverRail_ZoraRiver_{suffix}' for suffix in 'BCEF'),
        *(f'Land_ZoraRiver_WaterPlaneFlowing_A_{i:02}' for i in (1, 2, 3, 4)),
    ),
}
SURFACE_CLEARANCE = .15
SUBMERGED_DEPTH = 1.5


def water_samples(data):
    """Read extents, surface heights, and hole flags from a Phive heightfield."""
    header_size, sample_size, extra_size = 0x30, 8, 2
    if data[:8] != b'Phive\0\1\0' or len(data) < header_size:
        raise ValueError('Expected a stock water collision heightfield')
    width, length, high, low, half_x, half_z = struct.unpack_from('<2I4f', data, 0x14)
    sample_count = width * length
    if (width <= 1 or length <= 1 or not low < high or not min(half_x, half_z) > 0
            or len(data) != header_size + (sample_size + extra_size) * sample_count):
        raise ValueError('Unexpected dimensions for a stock water collision heightfield')
    end = header_size + sample_size * sample_count
    mask = data[header_size + 6:end:sample_size]
    if set(mask) != {0, 0x80}:
        raise ValueError('Unexpected water and hole flags in a collision heightfield')
    records = array('H', memoryview(data)[header_size:end].tobytes())
    if sys.byteorder != 'little':
        records.byteswap()
    return width, length, low, high, half_x, half_z, mask, records[::4]


def wet_tiles(width, length, steps, mask, heights, low, high, tile_size, elevation_step):
    """Choose tiles wholly supported by wet samples and record elevation bands."""
    span_x, span_z = (max(1, round(tile_size / step)) for step in steps)
    xs = [*range(0, width - 1, span_x), width - 1]
    zs = [*range(0, length - 1, span_z), length - 1]
    height_scale = (high - low) / 65535.
    rows = []
    for z0, z1 in zip(zs, zs[1:]):
        spans = [z * width for z in range(z0, z1 + 1)]
        row = []
        for x0, x1 in zip(xs, xs[1:]):
            if any(any(mask[pos + x0:pos + x1 + 1]) for pos in spans):
                row.append(None)
                continue
            values = [h for pos in spans for h in heights[pos + x0:pos + x1 + 1]]
            bottom = low + min(values) * height_scale
            top = low + max(values) * height_scale
            row.append((math.floor(bottom / elevation_step), math.ceil(top / elevation_step)))
        rows.append(row)
    return xs, zs, rows


def rectangles(rows):
    """Merge wet tiles whose top sits at the same elevation."""
    starts = {}
    for z, row in enumerate([*rows, []]):
        spans = []
        last, x0 = None, 0
        for x, cell in enumerate([*row, None]):
            band = cell[1] if cell is not None else None
            if band != last:
                if last is not None:
                    spans.append((x0, x, last))
                last, x0 = band, x
        for span in starts.keys() - set(spans):
            yield span[0], starts[span], span[1], z, span[2]
        starts = {span: starts.get(span, z) for span in spans}


def water_boxes(actor, data, api):
    """Convert wet tiles into the native four-meter box's placements."""
    width, length, low, high, half_x, half_z, mask, heights = water_samples(data)
    step_x, step_z = 2 * half_x / (width - 1), 2 * half_z / (length - 1)
    lake = actor['Gyaml'] in LAKE_SURFACES
    tile_size, elevation_step = (2., .25) if lake else (3., .5)
    for tile in (tile_size, 1., min(step_x, step_z)):
        xs, zs, rows = wet_tiles(width, length, (step_x, step_z), mask, heights, low, high, tile, elevation_step)
        areas = sorted(rectangles(rows))
        if areas:
            break
    if not areas:
        raise ValueError(f'No traversable water cells in {actor["Gyaml"]}')
    rotation = actor.get('Rotate', [0., 0., 0.])
    sx, sy, sz = actor.get('Scale', (1., 1., 1.))
    for a, b, c, d, high_band in areas:
        x0, x1, z0, z1 = xs[a], xs[c], zs[b], zs[d]
        low_band = min(cell[0] for row in rows[b:d] for cell in row[a:c])
        bottom = sy * low_band * elevation_step - SUBMERGED_DEPTH
        top = sy * high_band * elevation_step + SURFACE_CLEARANCE
        center = [sx * (step_x * (x0 + x1) / 2 - half_x), bottom,
                  sz * (step_z * (z0 + z1) / 2 - half_z)]
        position = api.local_offset(actor['Translate'], rotation, center)
        scale = [sx * step_x * (x1 - x0) / 4, (top - bottom) / 4, sz * step_z * (z1 - z0) / 4]
        yield (x0, z0, x1, z1), position, rotation, scale


def add(maps, resource, raw, scene_path, banc_path, api):
    """Add barriers only to adult rideable maps. The pony uses its own recovery rule."""
    blocker_pack = f'Pack/Actor/{BLOCKER}.pack.zs'
    if resource.get(blocker_pack) < len(raw(blocker_pack)):
        raise ValueError(f'The original ROMFS resource table is missing {blocker_pack}')

    def scene(path):
        return api.byml.loads(maps[path] if path in maps else raw(path))

    report, fields = {}, {}
    for place_name, names in WATER_ACTORS.items():
        name = f'{place_name}_Adult'
        if not scene(banc_path(name)).get('IsEnableRide'):
            continue
        static_path, dynamic_path = [scene_path(name, layer) for layer in ('Static', 'Dynamic')]
        static, dynamic = scene(static_path), scene(dynamic_path)
        used, srts = identity((static, dynamic))
        sources = [actor for doc in (static, dynamic) for actor in doc['Actors'] if actor['Gyaml'] in names]
        surfaces = []
        for actor in sources:
            water = actor['Gyaml']
            if water not in fields:
                pack = api.zstool.Sarc(raw(f'Pack/Actor/{water}.pack.zs'))
                fields[water] = pack.read(f'Phive/ModelHeightField/{water}.bphhf')
            placements = []
            for cell, position, rotation, scale in water_boxes(actor, fields[water], api):
                tile = '_'.join(map(str, cell))
                entry = place(dynamic, BLOCKER, f'{name}/HorseWater/{actor["Hash"]}/{tile}',
                              position, rotation, scale, used, srts, api)
                placement = dynamic['Actors'][-1]
                # Mirror the stock horse airwalls in this dynamic layer.
                del placement['Bakeable']
                if 'Presence' in actor:
                    placement['Presence'] = actor['Presence']
                placements.append(entry)
            surfaces.append({'actor': water, 'source_hash': actor['Hash'], 'areas': placements})
        if surfaces:
            maps[dynamic_path] = api.byml.dumps(dynamic)
            report[name] = surfaces
    return report
