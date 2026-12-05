"""Stone decks/landings and a fitted layout for two shed-roof stair flights."""
import copy
import math
import zlib

import game_formats as fmt
import windmill_elevator

byml, zsmod, zstool = fmt.byml, fmt.zsmod, fmt.zstool


def add(config, parts, target, tables, resource, raw, used, api):
    name, source = api.PREFIX + 'HouseSteps', config['source_actor']
    door = next(p for p in parts if p['id'] == config['door_part'])
    x, upper, z = door['position']
    ground = config['ground_y']
    assert upper > ground and config['steps'] > 0
    info = next(x for x in tables[fmt.ACTORINFO] if x['__RowId'] == source)
    lo, hi = [info['ModelAabbMin'][k] for k in 'XYZ'], [info['ModelAabbMax'][k] for k in 'XYZ']
    width, depth = hi[0] - lo[0], hi[2] - lo[2]
    source_raw, flag_raw = raw(f'Pack/Actor/{source}.pack.zs'), raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    pack, files, originals = windmill_elevator.landing_pack(name, source, source_raw, flag_raw, api,
                                                          {'min': lo, 'max': hi})
    src, flag = zstool.Sarc(source_raw), zstool.Sarc(flag_raw)
    for new, old in originals.items():
        archive = src if old in src.names() else flag
        resource.need(new, max(len(files[new]) + 8192,
                               resource.get(old) + len(files[new]) - len(archive.read(old)) + 8192))
    back = x + config['landing_back_offset_from_door_x']
    front = back - width * config['landing_columns']
    start_z = z + config['landing_start_offset_from_door_z']
    placements = []

    def place(role, index, position, scale=None, rotation=None):
        label = name + f'_{role}_{index}'
        h = windmill_elevator.fresh_id(label, used)
        actor = {'Gyaml': name, 'Hash': h, 'Bakeable': False, 'Phive': {'Placement': {'ID': h}},
                 'SRTHash': byml.U32(zlib.crc32(label.encode())), 'Translate': position}
        if scale is not None:
            actor['Scale'] = scale
        if rotation is not None:
            actor['Rotate'] = rotation
        target['Actors'].append(actor)
        placements.append({'role': role, 'hash': int(h), 'position': position,
                           'scale': scale or [1.0, 1.0, 1.0], 'rotation': rotation or [0.0, 0.0, 0.0]})

    for col in range(config['landing_columns']):
        for row in range(config['landing_rows']):
            place('Landing', col * config['landing_rows'] + row,
                  [front + width * (col + 1), upper, start_z + depth * row])
    middle = config['intermediate_y']
    lower_count = config['lower_flight_steps']
    assert 0 < lower_count < config['steps'] and ground < middle < upper
    total_run = config['tread_depth'] * config['steps'] + config['intermediate_landing_depth']
    foot_x = front - total_run
    treads = []
    cursor, previous_top = foot_x, ground
    tread_z = z + config['stair_center_offset_from_door_z'] - config['stair_width'] / 2
    intermediate = None
    for step in range(config['steps']):
        if step == lower_count:
            end = cursor + config['intermediate_landing_depth']
            intermediate = {'x_span': [cursor, end], 'z_span': [tread_z, tread_z + config['stair_width']], 'top_y': middle}
            place('IntermediateLanding', 0, [end, middle, tread_z],
                  [config['intermediate_landing_depth'] / width, 1., config['stair_width'] / depth])
            cursor = end
        lower = step < lower_count
        top = (ground + (middle - ground) * (step + 1) / lower_count if lower else
               middle + (upper - middle) * (step - lower_count + 1) / (config['steps'] - lower_count))
        end = cursor + config['tread_depth']
        treads.append({'x_span': [cursor, end],
                       'z_span': [tread_z, tread_z + config['stair_width']],
                       'start_y': previous_top, 'top_y': top,
                       'pitch_degrees': config['roof_pitch_degrees'][0 if lower else 1],
                       'vertical_scale': config['roof_vertical_scale']})
        cursor, previous_top = end, top
    # Rotate the same slab upright into a narrow support. Local +Z points down;
    # the top stays at deck height and the bottom reaches the nominal ground.
    for side, leg_x in enumerate([front + .15, back - .15]):
        for index, row in enumerate(config['support_rows']):
            leg_z = start_z + depth * (row + .5)
            place('Support', side * len(config['support_rows']) + index,
                  [leg_x + config['support_width'] / 2, upper, leg_z + (hi[1] - lo[1]) / 2],
                  [config['support_width'] / width, 1.0, (upper - ground) / depth], [math.pi / 2, 0.0, 0.0])
    for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO):
        rows = tables[path]
        assert not any(r['__RowId'] == name for r in rows)
        row = copy.deepcopy(next(r for r in rows if r['__RowId'] == source))
        row['__RowId'] = name
        if path == fmt.ACTORINFO:
            for key in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
                row[key] = False
            row.pop('PreActorRenderInfoHeapSize', None)
            # These simple repeated tiles need a small runtime-body allowance.
            row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(max(row['InstanceHeapSize'], 26912) + 65536)
        else:
            row.update({'IsBakeCaster': False, 'MainRigidBodyLayer': 'GroundObject'})
        rows.append(row)
    stair_foot = [foot_x, ground, z + config['stair_center_offset_from_door_z']]
    assert not config['log_support']['enabled'], 'The worksite donor was identified as a toolbox, not logs'
    support_report = {'enabled': False, 'status': 'Removed after in-game identification as a toolbox/worksite object rather than the intended logs'}
    return {f'Pack/Actor/{name}.pack.zs': pack}, {
        'actor': name, 'source_actor': source, 'door_part': config['door_part'],
        'ground_y': ground, 'landing_y': upper, 'intermediate_landing': intermediate,
        'total_run': total_run, 'tread_depth': config['tread_depth'],
        'landing_x_span': [front, back], 'landing_z_span': [start_z, start_z + depth * config['landing_rows']],
        'local_collision_min': lo, 'local_collision_max': hi, 'placements': placements, 'treads': treads,
        'stair_foot': stair_foot, 'stair_width': config['stair_width'], 'log_support': support_report,
        'status': 'Supported stone upper deck and flat intermediate stone landing, connected by two flights of deep inclined shed roofs emitted by scene_experiments. Toolbox clone removed. Terrain/roof seams require an in-game test'}
