"""Two-sided slab end panels and a low skirt beneath the projecting house."""
import copy
import math
import zlib

import game_formats as fmt
import windmill_elevator

byml, zsmod, zstool = fmt.byml, fmt.zsmod, fmt.zstool


def add(config, row_north, target, tables, resource, raw, used, api):
    name, back_name = api.PREFIX + 'EndClosure', api.PREFIX + 'EndClosureBack'
    source = config['source_actor']
    source_raw, flag_raw = raw(f'Pack/Actor/{source}.pack.zs'), raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    src, flag = zstool.Sarc(source_raw), zstool.Sarc(flag_raw)
    info = next(x for x in tables[fmt.ACTORINFO] if x['__RowId'] == source)
    lo, hi = [info['ModelAabbMin'][k] for k in 'XYZ'], [info['ModelAabbMax'][k] for k in 'XYZ']
    width, height, thickness = hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1]
    output = {}
    for actor_name, physical in [(name, True), (back_name, False)]:
        if physical:
            pack, files, originals = windmill_elevator.landing_pack(actor_name, source, source_raw, flag_raw, api, {'min': lo, 'max': hi})
        else:
            pack, files, originals = api.make_pack(actor_name, source, source_raw, flag_raw, None)
        output[f'Pack/Actor/{actor_name}.pack.zs'] = pack
        for new, old in originals.items():
            archive = src if old in src.names() else flag
            resource.need(new, max(len(files[new]) + 8192, resource.get(old) + len(files[new]) - len(archive.read(old)) + 8192))
        for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO):
            row = copy.deepcopy(next(x for x in tables[path] if x['__RowId'] == source))
            row['__RowId'] = actor_name
            if path == fmt.ACTORINFO:
                for key in list(row):
                    if key.startswith('ASInfo') or key in ('AnimationResources', 'SLinkUserName', 'ELinkUserName', 'PreActorRenderInfoHeapSize'):
                        row.pop(key)
                for key in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
                    row[key] = False
                row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(max(row['InstanceHeapSize'], 26912) + 65536)
            else:
                row['IsBakeCaster'] = False
                if physical:
                    row['MainRigidBodyLayer'] = 'GroundObject'
                else:
                    row.pop('MainRigidBodyLayer', None)
            tables[path].append(row)
    placements = []

    def place(role, pos, rot, scale, physical):
        pos, rot, scale = [list(map(float, values)) for values in (pos, rot, scale)]
        actor_name = name if physical else back_name
        label = actor_name + f'_{role}_{len(placements)}'
        h = windmill_elevator.fresh_id(label, used)
        target['Actors'].append({'Gyaml': actor_name, 'Hash': h, 'Bakeable': False,
                                 'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(label.encode())),
                                 'Translate': pos, 'Rotate': rot, 'Scale': scale})
        placements.append({'role': role, 'hash': int(h), 'position': pos, 'rotation': rot,
                           'scale': scale, 'physical': physical})

    north, west, ground = row_north + config['north_offset_from_row_bound'], config['west_x'], config['ground_y']
    gap = config['back_face_gap_m']
    for col, top in enumerate(config['column_top_y']):
        y = ground
        while y < top - 1e-6:
            segment = min(height, top - y)
            x = west + width * (col + 1)
            place('NorthEnd', [x, y, north], [-math.pi / 2, 0, 0], [1, 1, segment / height], True)
            place('NorthEndBack', [x, y + segment, north + thickness + gap], [math.pi / 2, 0, 0], [1, 1, segment / height], False)
            y += segment
    # Stop before the northern door/porch approach. Local X becomes vertical;
    # local Z tiles the facade, and the front normal faces west.
    for col in range(config['skirt_columns']):
        y = ground
        while y < config['skirt_top_y'] - 1e-6:
            segment = min(width, config['skirt_top_y'] - y)
            z = north + height * col
            place('FrontSkirt', [west, y + segment, z], [0, 0, math.pi / 2], [segment / width, 1, 1], True)
            place('FrontSkirtBack', [west + thickness + gap, y, z], [0, 0, -math.pi / 2], [segment / width, 1, 1], False)
            y += segment
    return output, {'actor': name, 'back_actor': back_name, 'source_actor': source,
                    'north_z': north, 'west_x': west, 'ground_y': ground,
                    'column_top_y': config['column_top_y'], 'skirt_end_z': north + height * config['skirt_columns'],
                    'local_collision_min': lo, 'local_collision_max': hi, 'placements': placements,
                    'status': 'Screenshot-guided slab end cap and low facade skirt, inset 1.25 m after feedback. Fronts have thin collision; reverse faces are visual only. Check roof/rock seams and doorway clearance in game.'}
