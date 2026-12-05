"""Wooden town plateau, two shed-roof stair flights and standing townspeople."""
import copy
import math
import zlib

import game_formats as fmt
import windmill_elevator
import character_idle
import character_patrol
import character_talk
import carpentry

byml, zstool = fmt.byml, fmt.zstool


def inverted_transform(bounds, x_span, z_span, top, vertical_scale=1.):
    """Fit the native inverted bridge to a horizontal rectangle.

    Rx(pi), Ry(pi/2) maps local +X along -Z, +Y down, and +Z along -X.
    Native bridge boards across local X therefore run along the house fronts.
    """
    lo, hi = bounds['Min'], bounds['Max']
    sx = (z_span[1] - z_span[0]) / (hi['X'] - lo['X'])
    sz = (x_span[1] - x_span[0]) / (hi['Z'] - lo['Z'])
    assert sx > 0 and sz > 0
    return ([x_span[1] + lo['Z'] * sz, top + lo['Y'] * vertical_scale, z_span[0] + hi['X'] * sx],
            [math.pi, math.pi / 2, 0.0], [sx, vertical_scale, sz])


def roof_profile(physical, airwall):
    """Survey the native Airwall's lower roof-aligned edge; do not install it.

    Match its high edge to the physical mesh bounds. The original roof has
    about 44 cm rise across 3.21 m; fitted roof seams still need game testing.
    """
    poly = airwall['Polytope'][-1]
    offset = poly['OffsetTranslation']
    vertices = [(v['Z'] + offset['Z'], v['Y'] + offset['Y']) for v in poly['Vertices']]
    ends = [min(z for z, y in vertices), max(z for z, y in vertices)]
    heights = [min(y for z, y in vertices if z == end) for end in ends]
    lo, hi = physical['Min'], physical['Max']
    assert abs(ends[0] - lo['Z']) < .02 and abs(ends[1] - hi['Z']) < .02
    bias = hi['Y'] - heights[1]
    assert abs(bias) < .02
    return {'back': [lo['Z'], heights[0] + bias], 'front': [hi['Z'], hi['Y']],
            'basis': 'Native Airwall lower edge, aligned to physical mesh high edge; Airwall not installed'}


def roof_transform(bounds, profile, tread):
    """Fit a tilted roof's walking plane, rather than its legs/chains AABB."""
    z0, y0 = profile['back']
    z1, y1 = profile['front']
    angle = math.radians(tread['pitch_degrees'])
    sine, cosine = math.sin(angle), math.cos(angle)
    sy = tread['vertical_scale']
    sx = (tread['z_span'][1] - tread['z_span'][0]) / (bounds['Max']['X'] - bounds['Min']['X'])
    sz = ((tread['x_span'][1] - tread['x_span'][0]) + sine * sy * (y1 - y0)) / (cosine * (z1 - z0))
    rise = cosine * sy * (y1 - y0) + sine * sz * (z1 - z0)
    position = [tread['x_span'][0] - (cosine * sz * z0 - sine * sy * y0),
                tread['top_y'] - (cosine * sy * y1 + sine * sz * z1),
                tread['z_span'][0] + bounds['Max']['X'] * sx]
    entry_riser = tread['top_y'] - rise - tread['start_y']
    if not 0 <= entry_riser <= .2 or min(sx, sy, sz) <= 0:
        raise ValueError(f'Shed roof must join with an entry riser of 0..20 cm, got {entry_riser}')
    return (position, [-angle, math.pi / 2, 0.], [sx, sy, sz]), {
        'roof_profile': profile, 'roof_rise': rise, 'entry_riser': entry_riser,
        'roof_start_y': tread['top_y'] - rise, 'roof_slope_degrees': math.degrees(math.atan2(rise, tread['x_span'][1] - tread['x_span'][0]))}


