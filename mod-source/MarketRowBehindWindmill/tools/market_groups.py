"""Inventory market building chunks and copy the west castle-road group."""
import copy
import itertools
import math
import zlib

import game_formats as fmt
import windmill_elevator

byml, zstool = fmt.byml, fmt.zstool


def bounds(info, rotation, scale, position, api):
    matrix = api.euler_matrix(rotation)
    points = [[position[i] + sum(matrix[i][j] * c[j] * scale[j] for j in range(3)) for i in range(3)]
              for c in itertools.product(*[(info['ModelAabbMin'][k], info['ModelAabbMax'][k]) for k in 'XYZ'])]
    return {'min': [min(c[i] for c in points) for i in range(3)],
            'max': [max(c[i] for c in points) for i in range(3)]}


def add_backdrop_house(config, target, tables, resource, raw, used, api):
    name = api.PREFIX + 'BackdropHouse'
    source = config['source_actor']
    scene = api.MARKET.format('Dynamic')
    donor, = [a for a in byml.loads(raw(scene))['Actors'] if a['Hash'] == config['source_hash']]
    if donor['Gyaml'] != source:
        raise ValueError(f'Unexpected backdrop house donor {donor["Gyaml"]}')
    model = next(row for row in tables[fmt.ACTORINFO] if row['__RowId'] == source)
    turn = api.euler_matrix([0., math.radians(config['yaw_delta_degrees']), 0.])
    rotation = api.matrix_euler(api.matmul(turn, api.euler_matrix(donor['Rotate'])))
    scale = donor.get('Scale', [1., 1., 1.])
    position = api.static_props.fit(model, config['center_xz'], config['foundation_y'], rotation, scale, api)
    output, asset = api.static_props.make(name, source, source + '__Physical', tables, resource, raw, api)
    h = windmill_elevator.fresh_id(name, used)
    srt = byml.U32(zlib.crc32(name.encode()))
    if any(a.get('SRTHash') == srt for a in target['Actors']):
        raise ValueError(f'Transform ID collision for {name}')
    target['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False,
                             'Phive': {'Placement': {'ID': h}}, 'SRTHash': srt,
                             'Translate': position, 'Rotate': rotation, 'Scale': scale})
    return output, dict(asset, hash=int(h), source_scene=scene, source_hash=config['source_hash'],
                        position=position, rotation=rotation, scale=scale,
                        world_bounds=bounds(model, rotation, scale, position, api))


