"""Rider-triggered kinematic Shadow Temple lift and shared slab-pack helper."""
import copy
import hashlib
import math
import zlib

import game_formats as fmt
import elevator_ai

byml, zsmod, zstool = fmt.byml, fmt.zsmod, fmt.zstool
SHADOW = 'Banc/ShadowTemple/ShadowTemple_Static.bcett.byml.zs'


def fresh_id(label, used):
    value = byml.U64(int.from_bytes(hashlib.sha256(label.encode()).digest()[:8], 'little') | (1 << 63))
    if value in used:
        raise ValueError(f'Placement/rail ID collision for {label}')
    used.add(value)
    return value


def deck_height(shape):
    """Find the native player-supporting wooden deck, excluding long metal rods."""
    surfaces = [p for p in shape['Polytope'] if 'HitOnly_Player' in p.get('MaterialPresets', [])]
    if len(surfaces) != 1 or any(surfaces[0].get('OffsetRotation', {}).values()):
        raise ValueError('Unexpected native lift deck geometry')
    return surfaces[0]['OffsetTranslation']['Y'] + max(v['Y'] for v in surfaces[0]['Vertices'])


def landing_pack(name, source_name, source_raw, flag_raw, api, thickness):
    """Preserve the floor-tile model; give its thin surface runtime collision."""
    _, files, originals = api.make_pack(name, source_name, source_raw, flag_raw, None)
    p, flag_paths = api.paths(name), api.paths(fmt.FLAG)
    flag = zstool.Sarc(flag_raw)
    actor = byml.loads(files[p['actor']])
    actor['Components']['PhysicsRef'] = '?' + p['physics']
    files[p['actor']] = byml.dumps(actor)
    physics = byml.loads(flag.read(flag_paths['physics']))
    physics['ControllerSetPath'] = fmt.work(p['controller'])
    files[p['physics']] = byml.dumps(physics)
    controller = byml.loads(flag.read(flag_paths['controller']))
    for key, role in [('ControllerEntityNamePathAry', 'body_controller'),
                      ('RigidBodyEntityNamePathAry', 'body'), ('ShapeNamePathAry', 'shape')]:
        controller[key][0]['FilePath'] = fmt.work(p[role])
    files[p['controller']] = byml.dumps(controller)
    for role in ('body_controller', 'body'):
        files[p[role]] = flag.read(flag_paths[role])
    lo, hi = thickness['min'], thickness['max']
    center = [(a + b) / 2 for a, b in zip(lo, hi)]
    half = [(b - a) / 2 for a, b in zip(lo, hi)]
    auto = copy.deepcopy(byml.loads(flag.read(flag_paths['shape']))['AutoCalc'])
    auto.update({'Min': fmt.f3(lo), 'Max': fmt.f3(hi), 'Center': fmt.f3(center)})
    files[p['shape']] = byml.dumps({
        'AutoCalc': auto,
        'Box': [{'Center': fmt.f3([0, 0, 0]), 'OffsetTranslation': fmt.f3(center),
                 'HalfExtents': fmt.f3(half), 'MaterialPresets': ['Material_Wood']}],
    })
    for role in ('physics', 'controller', 'body_controller', 'body', 'shape'):
        originals[p[role]] = flag_paths[role]
    return zsmod.sarc_pack(files), files, originals


