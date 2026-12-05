#!/usr/bin/env python3
"""Move the market house row and its matching props behind Kakariko's windmill."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import zlib

MOD = Path(__file__).resolve().parents[1]
REPO = MOD.parents[1]
sys.path.insert(0, str(MOD.parent / 'LakeHyliaHousing/tools'))
import game_formats as fmt
import windmill_elevator
import house_steps
import end_closure
import scene_experiments
import market_groups
import character_dialogue
import character_talk
import carpenter_construction
import adult_world
import static_props
byml, zsmod, zstool = fmt.byml, fmt.zsmod, fmt.zstool
PREFIX = 'MarketRowWindmill_'
TARGET = fmt.DYNAMIC
MARKET = 'Banc/Market/Market_Child_{}.bcett.byml.zs'
LIGHT_SCENE = 'System/GameGraphics/LocationalLightScenePlacement/{}.game__gfx__LocationalLightScenePlacement.bgyml'
LIGHTS = LIGHT_SCENE.format('KakarikoVillage_Child')
POINT = f'System/GameGraphics/LocationalLightPointSetting/{PREFIX}Porch.game__gfx__LocationalLightPointSetting.bgyml'
ROOM_POINT = f'System/GameGraphics/LocationalLightPointSetting/{PREFIX}InteriorFill.game__gfx__LocationalLightPointSetting.bgyml'
PILLAR_POINT = f'System/GameGraphics/LocationalLightPointSetting/{PREFIX}PillarFill.game__gfx__LocationalLightPointSetting.bgyml'
BACKDROP_POINT = f'System/GameGraphics/LocationalLightPointSetting/{PREFIX}BackdropFill.game__gfx__LocationalLightPointSetting.bgyml'
FILL = f'System/GameGraphics/LocationalLightSpotSetting/{PREFIX}ExteriorFill.game__gfx__LocationalLightSpotSetting.bgyml'


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def euler_matrix(angles):
    x, y, z = angles
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return [[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx]]


def matrix_euler(m):
    y = math.asin(max(-1.0, min(1.0, -m[2][0])))
    if abs(math.cos(y)) > 1e-6:
        return [math.atan2(m[2][1], m[2][2]), y, math.atan2(m[1][0], m[0][0])]
    return [math.atan2(-m[1][2], m[1][1]), y, 0.0]


def transformed(source, anchor, target, yaw, pose=0):
    turn = euler_matrix([0.0, yaw, 0.0])
    offset = [a - b for a, b in zip(source.get('Translate', [0, 0, 0]), anchor)]
    position = [target[i] + sum(turn[i][j] * offset[j] for j in range(3)) for i in range(3)]
    rotation = matmul(matmul(turn, euler_matrix(source.get('Rotate', [0, 0, 0]))), euler_matrix([0, pose, 0]))
    return position, matrix_euler(rotation)


def local_offset(position, rotation, offset):
    matrix = euler_matrix(rotation)
    return [position[i] + sum(matrix[i][j] * offset[j] for j in range(3)) for i in range(3)]


def light_angles(position, target):
    # Native scene lights use longitude 0 toward -Z, -90 toward +X,
    # and negative latitude downward (e.g. Kakariko's windmill door light).
    dx, dy, dz = [b - a for a, b in zip(position, target)]
    distance = math.sqrt(dx * dx + dy * dy + dz * dz)
    if not math.isfinite(distance) or distance == 0:
        raise ValueError('A light needs a finite target distinct from its position')
    return math.degrees(math.asin(dy / distance)), math.degrees(math.atan2(-dx, -dz))


def paths(name):
    return {
        'actor': f'Actor/{name}.engine__actor__ActorParam.bgyml',
        'model': f'Component/ModelInfo/{name}.engine__component__ModelInfo.bgyml',
        'physics': f'Component/Physics/{name}.engine__component__PhysicsParam.bgyml',
        'controller': f'Phive/ControllerSetParam/{name}.phive__ControllerSetParam.bgyml',
        'body_controller': f'Phive/RigidBodyControllerEntityParam/{name}_Body.phive__RigidBodyControllerEntityParam.bgyml',
        'body': f'Phive/RigidBodyEntityParam/{name}_Physical.phive__RigidBodyEntityParam.bgyml',
        'shape': f'Phive/ShapeParam/{name}__Physical.phive__ShapeParam.bgyml',
        'sensor_controller': f'Phive/RigidBodyControllerSensorParam/{name}_Indoor.phive__RigidBodyControllerSensorParam.bgyml',
        'sensor': f'Phive/RigidBodySensorParam/{name}_Indoor.phive__RigidBodySensorParam.bgyml',
        'indoor_shape': f'Phive/ShapeParam/{name}__Indoor.phive__ShapeParam.bgyml',
    }


def make_pack(name, source_name, source, flag, shape_name, indoor=False, *, body_layer='GroundObject',
              body_hit_mask=None):
    src = zstool.Sarc(source)
    flg = zstool.Sarc(flag)
    p, f = paths(name), paths(fmt.FLAG)
    source_actor_path = fmt.actor_path(source_name)
    donor = byml.loads(src.read(source_actor_path))
    while 'ModelInfoRef' not in donor.get('Components', {}) and '$parent' in donor:
        parent = donor['$parent'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        donor = byml.loads(src.read(parent))
    model_path = donor['Components']['ModelInfoRef'].removeprefix('?')
    # A standalone simple actor avoids importing doors' quest/warp logic,
    # bed events, or source-map pre-actor settings through their parents.
    actor = {'Components': {
        'ActorLogicNodeRef': 'Work/Logic/NodeDefinition/Node/ActorLogicSimpleActor.aidefn',
        'SystemSetting': '?ActorSystem/ActorSystemSetting/GameActorDefault.engine__actor__ActorSystemSetting.bgyml',
        'LODRef': '?Component/LODParam/Default.engine__component__LODParam.bgyml',
        'PreActorSettingRef': '?ActorSystem/PreActorSetting/ActorOnly.game__actor__PreActorSetting.bgyml',
        'ModelInfoRef': '?' + p['model'],
    }}
    files = {p['model']: src.read(model_path)}
    old_paths = {p['model']: model_path, p['actor']: source_actor_path}
    if shape_name:
        actor['Components']['PhysicsRef'] = '?' + p['physics']
        physics = byml.loads(flg.read(f['physics']))
        physics['ControllerSetPath'] = fmt.work(p['controller'])
        controller = byml.loads(flg.read(f['controller']))
        for key, role in [('ControllerEntityNamePathAry', 'body_controller'),
                          ('RigidBodyEntityNamePathAry', 'body'), ('ShapeNamePathAry', 'shape')]:
            assert len(controller[key]) == 1
            controller[key][0]['FilePath'] = fmt.work(p[role])
        if indoor:
            # The previous builder discarded the room's InDoor sensor along
            # with its baked-body controller. Keep the runtime body, and attach
            # the original sensor/volume under private resource paths. Do not
            # import the separate Airwall mesh (it can block the open doorway).
            source_controller = byml.loads(src.read(f'Phive/ControllerSetParam/{source_name}.phive__ControllerSetParam.bgyml'))
            for key, role in [('ControllerSensorNamePathAry', 'sensor_controller'),
                              ('RigidBodySensorNamePathAry', 'sensor'),
                              ('ShapeNamePathAry', 'indoor_shape')]:
                original = next(x for x in source_controller[key] if x['Name'].lower() == 'indoor')
                old = original['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
                files[p[role]] = src.read(old)
                old_paths[p[role]] = old
                entry = copy.deepcopy(original)
                entry['FilePath'] = fmt.work(p[role])
                if key == 'ShapeNamePathAry':
                    controller[key].append(entry)
                else:
                    controller[key] = [entry]
        files[p['physics']] = byml.dumps(physics)
        files[p['controller']] = byml.dumps(controller)
        files[p['body_controller']] = flg.read(f['body_controller'])
        files[p['body']] = flg.read(f['body'])
        if body_layer != 'GroundObject' or body_hit_mask:
            body = byml.loads(files[p['body']])
            body['LayerEntity'] = body_layer
            if body_hit_mask:
                body['EnableLayerHitMask'] = body_hit_mask
            files[p['body']] = byml.dumps(body)
        source_shape = f'Phive/ShapeParam/{shape_name}.phive__ShapeParam.bgyml'
        # Keep the native mesh/primitive bytes, at their original model-local
        # coordinates. No invented mesh-translation fields or giant solid boxes.
        files[p['shape']] = src.read(source_shape)
        old_paths[p['shape']] = source_shape
        for role in ('physics', 'controller', 'body_controller', 'body'):
            old_paths[p[role]] = f[role]
    files[p['actor']] = byml.dumps(actor)
    return zsmod.sarc_pack(files), files, old_paths


def additions(config, market, kaka, info, entrance, yaw):
    """Return source models with explicit target transforms for lamps/ladder."""
    lighting = config['porch_lights']
    lamp = kaka[lighting['source_lamp_hash']]
    anchor = market[config['source_anchor_hash']]['Translate']
    plaza_y = config['scene_experiments']['drawbridge']['floor_y']
    dressing = config['scene_experiments']['carpentry']['stair_dressing']
    entries = []
    for door_id in lighting['door_parts']:
        spot = lighting['landing_fixtures'].get(door_id)
        if spot:
            y = plaza_y
            if 'barrel_index' in spot:
                center = dressing['barrel_centers_xz'][spot['barrel_index']]
                barrel = info['Land_LonLon_FieldProp_A_10']
                y += barrel['ModelAabbMax']['Y'] - barrel['ModelAabbMin']['Y']
            else:
                center = [a + b for a, b in zip(dressing['bottle_table_center_xz'], spot['bench_offset_xz'], strict=True)]
            rot = [0., 0., 0.]
            pos = static_props.fit(info[lamp['Gyaml']], center, y, rot, [1., 1., 1.], sys.modules[__name__])
        else:
            door_part = next(p for p in config['parts'] if p['id'] == door_id)
            door = market[door_part['hash']]
            pos, rot = transformed(door, anchor, entrance, yaw)
            pos = local_offset(pos, rot, lighting['fixture_offset_local'])
        entries.append(({'id': door_id + 'Lamp', 'shape': None,
                         'target_position': pos, 'target_rotation': rot}, lamp))

    return entries


def add_lights(load, config, parts, fill_config, entrance, facade_config):
    """Append actual emitters to the scene manager, independently of fixtures."""
    scene = load(LIGHTS)
    setting = copy.deepcopy(load(config['point_setting_source']))
    setting.update({'Name': PREFIX + 'Porch', 'ColorTemperature': config['color_temperature'],
                    'IsUseColorTemperature': True, 'Intensity': config['intensity']})
    template = load(LIGHT_SCENE.format(config['point_template_scene']))['GroupSetting'][config['point_template_group']]['PlacementSetting'][config['point_template_name']]
    emitters = scene['GroupSetting']['DoorLight']['PlacementSetting']
    hashes = {int(v['RandomHash']) for g in scene['GroupSetting'].values()
              for v in g.get('PlacementSetting', {}).values()}
    report = []
    for door_id in config['door_parts']:
        part = next(p for p in parts if p['id'] == door_id + 'Lamp')
        name = part['target_actor']
        assert name not in emitters
        light = copy.deepcopy(template)
        pos = local_offset(part['position'], part['rotation_radians'], config['emitter_offset_local'])
        light['Position'] = fmt.f3(pos)
        light['PointLightSetting'] = fmt.work(POINT)
        light['RandomHash'] = byml.U32(zlib.crc32(name.encode()))
        assert light['RandomHash'] not in hashes
        hashes.add(light['RandomHash'])
        emitters[name] = light
        report.append({'name': name, 'position': pos, 'point_setting': POINT,
                       'template_scene': config['point_template_scene'],
                       'template_name': config['point_template_name']})
    facade_report = []
    for level, dy in enumerate(facade_config['height_offsets_from_entrance']):
        for column, dz in enumerate(facade_config['z_offsets_from_entrance']):
            name = PREFIX + f'Facade_{level}_{column}'
            assert name not in emitters
            light = copy.deepcopy(template)
            pos = [entrance[0] + facade_config['x_offset_from_entrance'], entrance[1] + dy, entrance[2] + dz]
            if column in facade_config['protruding_columns']:
                pos[0] = entrance[0] + facade_config['protruding_x_offset_from_entrance']
            light['Position'] = fmt.f3(pos)
            light['PointLightSetting'] = fmt.work(POINT)
            light['RandomHash'] = byml.U32(zlib.crc32(name.encode()))
            assert light['RandomHash'] not in hashes
            hashes.add(light['RandomHash'])
            emitters[name] = light
            facade_report.append({'name': name, 'position': pos, 'point_setting': POINT})
    for column in facade_config['protruding_columns']:
        name = PREFIX + f'Facade_Gable_{column}'
        light = copy.deepcopy(template)
        pos = [entrance[0] + facade_config['protruding_x_offset_from_entrance'],
               entrance[1] + facade_config['protruding_upper_height_offset'],
               entrance[2] + facade_config['z_offsets_from_entrance'][column]]
        light['Position'] = fmt.f3(pos)
        light['PointLightSetting'] = fmt.work(POINT)
        light['RandomHash'] = byml.U32(zlib.crc32(name.encode()))
        assert name not in emitters and light['RandomHash'] not in hashes
        hashes.add(light['RandomHash'])
        emitters[name] = light
        facade_report.append({'name': name, 'position': pos, 'point_setting': POINT})
    output = {LIGHTS: byml.dumps(scene), POINT: byml.dumps(setting)}
    if not fill_config['enabled']:
        return output, report, {'enabled': False, 'lights': [],
                                'status': 'Disabled after in-game feedback reported no visible improvement; repeated working porch point lights provide facade lighting'}, facade_report
    fill_setting = copy.deepcopy(load(fill_config['setting_source']))
    fill_setting.update(fill_config['settings'])
    fill_setting['Name'] = PREFIX + 'ExteriorFill'
    fill_template = load(LIGHT_SCENE.format(fill_config['template_scene']))['GroupSetting'][fill_config['template_group']]['PlacementSetting'][fill_config['template_name']]
    assert fill_template['SpotLightSetting'] == fmt.work(fill_config['setting_source'])
    fill_report = []
    for item in fill_config['lights']:
        name = PREFIX + 'ExteriorFill_' + item['id']
        assert name not in emitters
        pos = [a + b for a, b in zip(entrance, item['offset_from_entrance'])]
        target = [a + b for a, b in zip(entrance, item['aim_offset_from_entrance'])]
        light = copy.deepcopy(fill_template)
        light['Position'] = fmt.f3(pos)
        light['Latitude'], light['Longitude'] = light_angles(pos, target)
        light['SpotLightSetting'] = fmt.work(FILL)
        light['RandomHash'] = byml.U32(zlib.crc32(name.encode()))
        assert light['RandomHash'] not in hashes
        hashes.add(light['RandomHash'])
        emitters[name] = light
        fill_report.append({'name': name, 'position': pos, 'target': target,
                            'latitude': light['Latitude'], 'longitude': light['Longitude'],
                            'setting': FILL})
    return {LIGHTS: byml.dumps(scene), POINT: byml.dumps(setting), FILL: byml.dumps(fill_setting)}, report, {
        'enabled': True,
        'source_setting': fill_config['setting_source'], 'settings': fill_setting, 'lights': fill_report,
        'gate_torch_reference': fill_config['gate_torch_reference'],
        'status': 'Experimental localized fill: broad native spot-light settings, not a verified ambient/GI fix; brightness and falloff need an in-game check'}, facade_report


def add_point_lights(output, config, positions, load, *, group, point_setting):
    """Place lights with the same native template and a private setting."""
    scene = byml.loads(output[LIGHTS])
    emitters = scene['GroupSetting']['DoorLight']['PlacementSetting']
    template = load(LIGHT_SCENE.format(config['point_template_scene']))['GroupSetting'][config['point_template_group']]['PlacementSetting'][config['point_template_name']]
    hashes = {int(v['RandomHash']) for g in scene['GroupSetting'].values() for v in g.get('PlacementSetting', {}).values()}
    report = []
    for item in positions:
        name = f"{PREFIX}{group}_{item['id']}"
        light = copy.deepcopy(template)
        setting = item.get('point_setting', point_setting)
        light.update({'Position': fmt.f3(item['position']), 'PointLightSetting': fmt.work(setting),
                      'RandomHash': byml.U32(zlib.crc32(name.encode()))})
        assert name not in emitters and light['RandomHash'] not in hashes
        hashes.add(light['RandomHash'])
        emitters[name] = light
        report.append({'name': name, 'position': item['position'], 'point_setting': setting})
    output[LIGHTS] = byml.dumps(scene)
    return report


def add_interior_lights(output, porch, config, room, load):
    setting = copy.deepcopy(load(porch['point_setting_source']))
    setting.update({'Name': PREFIX + 'InteriorFill', 'IsUseColorTemperature': True,
                    'ColorTemperature': config['color_temperature'], 'Intensity': config['intensity'],
                    'SourceRadius': config['source_radius_m']})
    output[ROOM_POINT] = byml.dumps(setting)
    positions = [{'id': name, 'position': local_offset(room['position'], room['rotation_radians'], offset)}
                 for name, offset in config['positions_local'].items()]
    return add_point_lights(output, porch, positions, load, group='InteriorFill', point_setting=ROOM_POINT)


def add_gate_torches(config, landing, target, tables, resource, raw, used):
    """Copy the complete native burning actor, including its flame/chemical setup."""
    if not config['enabled']:
        return {}, {'enabled': False, 'placements': [], 'status': 'Visible torch models disabled for a light-source-only facade test'}
    stock = byml.loads(raw(TARGET))['Actors']
    sources = [next(a for a in stock if int(a['Hash']) == h) for h in config['source_hashes']]
    source_name = sources[0]['Gyaml']
    assert source_name == 'Land_Kakariko_Bonfire_A_01' and all(a['Gyaml'] == source_name for a in sources)
    name = PREFIX + 'GateTorch'
    source_pack = zstool.Sarc(raw(f'Pack/Actor/{source_name}.pack.zs'))
    files = {p: source_pack.read(p) for p in source_pack.names()}
    old_actor, new_actor = fmt.actor_path(source_name), fmt.actor_path(name)
    files[new_actor] = files.pop(old_actor)
    resource.need(new_actor, max(len(files[new_actor]) + 8192, resource.get(old_actor) + 8192))
    for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO):
        rows = tables[path]
        assert not any(x['__RowId'] == name for x in rows)
        row = copy.deepcopy(next(x for x in rows if x['__RowId'] == source_name))
        row['__RowId'] = name
        if path == fmt.ACTORINFO:
            for flag in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
                row[flag] = False
            row.pop('PreActorRenderInfoHeapSize', None)
            row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(row['InstanceHeapSize'] + 2 * 1024 * 1024)
        else:
            row['IsBakeCaster'] = False
        rows.append(row)
    placed = []
    assert len(config['placements']) == len(sources)
    for item, source in zip(config['placements'], sources):
        label = name + '_' + item['id']
        h = windmill_elevator.fresh_id(label, used)
        position = landing['torch_positions'][item['landing_pad']]
        actor = copy.deepcopy(source)
        actor.update({'Gyaml': name, 'Hash': h, 'Bakeable': False, 'Translate': position,
                      'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(label.encode()))})
        # The source has no quest links or presence conditions. Preserve its
        # rotation and the complete inherited BurnControlActor setup.
        assert not any(k in actor for k in ('Links', 'Presence', 'Dynamic'))
        target['Actors'].append(actor)
        placed.append({'id': item['id'], 'source_hash': int(source['Hash']), 'hash': int(h),
                       'position': position, 'rotation_radians': actor.get('Rotate', [0, 0, 0])})
    return {f'Pack/Actor/{name}.pack.zs': zsmod.sarc_pack(files)}, {
        'enabled': True,
        'actor': name, 'source_actor': source_name, 'placements': placed,
        'effect_user': 'Land_Deku_Candle_A_01',
        'status': 'Native visible gate torches with original burn logic, chemistry, effects and sound; appearance, terrain contact and illumination require an in-game test'}


def add_square_samples(samples, parts, static, target, actor_info, used_hashes):
    """Add independent scene instances of the three existing actor types."""
    anchors = {a['Hash']: a for scene in (static, target) for a in scene['Actors']}
    models = {row['__RowId']: row for row in actor_info}
    row_parts = {part['id']: part for part in parts}
    placements = []
    for sample in samples:
        if not sample['enabled']:
            continue
        asset = sample['asset']
        actor = PREFIX + asset
        label = PREFIX + 'SquareSample_' + asset
        anchor = anchors[sample['ground_anchor_hash']]
        rotation = [0., math.radians(sample['yaw_degrees']), 0.]
        scale = [1., 1., 1.]
        model = models[actor]
        bounds = market_groups.bounds(model, rotation, scale, [0., 0., 0.], sys.modules[__name__])
        alignment = sample['align']
        if alignment == 'entrance':
            # Preserve the existing room-to-threshold height difference.
            relative_y = row_parts['MiddleDoor']['position'][1] - row_parts['Interior']['position'][1]
        else:
            relative_y = bounds[{'bottom': 'min', 'top': 'max'}[alignment]][1]
        height = anchor['Translate'][1] + sample['height_above_anchor']
        x, z = sample['center_xz']
        position = [x - (bounds['min'][0] + bounds['max'][0]) / 2,
                    height - relative_y,
                    z - (bounds['min'][2] + bounds['max'][2]) / 2]
        placement_hash = windmill_elevator.fresh_id(label, used_hashes)
        target['Actors'].append({
            'Gyaml': actor, 'Name': label, 'Hash': placement_hash, 'Bakeable': False,
            'Phive': {'Placement': {'ID': placement_hash}},
            'SRTHash': byml.U32(zlib.crc32(label.encode())),
            'Translate': position, 'Rotate': rotation, 'Scale': scale,
        })
        placements.append({
            'actor': actor, 'name': label, 'hash': int(placement_hash),
            'position': position, 'rotation': rotation, 'scale': scale,
            'ground_anchor': {'hash': int(anchor['Hash']), 'position': anchor['Translate']},
            'alignment': sample['align'], 'aligned_y': height,
            'world_bounds': market_groups.bounds(model, rotation, scale, position, sys.modules[__name__]),
        })
    return placements


def write_romfs(out, output, dictionaries):
    for path, data in output.items():
        dest = out / 'romfs' / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        if path.startswith('Pack/'):
            did = 4
        elif path.endswith('.bcett.byml.zs'):
            did = 3
        elif path.startswith(('AS/', 'Mals/', 'Event/EventFlow/', 'Banc/BancBasedResource/')):
            did = 1
        else:
            did = 0
        dest.write_bytes(zsmod.zs(data, did, dictionaries) if path.endswith('.zs') else data)


def build(romfs, out, *, trim_adult_stone=False):
    romfs, out = Path(romfs), Path(out)
    if out.exists() and any(out.iterdir()):
        raise ValueError('Use a new or empty output directory')
    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    raw_cache = {}

    def raw(path):
        if path not in raw_cache:
            raw_cache[path] = zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0]
        return raw_cache[path]

    def load(path):
        return byml.loads(raw(path))

    config = json.loads((MOD / 'row.json').read_text())
    source_actors = {int(a['Hash']): a for part in ('Static', 'Dynamic') for a in load(MARKET.format(part))['Actors']}
    anchor = source_actors[config['source_anchor_hash']]['Translate']
    target = load(TARGET)
    static = load(fmt.STATIC)
    used_hashes = {int(a['Hash']) for path in (fmt.STATIC, fmt.DYNAMIC) for a in load(path)['Actors']}
    tables = {p: load(p) for p in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    base_info = {r['__RowId']: r for r in tables[fmt.ACTORINFO]}
    base_game = {r['__RowId']: r for r in tables[fmt.GAMEACTORINFO]}
    # Move only the upper wall's existing placement, retaining its identity and
    # other settings. This does not itself edit the scene's baked compound.
    wall = next(a for a in static['Actors'] if int(a['Hash']) == config['wall_shift']['hash'])
    old_wall_pos = list(wall['Translate'])
    upper_shift = config['upper_complex_shift_world']
    wall_delta = [a + b for a, b in zip(config['wall_shift']['delta'], upper_shift)]
    wall['Translate'] = [a + b for a, b in zip(old_wall_pos, wall_delta)]
    hidden = config['hidden_rock_cluster']
    rock = next(a for a in static['Actors'] if int(a['Hash']) == hidden['hash'])
    assert rock['Gyaml'] == hidden['actor']
    assert not any(str(hidden['hash']) in str(value) for key, value in static.items() if key != 'Actors')
    if hidden['hidden']:
        static['Actors'].remove(rock)
    wall_info = base_info[wall['Gyaml']]
    wall_old_span = [old_wall_pos[2] + wall_info['ModelAabbMin']['Z'],
                     old_wall_pos[2] + wall_info['ModelAabbMax']['Z']]
    wall_new_span = [wall['Translate'][2] + wall_info['ModelAabbMin']['Z'],
                     wall['Translate'][2] + wall_info['ModelAabbMax']['Z']]
    assert config['yaw_degrees'] == -90, 'This boundary alignment assumes the clockwise quarter-turn'
    row_source = source_actors[next(p['hash'] for p in config['parts'] if p['id'] == 'Row')]
    row_info = base_info[row_source['Gyaml']]
    # At -90 degrees, source +X becomes target +Z. Align bounds, not actor
    # origins: both models have asymmetric, significantly offset origins.
    row_north_from_anchor = row_source['Translate'][0] - anchor[0] + row_info['ModelAabbMin']['X']
    target_entrance = [config['target_entrance_xy'][0] + upper_shift[0], config['target_entrance_xy'][1] + upper_shift[1],
                       wall_new_span[1] - row_north_from_anchor]
    flag_raw = raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    flag_files = zstool.Sarc(flag_raw)
    resource = fmt.ResourceTable(raw(fmt.RESTBL))
    output, parts, meshes = {}, [], set()
    yaw = math.radians(config['yaw_degrees'])
    entries = [(part, source_actors[part['hash']]) for part in config['parts']]
    extra = additions(config, source_actors,
                                     {int(a['Hash']): a for a in load(fmt.STATIC)['Actors']},
                                     base_info, target_entrance, yaw)
    entries.extend(extra)
    for part, source in entries:
        source_name, name = source['Gyaml'], PREFIX + part['id']
        assert name not in base_info
        source_raw = raw(f'Pack/Actor/{source_name}.pack.zs')
        indoor = part['id'] == 'Interior' and config['interior_sensor']
        pack, inner, old_paths = make_pack(name, source_name, source_raw, flag_raw, part['shape'], indoor)
        pack_path = f'Pack/Actor/{name}.pack.zs'
        output[pack_path] = pack
        source_files = zstool.Sarc(source_raw)
        for new, old in old_paths.items():
            old_data = source_files.read(old) if old in source_files.names() else flag_files.read(old)
            need = max(len(inner[new]) + 8192, resource.get(old) + len(inner[new]) - len(old_data) + 8192)
            resource.need(new, need)
        if part['shape']:
            shape = byml.loads(inner[paths(name)['shape']])
            for mesh in shape.get('PhshMesh', []):
                dependency = mesh['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
                assert resource.get(dependency) > 0, f'Missing stock mesh allocation: {dependency}'
                meshes.add(dependency)
        if 'target_position' in part:
            pos, rot = part['target_position'], part['target_rotation']
        else:
            pos, rot = transformed(source, anchor, target_entrance, yaw,
                                   math.radians(part.get('pose_yaw_degrees', 0)))
        actor_hash = byml.U64(int.from_bytes(hashlib.sha256(name.encode()).digest()[:8], 'little') | (1 << 63))
        assert actor_hash not in used_hashes
        used_hashes.add(actor_hash)
        placed = {'Bakeable': False, 'Gyaml': name, 'Hash': actor_hash,
                  'Phive': {'Placement': {'ID': actor_hash}}, 'SRTHash': byml.U32(zlib.crc32(name.encode())),
                  'Translate': pos, 'Rotate': rot}
        if 'target_scale' in part:
            placed['Scale'] = part['target_scale']
        elif 'Scale' in source:
            placed['Scale'] = copy.deepcopy(source['Scale'])
        enabled = part.get('enabled', True)
        if enabled:
            target['Actors'].append(placed)
        row = copy.deepcopy(base_info[source_name])
        row['__RowId'], row['ClassName'] = name, 'GameActor'
        for key in list(row):
            if key.startswith('ASInfo') or key in ('AnimationResources', 'SLinkUserName', 'ELinkUserName', 'PreActorRenderInfoHeapSize'):
                row.pop(key)
        for flag in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
            row[flag] = False
        row['CalcRadius'], row['DisplayRadius'], row['LoadRadius'] = 150.0, 300.0, 400.0
        row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(max(row['InstanceHeapSize'], 26912) + 2 * 1024 * 1024)
        tables[fmt.ACTORINFO].append(row)
        game = copy.deepcopy(base_game[source_name])
        game['__RowId'], game['IsBakeCaster'] = name, False
        if part['shape']:
            game['MainRigidBodyLayer'] = 'GroundObject'
        else:
            game.pop('MainRigidBodyLayer', None)
        tables[fmt.GAMEACTORINFO].append(game)
        parts.append({'id': part['id'], 'source_actor': source_name, 'source_hash': int(source['Hash']),
                      'target_actor': name, 'position': pos, 'rotation_radians': rot,
                      'collision_shape': part['shape'], 'pose_yaw_degrees': part.get('pose_yaw_degrees', 0),
                      'enabled': enabled,
                      'scale': placed.get('Scale', [1.0, 1.0, 1.0]), 'indoor_sensor': indoor,
                      'model': byml.loads(inner[paths(name)['model']])})
    light_output, light_report, fill_report, facade_report = add_lights(load, config['porch_lights'], parts,
                                                                     config['exterior_fill'], target_entrance,
                                                                     config['facade_lights'])
    output.update(light_output)
    room = next(p for p in parts if p['id'] == 'Interior')
    interior_lights = add_interior_lights(output, config['porch_lights'], config['interior_lights'], room, load)
    steps_config = copy.deepcopy(config['house_steps'])
    steps_config['ground_y'] += upper_shift[1]
    steps_config['intermediate_y'] = config['scene_experiments']['drawbridge']['floor_y']
    steps_output, steps_report = house_steps.add(steps_config, parts, target, tables, resource,
                                                 raw, used_hashes, sys.modules[__name__])
    output.update(steps_output)
    if steps_report['log_support']['enabled']:
        meshes.add(steps_report['log_support']['mesh_dependency'])
    lift_config = copy.deepcopy(config['elevator'])
    lift_config['upper_floor_y'] += upper_shift[1]
    lift_output, lift_report = windmill_elevator.add(lift_config, static, target, tables,
                                                   resource, raw, load, used_hashes, sys.modules[__name__], steps_report)
    output.update(lift_output)
    closure_config = copy.deepcopy(config['end_closure'])
    closure_config['ground_y'] += upper_shift[1]
    closure_config['skirt_top_y'] += upper_shift[1]
    closure_config['column_top_y'] = [y + upper_shift[1] for y in closure_config['column_top_y']]
    closure_output, closure_report = end_closure.add(closure_config, wall_new_span[1], target,
                                                    tables, resource, raw, used_hashes, sys.modules[__name__])
    output.update(closure_output)
    props = {}
    for role, source, shape in (
        ('ForestLiftTable', 'Obj_ForestTemple_Elevator_A_01', 'Obj_ForestTemple_Elevator_A_01__Physical'),
        ('StairBarrel', 'Land_LonLon_FieldProp_A_10', 'Land_LonLon_FieldProp_A_10__Physical'),
        ('StairBench', 'Obj_Chair_BombBoringMarket', 'Obj_Chair_BombBoringMarket__Physical'),
        ('StairBottle', 'Item_OrnamentalBottle_Milk', None),
        ('LookoutBanner', 'Land_HyruleCastle_Courtyard_BlueFlag_A_02', None),
    ):
        prop_output, props[role] = static_props.make(PREFIX + role, source, shape, tables, resource, raw, sys.modules[__name__])
        output.update(prop_output)
        meshes.update(props[role]['native_mesh_dependencies'])
    experiment_output, adult_experiment_output, experiment_report = scene_experiments.add(
        config['scene_experiments'], target, tables, resource, raw, used_hashes, sys.modules[__name__],
        parts, steps_report, lift_report, config['shortcut_ladder'], props)
    output.update(experiment_output)
    meshes.update(experiment_report['native_mesh_dependencies'])
    pillar = config['pillar_lights']
    output[PILLAR_POINT] = byml.dumps(dict(load(config['porch_lights']['point_setting_source']),
                                          Name=PREFIX + 'PillarFill', ColorTemperature=pillar['color_temperature'],
                                          Intensity=pillar['intensity'], SourceRadius=pillar['source_radius_m']))
    detail_points = experiment_report['carpentry']['detail_light_positions']
    detail_points = [dict(point, point_setting=PILLAR_POINT) if point['id'].startswith('Pillar') else point
                     for point in detail_points]
    detail_lights = add_point_lights(output, config['porch_lights'], detail_points, load, group='Detail', point_setting=POINT)
    ladder_report = experiment_report['carpentry']['ladder']
    torch_output, torch_report = add_gate_torches(config['gate_torches'], lift_report['landing'], target,
                                                tables, resource, raw, used_hashes)
    output.update(torch_output)

    market_output, market_report = market_groups.add(config['market_inspection'], target, tables, resource,
                                                     raw, used_hashes, sys.modules[__name__])
    output.update(market_output)
    meshes.update(market_report['native_mesh_dependencies'])
    backdrop_config = config['backdrop_house']
    backdrop_output, backdrop = market_groups.add_backdrop_house(
        backdrop_config, target, tables, resource, raw, used_hashes, sys.modules[__name__])
    output.update(backdrop_output)
    meshes.update(backdrop['native_mesh_dependencies'])
    # Stock flags on the wings sit at local depths of 5.5 and 7.2 m.
    # The central signboard and flag project further toward the street.
    backdrop_light = backdrop_config['point_light']
    output[BACKDROP_POINT] = byml.dumps(dict(load(config['porch_lights']['point_setting_source']),
                                           Name=PREFIX + 'BackdropFill',
                                           ColorTemperature=backdrop_light['color_temperature'],
                                           Intensity=backdrop_light['intensity'],
                                           SourceRadius=backdrop_light['source_radius_m']))
    backdrop_points = [{'id': name, 'position': local_offset(backdrop['position'], backdrop['rotation'], offset)}
                       for name, offset in backdrop_config['front_light_offsets'].items()]
    backdrop['facade_lights'] = add_point_lights(output, config['porch_lights'], backdrop_points, load,
                                                group='Backdrop', point_setting=BACKDROP_POINT)
    square_samples = add_square_samples(config.get('square_samples', []), parts, static, target,
                                        tables[fmt.ACTORINFO], used_hashes)
    output[TARGET] = byml.dumps(target)
    output[fmt.STATIC] = byml.dumps(static)
    # Both separately selectable overlays ship identical union tables. Actor
    # packs remain in their own mod; an unused registry row spawns nothing.
    import lake_housing
    import lake_talk
    import carpenter_prototype
    lake_config = json.loads((lake_housing.MOD / 'housing.json').read_text())
    speech = {PREFIX + p['id']: p['speech_pages'] for p in config['scene_experiments']['characters'] if 'speech_pages' in p}
    message_tables = {character_talk.message_file(actor): character_talk.pages_table(pages)
                      for actor, pages in speech.items()}
    message_tables.update({character_talk.message_file(actor): character_talk.pages_table(lake_config[key]['speech_pages'])
                           for actor, key in lake_talk.SPEAKERS.items()})
    for site, carpenter in carpenter_prototype.CAMP_ACTORS.items():
        message_tables[character_talk.message_file(carpenter)] = (
            carpenter_prototype.CAMP_PAGES[site] | carpenter_prototype.CAMP_CHOICES[site])
    dialogue = character_dialogue.add(romfs, message_tables, sys.modules[__name__], resource, raw,
                                      pouch_messages=carpenter_prototype.REWARD_MESSAGES)
    output.update(dialogue)
    speakers = (*speech, character_talk.ADULT_OPERATOR, *lake_talk.SPEAKERS, *carpenter_prototype.CAMP_ACTORS.values())
    output.update(character_talk.register(speakers, resource, raw, sys.modules[__name__]))
    lake_output, lake_report = lake_housing.prepare(raw, tables, resource, sys.modules[__name__])
    construction_layout = carpenter_construction.layout(parts, lift_report, steps_report, closure_report,
                                                          experiment_report, torch_report,
                                                          [backdrop, *market_report['placements'], *square_samples])
    adult_editions = adult_world.prepare(raw, resource, sys.modules[__name__], output, lake_output,
                                         lake_report, tables, config['adult_kakariko'], adult_experiment_output,
                                         lake_config, dialogue, construction_layout, int(wall['Hash']),
                                         steps_report, closure_report, experiment_report, trim_stone=trim_adult_stone)
    for path, rows in tables.items():
        rows.sort(key=lambda r: r['__RowId'])
        assert len({r['__RowId'] for r in rows}) == len(rows)
        output[path] = byml.dumps(rows)
    for path, data in output.items():
        if path.startswith('Pack/'):
            need = len(data) + 65536
        elif path.startswith(('AS/', 'Event/EventFlow/')):
            need = len(data) + 8192
        elif path in (POINT, ROOM_POINT, PILLAR_POINT, BACKDROP_POINT, FILL):
            old = (config['exterior_fill']['setting_source'] if path == FILL
                   else config['porch_lights']['point_setting_source'])
            need = max(len(data) + 8192, resource.get(old) + len(data) - len(raw(old)) + 8192)
        elif path == LIGHTS:
            # Scene lights allocate parsed placement objects as well as BYML
            # bytes. A byte-delta-only estimate underbudgeted the facade array:
            # the reported crash is a null write immediately after this load.
            # Keep 64 KiB for parsing, above the stock comparable-scene budget.
            need = max(len(data) + 65536, resource.get(path) + len(data) - len(raw(path)) + 65536)
        else:
            need = max(len(data) + 1024, resource.get(path) + len(data) - len(raw(path)) + 1024)
        resource.need(path, need)
    output[fmt.RESTBL] = resource.dumps()
    write_romfs(out, output, dictionaries)
    report = {'status': 'Experimental: placement, native runtime mesh collision and prop appearance require in-game validation',
              'placement_basis': config['placement_basis'], 'target_entrance': target_entrance,
              'upper_complex_shift_world': upper_shift,
              'wall_shift': {'actor': wall['Gyaml'], 'hash': int(wall['Hash']),
                             'original_position': old_wall_pos, 'new_position': wall['Translate'],
                             'total_translation_world': wall_delta,
                             'original_z_span': wall_old_span, 'new_z_span': wall_new_span,
                             'overlap_with_original_span_m': max(0, min(wall_old_span[1], wall_new_span[1]) - max(wall_old_span[0], wall_new_span[0])),
                             'collision_status': 'Stock static compound unchanged; whether its wall collision follows the original placement ID needs an in-game test'},
              'yaw_degrees': config['yaw_degrees'], 'parts': parts, 'native_mesh_dependencies': sorted(meshes),
              'porch_lights': light_report, 'shortcut_ladder': ladder_report,
              'exterior_fill': fill_report,
              'elevator': lift_report,
              'gate_torches': torch_report,
              'facade_lights': facade_report,
              'detail_lights': detail_lights,
              'interior_lights': interior_lights,
              'house_steps': steps_report,
              'hidden_rock_cluster': {'actor': rock['Gyaml'], 'hash': int(rock['Hash']), 'original_placement': rock,
                                      'hidden': hidden['hidden'],
                                      'change': 'Original rock/step cluster restored unchanged for the requested layout comparison' if not hidden['hidden'] else 'Visible rock-cluster placement removed; baked static compound unchanged'},
              'end_closure': closure_report,
              'scene_experiments': experiment_report,
              'talk_dialogue': {'pages': speech, 'message_archives': sorted(dialogue)},
              'market_inspection': market_report,
              'backdrop_house': backdrop,
              'square_samples': square_samples,
              'companion_mod': {'name': 'LakeHyliaHousing',
                                'registered_actors': list(dict.fromkeys(p['actor'] for p in lake_report['placements']))
                                + [lake_report['details'][k]['actor'] for k in ('shed_walk', 'pond_terrace')]
                                + [item['actor'] for item in lake_report['details']['outdoor_dressing']],
                                'shared_files': [fmt.ACTORINFO, fmt.GAMEACTORINFO, fmt.RESTBL]},
              'artifact_investigation': {'toolbox': 'Removed the private worksite/log-support candidate after the screenshot identified its actual contents',
                                        'white_shape': 'User identified the exposed gap as previously covered by the rock/step cluster. The original cluster is restored and the physical terrace remains; no terrain mesh or static compound is edited'},
              'interior_investigation': {
                  'indoor_sensor_enabled': config['interior_sensor'],
                  'change': ('Restore original InDoor sensor controller, sensor and polytope alongside the private runtime physical body'
                             if config['interior_sensor'] else 'Indoor sensor disabled for comparison; model and physical body retained'),
                  'model_status': 'Original ModelInfo and native physical shape bytes preserved; no replacement wall geometry',
                  'wall_visibility_status': 'The square sample showed a wall under direct light. Four interior point lights now fill the installed room. Check wall visibility in game.'},
              'resource_allocations': resource.changes,
              'outputs': {p: {'uncompressed_bytes': len(v)} for p, v in output.items()}}
    (out / 'BUILD.json').write_text(json.dumps(report, indent=2) + '\n')
    count = (sum(p['enabled'] for p in parts) + 2
             + len(torch_report['placements']) + len(steps_report['placements']) + int(steps_report['log_support']['enabled'])
             + len(closure_report['placements']) + len(experiment_report['placements'])
             + len(market_report['placements']) + len(square_samples))
    print(f'Built {count} placements in {len(output)} ROMFS files at {out}')
    return {'lake_output': lake_output, 'lake_report': lake_report, 'windmill_output': output, 'windmill_report': report,
            'adult_editions': adult_editions}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    build(args.romfs, args.out)