def add(config, target, tables, resource, raw, used, api, parts, stairs, lift, ladder_config, props):
    output, placements, meshes, animation_dependencies = {}, [], set(), set()
    adult_output = {}
    flag_raw = raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    flag_pack = zstool.Sarc(flag_raw)
    info = {x['__RowId']: x for x in tables[fmt.ACTORINFO]}

    def make(item, suffix, animated=False, patrol=None, *, adult=False):
        name, source = api.PREFIX + suffix, item['source_actor']
        scene = item.get('source_scene', api.MARKET.format('Static'))
        original = next(a for a in byml.loads(raw(scene))['Actors'] if a['Hash'] == item['source_hash'])
        assert original['Gyaml'] == source
        source_raw = raw(f'Pack/Actor/{source}.pack.zs')
        native = zstool.Sarc(source_raw)
        archives = [native, flag_pack]
        shape_name = item['standing_shape'] if animated else source + '__Physical'
        _, files, originals = api.make_pack(name, source, source_raw, flag_raw, shape_name)
        p = api.paths(name)
        animation = None
        has_talk = 'speech_pages' in item
        if animated:
            # Keep only animation/model components; never inherit shop AI or schedules.
            donor_name = item['animation_donor']
            donor = zstool.Sarc(raw(f'Pack/Actor/{donor_name}.pack.zs'))
            archives.insert(1, donor)
            def components(actor_name):
                actor = byml.loads(donor.read(fmt.actor_path(actor_name)))
                parent = actor.get('$parent')
                merged = components(parent.split('/')[-1].split('.')[0]) if parent else {}
                merged.update(actor.get('Components', {}))
                return merged
            source_components = components(donor_name)
            root = byml.loads(files[p['actor']])
            old_animation = source_components['AnimationRef'].removeprefix('?')
            animation_path = f'Component/AnimationParam/{name}.engine__component__AnimationParam.bgyml'
            files[animation_path] = donor.read(old_animation)
            originals[animation_path] = old_animation
            root['Components']['AnimationRef'] = '?' + animation_path
            root['Components']['ASRef'] = source_components['ASRef']
            for key in ('ASInfoRef', 'ASOptimize'):
                if key in source_components:
                    path = source_components[key].removeprefix('?')
                    assert resource.get(path) > 0
                    animation_dependencies.add(path)
                    root['Components'][key] = source_components[key]
            as_path = source_components['ASRef'].removeprefix('?')
            as_data = raw(as_path + '.zs')
            roots = character_idle.command_roots(as_data)
            command = item.get('idle_command', character_idle.COMMAND)
            assert command in roots
            if command == character_idle.COMMAND:
                assert roots[command] == roots['Act_Wander_Wait']
            else:
                assert roots[command] != roots[character_idle.COMMAND]
            assert resource.get(as_path) >= len(as_data)
            animation_dependencies.add(as_path)
            ai_info = f'AI/AIInfo/{name}.engine__actor__AIInfo.bgyml'
            if patrol:
                assert command == character_patrol.WAIT and character_patrol.WALK in roots
                native_as = as_path
                as_path = f'AS/{api.PREFIX}{item["id"]}.root.asb'
                as_data = character_patrol.walking_animation(as_data)
                roots = character_idle.command_roots(as_data)
                root['Components']['ASRef'] = '?' + as_path
                output[as_path + '.zs'] = as_data
                resource.need(as_path, resource.get(native_as) + 8192)
                ai_root = character_patrol.ADULT_ROOT if adult else character_patrol.ROOT
                if adult:
                    ai_data = character_patrol.render_adult(patrol['waypoints'], patrol['home_route'], patrol['speed_mps'])
                    loop, home = character_patrol.ADULT_LOOP_POINTS, character_patrol.ADULT_HOME_POINTS
                    character_patrol.bind_checkpoints(name, range(loop, loop + 2 * home), files, root['Components'], api)
                else:
                    ai_data = character_patrol.render(patrol['waypoints'], patrol['speed_mps'])
            elif has_talk and name == character_talk.OWNER:
                assert command == character_idle.THINK_COMMAND
                ai_root = character_talk.OWNER_ROOT
                ai_data = (character_talk.ASSETS / f'{ai_root}.root.ainb').read_bytes()
            else:
                ai_root = character_idle.root_name(command)
                ai_data = character_idle.render(command)
            ai_path = f'AI/{ai_root}.root.ainb'
            root['Components']['AIInfoRef'] = '?' + ai_info
            files[ai_info] = byml.dumps({'RootAIRef': f'Work/AI/Root/{ai_root}.root.ain'})
            files[ai_path] = ai_data
            if has_talk:
                character_talk.bind_actor(name, files, root, resource, raw, api)
            files[p['actor']] = byml.dumps(root)
            # Keep the capsule and runtime body for both idle and patrol AI.
            native_shape = byml.loads(files[p['shape']])
            prism = native_shape['Prism'][0]
            radius, height = float(prism['Radius']), float(prism['HeightHead'])
            assert height >= 2 * radius > 0
            auto = copy.deepcopy(native_shape['AutoCalc'])
            auto.update({'Min': fmt.f3([-radius, 0., -radius]), 'Max': fmt.f3([radius, height, radius]),
                         'Center': fmt.f3([0., height / 2, 0.]), 'Tensor': fmt.f3([0., 0., 0.]),
                         'Volume': math.pi * radius ** 2 * (height - 2 * radius) + 4 * math.pi * radius ** 3 / 3})
            files[p['shape']] = byml.dumps({'AutoCalc': auto, 'Capsule': [{
                'CenterA': fmt.f3([0., radius, 0.]), 'CenterB': fmt.f3([0., height - radius, 0.]),
                'Radius': radius, 'MaterialPresets': ['Material_Character']}]})
            if patrol:
                body_controller = byml.loads(files[p['body_controller']])
                for unit in body_controller['RigidBodyControllerUnitAry']:
                    unit['IsSkipTrackingWhenNoHit'] = False
                files[p['body_controller']] = byml.dumps(body_controller)
            animation = {'as_path': as_path, 'command': command, 'ai_path': ai_path,
                         'animation_param': animation_path, 'animation_donor': donor_name,
                         'command_alias': 'Act_Wander_Wait' if command == character_idle.COMMAND else None, 'command_root': roots[command],
                         'capsule_radius': radius, 'capsule_height': height}
            if patrol:
                animation['patrol'] = dict(patrol, walk_command=character_patrol.WALK,
                                           walk_command_root=roots[character_patrol.WALK],
                                           native_as_path=native_as, walk_clip=character_patrol.WALK_LOOP,
                                           pause_frames=character_patrol.PAUSE_FRAMES,
                                           turn_frames=character_patrol.TURN_FRAMES,
                                           arrival_distance=character_patrol.ARRIVAL_DISTANCE)
            if has_talk:
                animation['talk_event'] = character_talk.event_name(name)
        for new, data in files.items():
            if new in originals:
                old = originals[new]
                archive = next(a for a in archives if old in a.names())
                need = max(len(data) + 8192, resource.get(old) + len(data) - len(archive.read(old)) + 8192)
            else:
                need = len(data) + 8192
            resource.need(new, need)
        packs = adult_output if adult else output
        packs[f'Pack/Actor/{name}.pack.zs'] = fmt.zsmod.sarc_pack(files)
        if has_talk:
            flow = character_talk.flow_path(name)
            packs[flow] = (character_talk.ASSETS / flow.rsplit('/', 1)[-1]).read_bytes()
            resource.need(flow, max(len(packs[flow]) + 8192, resource.get(character_talk.STOCK_TALK_FLOW)))
        row = copy.deepcopy(info[source])
        row['__RowId'], row['ClassName'] = name, 'GameActor'
        if animated:
            row['AnimationResources'] = copy.deepcopy(byml.loads(files[animation_path])['AnimationResources'])
        if 'ActorName' in row:
            row['ActorName'] = name
        for key in list(row):
            if (key in ('SLinkUserName', 'ELinkUserName', 'PreActorRenderInfoHeapSize')
                    or not animated and (key.startswith('ASInfo') or key == 'AnimationResources')):
                row.pop(key)
        for key in ('UsePreActorRenderer', 'IsNotTurnToActor', 'IsSinglePreActorRender'):
            row[key] = False
        row.update({'CalcRadius': 150.0, 'DisplayRadius': 300.0, 'LoadRadius': 400.0})
        if patrol:
            row['DisplayRadius'] = row['CalcRadius']
        row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(max(row['InstanceHeapSize'], 26912) + 2 * 1024 * 1024)
        tables[fmt.ACTORINFO].append(row)
        game = copy.deepcopy(next(x for x in tables[fmt.GAMEACTORINFO] if x['__RowId'] == fmt.FLAG))
        game.update({'__RowId': name, 'IsBakeCaster': False, 'MainRigidBodyLayer': 'GroundObject'})
        tables[fmt.GAMEACTORINFO].append(game)
        shape = byml.loads(files[p['shape']])
        for mesh in shape.get('PhshMesh', []):
            dependency = mesh['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
            assert resource.get(dependency) > 0
            meshes.add(dependency)
        return {'actor': name, 'source_actor': source, 'source_hash': item['source_hash'], 'source_scene': scene,
                'model': byml.loads(files[p['model']]), 'animation': animation, 'collision_bounds': shape['AutoCalc']}

    def place(asset, role, index, position, rotation, scale, **extra):
        name = asset['actor']
        label = f'{name}_{role}_{index}'
        h = windmill_elevator.fresh_id(label, used)
        position, rotation, scale = [list(map(float, v)) for v in (position, rotation, scale)]
        target['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False,
                                 'Phive': {'Placement': {'ID': h}}, 'SRTHash': byml.U32(zlib.crc32(label.encode())),
                                 'Translate': position, 'Rotate': rotation, 'Scale': scale})
        placement = dict(asset, role=role, hash=int(h), position=position, rotation=rotation, scale=scale, physical=asset.get('physical', True), **extra)
        placements.append(placement)
        return placement

    bridge_config = config['drawbridge']
    bridge = make(bridge_config, 'Drawbridge')
    row = next(p for p in parts if p['id'] == 'Row')
    row_info = info[row['source_actor']]
    z_min, z_max = [row['position'][2] + row_info[key]['X'] for key in ('ModelAabbMin', 'ModelAabbMax')]
    entrance = next(p for p in parts if p['id'] == 'MiddleDoor')['position']
    top = bridge_config['floor_y']
    count = math.ceil((z_max - z_min) / bridge_config['maximum_tile_width_m'])
    pitch = (z_max - z_min) / count
    for i in range(count):
        z_span = [z_min + pitch * j for j in (i, i + 1)]
        x_span = bridge_config['terrace_x_span']
        place(bridge, 'Terrace', i, *inverted_transform(bridge['collision_bounds'], x_span, z_span, top),
              x_span=x_span, z_span=z_span, surface_y=top)
    shed = make(config['shed'], 'RanchShed')
    native_shed = zstool.Sarc(raw(f'Pack/Actor/{config["shed"]["source_actor"]}.pack.zs'))
    profile = roof_profile(shed['collision_bounds'], byml.loads(native_shed.read(
        f'Phive/ShapeParam/{config["shed"]["source_actor"]}__Airwall.phive__ShapeParam.bgyml')))
    roof_steps = []
    for i, tread in enumerate(stairs['treads']):
        transform, survey = roof_transform(shed['collision_bounds'], profile, tread)
        roof_steps.append(place(shed, 'Stair', i, *transform, x_span=tread['x_span'], z_span=tread['z_span'],
                                surface_y=tread['top_y'], **survey))
    # Three shallow stone threshold steps bridge the deliberately lowered
    # wooden plaza to the raised central doorway. Reuse the upper-deck pack.
    stone = {'actor': stairs['actor'], 'source_actor': stairs['source_actor'],
             'collision_bounds': {'Min': dict(zip('XYZ', stairs['local_collision_min'])),
                                  'Max': dict(zip('XYZ', stairs['local_collision_max']))}}
    lo, hi = stairs['local_collision_min'], stairs['local_collision_max']
    for i in range(3):
        right = entrance[0] + .05 - .4 * (2 - i)
        threshold_y = top + (entrance[1] - top) * (i + 1) / 3
        scale = [.4 / (hi[0] - lo[0]), 1., 3. / (hi[2] - lo[2])]
        place(stone, 'Doorstep', i, [right, threshold_y, entrance[2] - 1.5], [0., 0., 0.], scale,
              x_span=[right - .4, right], z_span=[entrance[2] - 1.5, entrance[2] + 1.5], surface_y=threshold_y)
    reverse = dict(stone, actor=api.PREFIX + 'EndClosureBack', physical=False)
    carpenter = carpentry.Carpenter(place, stone, reverse, shed, profile, api)
    craft = config['carpentry']
    approach = carpenter.approach(craft['approach'], lift, stairs, bridge)
    lift['landing'] = approach
    alley_config = craft['alley_floor']
    ramp_config = dict(craft['house_ramp'], ground_y=craft['stair_wall_ground_y'], alley_floor_y=alley_config['ground_y'])
    ramp = carpenter.house_ramp(ramp_config, stairs, entrance, top, roof_transform)
    alley_xs, alley_y = alley_config['x_span'], alley_config['ground_y']
    alley_zs = [ramp['z_span'][0] + alley_config['rope_clearance_m'],
                ramp['z_span'][1] + alley_config['past_terrace_edge_m']]
    alley = place(bridge, 'HouseAlleyFloor', 0,
                  *inverted_transform(bridge['collision_bounds'], alley_xs, alley_zs, alley_y, alley_config['vertical_scale']),
                  x_span=alley_xs, z_span=alley_zs, surface_y=alley_y)
    middle = alley_config['middle_house_floor']
    middle_xs = [entrance[0] + middle['behind_door_m'], alley_xs[1]]
    middle_zs = [entrance[2] - middle['north_of_door_m'], alley_zs[0]]
    middle_y = entrance[1] - middle['below_threshold_m']
    extension = place(bridge, 'HouseAlleyFloor', 1,
                      *inverted_transform(bridge['collision_bounds'], middle_xs, middle_zs, middle_y, alley_config['vertical_scale']),
                      x_span=middle_xs, z_span=middle_zs, surface_y=middle_y)
    lookout = carpenter.lookout(craft['rope_platform'], parts, stairs, ramp, info)
    banner = props['LookoutBanner']
    banner_info = info[banner['source_actor']]
    low, high = banner_info['ModelAabbMin'], banner_info['ModelAabbMax']
    width, height = 1.4, 3.7
    scale = [width / (high['X'] - low['X']), height / (high['Y'] - low['Y']), .60]
    for i, pillar in enumerate(lookout['pillars']):
        x, z = pillar['center_xz']
        # The west face looks toward the village. The ladder is on the north end.
        face_x = x - pillar['width'] / 2
        top_y = pillar['top_y'] - .24
        position = [face_x + low['Z'] * scale[2] + .015, top_y - high['Y'] * scale[1],
                    z - (low['X'] + high['X']) * scale[0] / 2]
        place(banner, 'LookoutBanner', i, position, [0., -math.pi / 2, 0.], scale,
              pillar_index=i, mount_x=face_x, top_y=top_y, width_m=width, height_m=height)
    carpenter.finish(dict(craft, plaza_x_span=bridge_config['terrace_x_span'], plaza_z_span=[z_min, z_max], plaza_y=top),
                     stairs, roof_steps, lookout['ladder_foot_landing'])
    table_asset = props['ForestLiftTable']
    table = carpenter.table(craft['table'], entrance, top, table_asset, info[table_asset['source_actor']])
    dressing = craft['stair_dressing']
    barrel, bench, bottle = (props[role] for role in ('StairBarrel', 'StairBench', 'StairBottle'))
    scale = [1., 1., 1.]
    for i, center in enumerate(dressing['barrel_centers_xz']):
        rotation = [0., 0., 0.]
        position = api.static_props.fit(info[barrel['source_actor']], center, top, rotation, scale, api)
        place(barrel, 'StairBarrel', i, position, rotation, scale, ground_y=top)
    center = dressing['bottle_table_center_xz']
    rotation = [0., math.pi / 2, 0.]
    position = api.static_props.fit(info[bench['source_actor']], center, top, rotation, scale, api)
    display = place(bench, 'StairBench', 0, position, rotation, scale, ground_y=top)
    surface = top + dressing['bottle_surface_offset_m']
    for i, offset in enumerate(dressing['bottle_offsets_xz']):
        bottle_center = [v + d for v, d in zip(center, offset)]
        rotation = [-math.pi / 2, 0., 0.]
        position = api.static_props.fit(info[bottle['source_actor']], bottle_center, surface, rotation, scale, api)
        place(bottle, 'StairBottle', i, position, rotation, scale, surface_y=surface, bench_hash=display['hash'])
    native_ladder = next(a for a in byml.loads(raw(fmt.STATIC))['Actors'] if int(a['Hash']) == ladder_config['source_hash'])
    ladder = make({'source_actor': native_ladder['Gyaml'], 'source_hash': int(native_ladder['Hash']), 'source_scene': fmt.STATIC}, 'ShortcutLadder')
    base, end = lookout['ladder_base'], lookout['ladder_top']
    native_height = info[native_ladder['Gyaml']]['ModelAabbMax']['Y']
    ladder_rotation, ladder_scale = lookout['ladder_rotation'], [1., (end[1] - base[1]) / native_height, 1.]
    placed_ladder = place(ladder, 'VerticalLadder', 0, base, ladder_rotation, ladder_scale)
    ladder_report = {'mode': 'vertical', 'actor': ladder['actor'], 'hash': placed_ladder['hash'],
                     'source_actor': native_ladder['Gyaml'], 'source_hash': int(native_ladder['Hash']),
                     'base': base, 'top': end, 'rotation_radians': ladder_rotation, 'scale': ladder_scale,
                     'native_model_height_m': native_height, 'base_landing': lookout['ladder_foot_landing'],
                     'status': 'Lookout ladder lowered 20 cm from the raised test pose.'}
    balcony_config = craft['balcony_ladder']
    balcony_asset = make(balcony_config, 'BalconyLadder')
    door = next(p for p in parts if p['id'] == balcony_config['door_part'])
    dx, dz = balcony_config['offset_xz']
    x, y, z = door['position']
    balcony_top = [x + dx, y + balcony_config['top_extension_m'], z + dz]
    height = info[balcony_asset['source_actor']]['ModelAabbMax']['Y']
    balcony_base = [balcony_top[0], balcony_top[1] - height, balcony_top[2]]
    balcony = place(balcony_asset, 'BalconyLadder', 0, balcony_base, [0., -math.pi / 2, 0.],
                    [1., 1., 1.], top=balcony_top, balcony_part=door['id'],
                    native_model_height_m=height)
    adult_patrol = None
    for item in config['characters']:
        position = [entrance[0] + item['feet_offset_xz'][0], top - info[item['source_actor']]['ModelAabbMin']['Y'],
                    entrance[2] + item['feet_offset_xz'][1]]
        patrol = item.get('patrol')
        facing_table = item.get('face_table', False) and not patrol
        if 'table_clearance_m' in item:
            position[0] = table['x_span'][1] + item['table_clearance_m']
        if patrol:
            points = [position, *[[entrance[0] + x, position[1], entrance[2] + z]
                                  for x, z in patrol['via_offsets_xz']]]
            patrol = {'waypoints': points, 'speed_mps': patrol['speed_mps']}
            facing = points[1]
        else:
            facing = table['center'] if facing_table else None
        yaw = (math.atan2(facing[0] - position[0], facing[2] - position[2])
               if facing else math.radians(item['yaw_degrees']))
        asset = make(item, item['id'], animated=True, patrol=patrol)
        if patrol:
            margin = asset['animation']['capsule_radius'] + patrol['speed_mps'] / 15 + character_patrol.ARRIVAL_DISTANCE
            x0, x1 = bridge_config['terrace_x_span']
            if not all(x0 + margin <= x <= x1 - margin and z_min + margin <= z <= z_max - margin for x, _, z in points):
                raise ValueError('The bowling patrol must fit on the drawbridge floor')
            setup = item['adult_patrol']
            loop = [position, *[[entrance[0] + x, position[1], entrance[2] + z] for x, z in setup['via_offsets_xz']]]
            if not all(x0 + margin <= x <= x1 - margin and z_min + margin <= z <= z_max - margin for x, _, z in loop):
                raise ValueError('The adult bowling circuit must fit on the drawbridge floor')
            home_x = setup['home_x']
            ramp_start, ramp_end = ramp['z_span']
            foot_offset = position[1] - top
            landing = ramp['surface_y'] + foot_offset
            home = [[position[0] + 1.75, position[1], position[2]],
                    [home_x, position[1], ramp_start - .36],
                    [home_x, ramp['roof_start_y'] + foot_offset, ramp_start],
                    [home_x, landing, ramp_end], [home_x, landing, setup['home_z']]]
            adult_patrol = dict(waypoints=loop, home_route=home, speed_mps=patrol['speed_mps'])
            make(item, character_patrol.ADULT_OPERATOR, animated=True, patrol=adult_patrol, adult=True)
        place(asset, 'Character', 0, position, [0., yaw, 0.], [1., 1., 1.],
              feet_position=[position[0], top, position[2]], facing_table=facing_table)
    return output, adult_output, {'placements': placements, 'adult_bowling_patrol': adult_patrol,
                    'native_mesh_dependencies': sorted(meshes),
                    'carpentry': {'approach': approach, 'house_ramp_hash': ramp['hash'], 'alley_floor_hash': alley['hash'],
                                  'alley_extension_hash': extension['hash'],
                                  'lookout': lookout, 'ladder': ladder_report, 'balcony_ladder_hash': balcony['hash'],
                                  'table': table, 'detail_light_positions': carpenter.lights(lookout, approach),
                                  'foundation_ground_y': craft['foundation_ground_y']},
                    'animation_dependencies': sorted(animation_dependencies),
                    'terrace_surface_y': top, 'terrace_x_span': bridge_config['terrace_x_span'], 'terrace_z_span': [z_min, z_max],
                    'hole_cover_location': [9.6445, top, 69.1052],
                    'status': 'Alley deck trimmed beside the rope, shifted lookout landing, and balcony ladder extended to clear the rail.'}