def add(config, target, tables, resource, raw, used, api):
    info = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    market = [(api.MARKET.format(part), a) for part in ('Static', 'Dynamic')
              for a in byml.loads(raw(api.MARKET.format(part)))['Actors']]

    def describe(name):
        scene, a = next((scene, a) for scene, a in market if a['Gyaml'] == name)
        row = info[name]
        rotation, scale = a.get('Rotate', [0., 0., 0.]), a.get('Scale', [1., 1., 1.])
        return {'actor': name, 'hash': int(a['Hash']), 'scene': scene,
                'position': a['Translate'], 'rotation': rotation, 'scale': scale,
                'model': row['FmdbName'], 'model_project': row['ModelProjectName'],
                'size_m': [row['ModelAabbMax'][k] - row['ModelAabbMin'][k] for k in 'XYZ'],
                'world_bounds': bounds(row, rotation, scale, a['Translate'], api),
                'is_far_actor': row.get('IsFarActor', False), 'native_display_radius_m': row['DisplayRadius']}

    investigation = {
        'bombchu_street_chunks': [describe(name) for name in (
            'Land_HrlCity_madamHouse', 'Land_HrlCity_House_G', 'Land_HrlCity_Shop_F')],
        'nearby_independent_houses': [describe(name) for name in (
            'Land_HrlCity_House_A', 'Land_HrlCity_House_C', 'Land_HrlCity_House_D')],
        'castle_road_chunks': [describe(name) for name in (
            'Land_HrlCity_Child_Middle_A_02', 'Land_HrlCity_Child_Middle_A_01')],
        'interpretation': 'The Bombchu shop is separate from HouseSetD and madamHouse; nearby House_A, House_C and House_D are also individually placed models. The castle-road west and east sets are separate combined models, not one actor per visible house.',
        'limits': 'Actor/model descriptors establish grouping and bounds, but not individual facade count, polygon count or texture detail. Native render mesh payloads are absent; inspect the placed west group in game.'}
    if not config['enabled']:
        return {}, dict(investigation, placements=[], native_mesh_dependencies=[])
    source_name, name = config['source_actor'], api.PREFIX + 'CastleRoadLeft'
    source_scene, source = next((scene, a) for scene, a in market if int(a['Hash']) == config['source_hash'])
    assert source['Gyaml'] == source_name
    source_raw, flag_raw = raw(f'Pack/Actor/{source_name}.pack.zs'), raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    source_pack, flag_pack = zstool.Sarc(source_raw), zstool.Sarc(flag_raw)
    pack, files, originals = api.make_pack(name, source_name, source_raw, flag_raw, source_name + '__Physical')
    for new, old in originals.items():
        archive = source_pack if old in source_pack.names() else flag_pack
        resource.need(new, max(len(files[new]) + 8192,
                               resource.get(old) + len(files[new]) - len(archive.read(old)) + 8192))
    anchor = next(a for a in byml.loads(raw(fmt.STATIC))['Actors'] if int(a['Hash']) == config['ground_anchor_hash'])
    rotation, scale = list(source.get('Rotate', [0., 0., 0.])), [1., 1., 1.]
    source_info = info[source_name]
    relative = bounds(source_info, rotation, scale, [0., 0., 0.], api)
    position = [config['target_front_max_x'] - relative['max'][0],
                anchor['Translate'][1] + config['street_height_offset'],
                config['target_center_z'] - (relative['min'][2] + relative['max'][2]) / 2]
    h = windmill_elevator.fresh_id(name, used)
    target['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False,
                             'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(name.encode())),
                             'Translate': position, 'Rotate': rotation, 'Scale': scale})
    row = copy.deepcopy(source_info)
    row.update({'__RowId': name, 'ClassName': 'GameActor', 'IsFarActor': False,
                'UsePreActorRenderer': False, 'IsNotTurnToActor': False, 'IsSinglePreActorRender': False,
                'CalcRadius': 200., 'DisplayRadius': 400., 'LoadRadius': 500.})
    row.pop('PreActorRenderInfoHeapSize', None)
    row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(row['InstanceHeapSize'] + 2 * 1024 * 1024)
    tables[fmt.ACTORINFO].append(row)
    game = copy.deepcopy(next(row for row in tables[fmt.GAMEACTORINFO] if row['__RowId'] == source_name))
    game.update({'__RowId': name, 'IsBakeCaster': False, 'MainRigidBodyLayer': 'GroundObject'})
    tables[fmt.GAMEACTORINFO].append(game)
    shape = byml.loads(files[api.paths(name)['shape']])
    meshes = [mesh['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
              for mesh in shape.get('PhshMesh', [])]
    assert meshes and all(resource.get(path) > 0 for path in meshes)
    placement = {'actor': name, 'hash': int(h), 'source_actor': source_name, 'source_hash': config['source_hash'],
                 'source_scene': source_scene, 'position': position, 'rotation': rotation, 'scale': scale,
                 'ground_anchor': {'actor': anchor['Gyaml'], 'hash': int(anchor['Hash']), 'position': anchor['Translate']},
                 'world_bounds': bounds(source_info, rotation, scale, position, api),
                 'status': 'Full native-scale west castle-road group, front edge beside central Kakariko. Native physical mesh preserved on a runtime body; model detail, house count and local overlaps require an in-game inspection.'}
    return {f'Pack/Actor/{name}.pack.zs': pack}, dict(investigation, placements=[placement], native_mesh_dependencies=meshes)