def kinematic_pack(name, source_name, native, bottom, top, speed_mps, call_points, radius, kinematic_motion, resource):
    """Keep the native model/shape; isolate all changed components privately."""
    files = {p: native.read(p) for p in native.names()}
    source_actor = byml.loads(native.read(fmt.actor_path(source_name)))
    private = {
        'actor': fmt.actor_path(name), 'physics': fmt.physics_path(name),
        'controller': fmt.controller_path(name),
        'body': f'Phive/RigidBodyEntityParam/{name}.phive__RigidBodyEntityParam.bgyml',
        'body_controller': f'Phive/RigidBodyControllerEntityParam/{name}.phive__RigidBodyControllerEntityParam.bgyml',
        'ai_info': f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml',
        'ai': f'AI/{name}.root.ainb',
    }
    source_physics = source_actor['Components']['PhysicsRef'].removeprefix('?')
    physics = byml.loads(native.read(source_physics))
    source_controller = physics['ControllerSetPath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    controller = byml.loads(native.read(source_controller))
    old_body = controller['RigidBodyEntityNamePathAry'][0]['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    old_body_controller = controller['ControllerEntityNamePathAry'][0]['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    body = byml.loads(native.read(old_body))
    # Use the same known kinematic enum as the runtime flag/landing bodies.
    body['MotionType'] = kinematic_motion
    body_controller = byml.loads(native.read(old_body_controller))
    for unit in body_controller['RigidBodyControllerUnitAry']:
        unit['IsSkipTrackingWhenNoHit'] = False
    controller.pop('ConstraintControllerPath', None)
    # This test uses only the native physical body and player contact; no
    # crush-response AI can switch it back to dynamic or remove its collision.
    for key in ('ControllerSensorNamePathAry', 'RigidBodySensorNamePathAry', 'CColSensorNamePathAry'):
        controller.pop(key, None)
    controller['ShapeNamePathAry'] = [p for p in controller['ShapeNamePathAry'] if p['Name'] == 'Physical']
    controller['RigidBodyEntityNamePathAry'][0]['FilePath'] = fmt.work(private['body'])
    controller['ControllerEntityNamePathAry'][0]['FilePath'] = fmt.work(private['body_controller'])
    physics['ControllerSetPath'] = fmt.work(private['controller'])
    actor = {'Components': {
        'ActorLogicNodeRef': 'Work/Logic/NodeDefinition/Node/ActorLogicSimpleActor.aidefn',
        'SystemSetting': '?ActorSystem/ActorSystemSetting/GameActorDefault.engine__actor__ActorSystemSetting.bgyml',
        'LODRef': '?Component/LODParam/Default.engine__component__LODParam.bgyml',
        'PreActorSettingRef': '?ActorSystem/PreActorSetting/ActorOnly.game__actor__PreActorSetting.bgyml',
        'ModelInfoRef': source_actor['Components']['ModelInfoRef'],
        'PhysicsRef': '?' + private['physics'], 'AIInfoRef': '?' + private['ai_info'],
    }}
    for role, data in [('actor', actor), ('physics', physics), ('controller', controller),
                       ('body', body), ('body_controller', body_controller),
                       ('ai_info', {'RootAIRef': f'Work/AI/Root/{name}.root.ain'})]:
        files[private[role]] = byml.dumps(data)
    files[private['ai']] = elevator_ai.render(bottom, top, speed_mps, call_points, radius)
    for role, path in private.items():
        resource.need(path, len(files[path]) + (65536 if role == 'ai' else 16384))
    return zsmod.sarc_pack(files), private


def add(config, static, dynamic, tables, resource, raw, load, used, api, stairs):
    """Only the moving lift; carpentry supplies its new fixed shed jetty."""
    name = api.PREFIX + 'Elevator'
    source = next(a for a in load(SHADOW)['Actors'] if int(a['Hash']) == config['source_hash'])
    source_name = source['Gyaml']
    native = zstool.Sarc(raw(f'Pack/Actor/{source_name}.pack.zs'))
    shape = byml.loads(native.read(f'Phive/ShapeParam/{source_name}__Physical.phive__ShapeParam.bgyml'))
    native_deck = deck_height(shape)
    x, z = config['center_xz']
    ground, upper = config['lower_floor_y'], config['upper_floor_y']
    lower, speed = ground + config['boarding_clearance_m'], config['speed_mps']
    if not all(math.isfinite(v) for v in [x, z, lower, upper, speed]) or upper <= lower or speed <= 0:
        raise ValueError('Lift needs finite ascending stops and positive speed')
    bottom, top = [x, lower - native_deck, z], [x, upper - native_deck, z]
    graveyard = next(a for a in static['Actors'] if int(a['Hash']) == config['graveyard_entrance_hash'])
    assert graveyard['Dynamic']['NextBancParamNameChild'] == 'Graveyard_Child' and z > graveyard['Translate'][2]
    for obj in [*static['Actors'], *dynamic['Actors'], *static.get('Rails', [])]:
        used.add(int(obj['Hash']))
        used.update(int(p['Hash']) for p in obj.get('Points', []))
    h = fresh_id(name, used)
    static['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False,
                             'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(name.encode())), 'Translate': bottom})
    call_points = [[a + b for a, b in zip(pos, offset)] for pos, offset in
                   [([x, lower, z], config['lower_call_offset']), ([x, upper, z], config['upper_call_offset'])]]
    flag = zstool.Sarc(raw(f'Pack/Actor/{fmt.FLAG}.pack.zs'))
    motion = byml.loads(flag.read(api.paths(fmt.FLAG)['body']))['MotionType']
    pack, paths = kinematic_pack(name, source_name, native, bottom, top, speed, call_points, config['call_radius_m'], motion, resource)
    original_info = next(r for r in tables[fmt.ACTORINFO] if r['__RowId'] == source_name)
    row = copy.deepcopy(original_info)
    row['__RowId'] = name
    for key in list(row):
        if key.startswith('ASInfo') or key in ('AnimationResources', 'SLinkUserName', 'ELinkUserName', 'PreActorRenderInfoHeapSize'):
            row.pop(key)
    for key in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
        row[key] = False
    row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(row['InstanceHeapSize'] + 2 * 1024 * 1024)
    tables[fmt.ACTORINFO].append(row)
    game = copy.deepcopy(next(r for r in tables[fmt.GAMEACTORINFO] if r['__RowId'] == source_name))
    game.update({'__RowId': name, 'IsBakeCaster': False, 'MainRigidBodyLayer': 'GroundObject'})
    tables[fmt.GAMEACTORINFO].append(game)
    deck = next(p for p in shape['Polytope'] if 'HitOnly_Player' in p.get('MaterialPresets', []))
    east = x + deck['OffsetTranslation']['X'] + max(v['X'] for v in deck['Vertices'])
    return {f'Pack/Actor/{name}.pack.zs': pack}, {
        'actor': name, 'source_actor': source_name, 'source_hash': int(source['Hash']), 'native_deck_offset_y': native_deck,
        'ground_y': ground, 'boarding_clearance_m': config['boarding_clearance_m'],
        'graveyard_entrance': {'hash': int(graveyard['Hash']), 'position': graveyard['Translate']},
        'lower_floor': [x, lower, z], 'upper_floor': [x, upper, z], 'travel': upper - lower,
        'initial_actor_position': bottom, 'fixed_vertical_track': [bottom, top], 'private_paths': paths,
        'speed_mps': speed, 'duration_frames_30fps': (upper - lower) / speed * 30.,
        'call_points': call_points, 'call_radius_m': config['call_radius_m'], 'boarding_east_x': east,
        'movement': 'Unchanged bounded vertical movement, calls, boarding and arrival rearming; fixed landing is now the shed jetty.',
        'model_bounds': {'min': original_info['ModelAabbMin'], 'max': original_info['ModelAabbMax']},
        'placement_basis': config['placement_basis'], 'status': 'Movement retained; test player support at the new shed landing.'}
