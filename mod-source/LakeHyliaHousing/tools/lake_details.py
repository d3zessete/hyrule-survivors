"""Facade fill, the pond walkway and a stone terrace around its landing."""
import copy
import json
import math
import zlib

LIGHTS = 'System/GameGraphics/LocationalLightScenePlacement/HyruleField_Child.game__gfx__LocationalLightScenePlacement.bgyml'
POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingFill.game__gfx__LocationalLightPointSetting.bgyml'
FACADE_POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingLabFill.game__gfx__LocationalLightPointSetting.bgyml'
LANTERN_POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingWallLantern.game__gfx__LocationalLightPointSetting.bgyml'
POND_FACADE_POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingPondFacade.game__gfx__LocationalLightPointSetting.bgyml'
POND_TOWER_POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingPondTower.game__gfx__LocationalLightPointSetting.bgyml'
POND_LANTERN_POINT = 'System/GameGraphics/LocationalLightPointSetting/LakeHyliaHousingPondLantern.game__gfx__LocationalLightPointSetting.bgyml'
LIGHT_CAPACITY = 'System/GameGraphics/LocationalLightMgrInitializeParam/Main.game__gfx__LocationalLightMgrInitializeParam.bgyml'


def place(scene, actor, label, position, rotation, scale, used, srts, api):
    actor_id = api.windmill_elevator.fresh_id(label, used)
    srt = zlib.crc32(label.encode())
    if srt in srts:
        raise ValueError(f'Lake transform ID collision for {label}')
    srts.add(srt)
    scene['Actors'].append({'Gyaml': actor, 'Hash': actor_id, 'Bakeable': False,
                            'Phive': {'Placement': {'ID': actor_id}}, 'SRTHash': api.byml.U32(srt),
                            'Translate': position, 'Rotate': rotation, 'Scale': scale})
    return {'hash': int(actor_id), 'position': position, 'rotation': rotation, 'scale': scale}


def make_runtime_actor(name, source, shape_name, tables, resource, raw, api, radii, *, slab_bounds=None):
    """Keep the donor model on a stationary body with mesh or slab collision."""
    byml, fmt = api.byml, api.fmt
    native_raw, flag_raw = raw(f'Pack/Actor/{source}.pack.zs'), raw(f'Pack/Actor/{fmt.FLAG}.pack.zs')
    native, flag = api.zstool.Sarc(native_raw), api.zstool.Sarc(flag_raw)
    if slab_bounds is None:
        pack, files, originals = api.make_pack(name, source, native_raw, flag_raw, shape_name)
    else:
        pack, files, originals = api.windmill_elevator.landing_pack(name, source, native_raw, flag_raw, api, slab_bounds)
    for new, old in originals.items():
        archive = native if old in native.names() else flag
        resource.need(new, max(len(files[new]) + 8192,
                               resource.get(old) + len(files[new]) - len(archive.read(old)) + 8192))
    path = f'Pack/Actor/{name}.pack.zs'
    resource.need(path, len(pack) + 65536)
    row = copy.deepcopy(next(r for r in tables[fmt.ACTORINFO] if r['__RowId'] == source))
    row.update({'__RowId': name, 'ClassName': 'GameActor', 'IsFarActor': False,
                'UsePreActorRenderer': False, 'IsNotTurnToActor': False, 'IsSinglePreActorRender': False,
                'CalcRadius': radii['calc'], 'DisplayRadius': radii['display'], 'LoadRadius': radii['load']})
    row.pop('PreActorRenderInfoHeapSize', None)
    row['InstanceHeapSize'] = type(row['InstanceHeapSize'])(row['InstanceHeapSize'] + 2 * 1024 * 1024)
    tables[fmt.ACTORINFO].append(row)
    game = copy.deepcopy(next(r for r in tables[fmt.GAMEACTORINFO] if r['__RowId'] == source))
    game.update({'__RowId': name, 'IsBakeCaster': False, 'MainRigidBodyLayer': 'GroundObject'})
    tables[fmt.GAMEACTORINFO].append(game)
    shape = byml.loads(files[api.paths(name)['shape']])
    meshes = [m['PhshMeshPath'].removeprefix('Work/').removesuffix('.phsh') + '.Nin_Ounce_NVN2.bphsh'
              for m in shape.get('PhshMesh', [])]
    assert (meshes or slab_bounds is not None) and all(resource.get(p) > 0 for p in meshes)
    return {path: pack}, shape['AutoCalc'], meshes


def add(config, houses, scene, anchors, tables, resource, raw, api, used):
    pond = houses[0]
    walk_output, walk = shed_walk(config['shed_walk'], config['radii_m'], pond,
                                  scene, anchors, tables, resource, raw, api, used)
    terrace_output, terrace = pond_terrace(config['pond_terrace'], config['radii_m'], walk,
                                          scene, tables, resource, raw, api, used)
    dressing_output, dressing = add_outdoor_dressing(config['outdoor_dressing'], config['radii_m'], pond, terrace,
                                                    scene, tables, resource, raw, api, used)
    light_output, lighting = scene_lighting(config['lighting'], houses, walk, terrace, dressing, raw, resource, api)
    output = {**walk_output, **terrace_output, **dressing_output, **light_output}
    return output, {'shed_walk': walk, 'pond_terrace': terrace, 'outdoor_dressing': dressing, 'lighting': lighting}


def add_outdoor_dressing(config, radii, pond, terrace, scene, tables, resource, raw, api, used):
    srts = {a['SRTHash'] for a in scene['Actors'] if 'SRTHash' in a}
    output, dressing = {}, []
    info = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    for group in config:
        source = group['source_actor']
        name = 'LakeHyliaHousing_' + group['asset']
        limits = {key: min(radius, info[source].get(key.title() + 'Radius', radius)) for key, radius in radii.items()}
        files, asset = api.static_props.make(name, source, group.get('shape'), tables, resource, raw, api, radii=limits)
        output.update(files)
        frame = group.get('frame')
        if frame:
            native = api.zstool.Sarc(raw(f'Pack/Actor/{source}.pack.zs'))
            door_slab = api.byml.loads(native.read(f'Phive/ShapeParam/{source}__Physical.phive__ShapeParam.bgyml'))['AutoCalc']
        placements = []
        for item in group['placements']:
            yaw = math.radians(item['yaw_degrees'])
            if 'terrace_offset' in item:
                x, y, z = api.local_offset(terrace['origin'], terrace['rotation'], item['terrace_offset'])
                yaw += terrace['rotation'][1]
            elif 'pond_offset' in item:
                x, y, z = api.local_offset(pond['position'], pond['rotation'], item['pond_offset'])
                yaw += pond['rotation'][1]
            else:
                x, z = item['center_xz']
                y = item['bottom_y']
            rotation = [0., yaw, 0.]
            scale = item.get('scale', 1.)
            if not isinstance(scale, list):
                scale = [scale] * 3
            model = info[source]
            if 'height_m' in item:
                native_height = model['ModelAabbMax']['Y'] - model['ModelAabbMin']['Y']
                scale = [scale[0], item['height_m'] / native_height, scale[2]]
            if group.get('mount_by_backplate'):
                # The stock bracket's flat mounting plate is at model -X.
                low = model['ModelAabbMin']
                position = api.local_offset([x, y - low['Y'] * scale[1], z], rotation, [-low['X'] * scale[0], 0., 0.])
            else:
                position = api.static_props.fit(model, [x, z], y, rotation, scale, api)
            front_position, front_scale = position, scale
            if 'front_depth_factor' in item:
                front_scale = [scale[0], scale[1], scale[2] * item['front_depth_factor']]
                # Keep the rear slab face fixed so the backing retains its fit.
                shift = door_slab['Min']['Z'] * (scale[2] - front_scale[2])
                front_position = api.local_offset(position, rotation, [0., 0., shift])
            placement = place(scene, name, f'{name}_{item["id"]}', front_position, rotation, front_scale, used, srts, api)
            placements.append(dict(placement, id=item['id'], bottom_y=y))
            if 'house' in item:
                placements[-1]['house'] = item['house']
            if frame:
                lo, hi = model['ModelAabbMin'], model['ModelAabbMax']
                frame_scale = [scale[0] * frame['width_height_factor'], scale[1] * frame['width_height_factor'],
                               scale[2] * frame['depth_factor']]
                # The render bounds include the handle. Fit the frame against
                # the native slab so the arch itself overlaps the front door.
                offset = [(scale[0] - frame_scale[0]) * (lo['X'] + hi['X']) / 2,
                          (scale[1] - frame_scale[1]) * lo['Y'],
                          door_slab['Min']['Z'] * scale[2] - door_slab['Max']['Z'] * frame_scale[2] + frame['overlap_m']]
                frame_position = api.local_offset(position, rotation, offset)
                frame_id = item['id'] + 'Frame'
                backing = place(scene, name, f'{name}_{frame_id}', frame_position, rotation, frame_scale, used, srts, api)
                placements.append(dict(placements[-1], **backing, id=frame_id))
        dressing.append(dict(asset, placements=placements))
    return output, dressing


def point_template(raw, api):
    config = json.loads((api.MOD / 'row.json').read_text())['porch_lights']
    donor = api.byml.loads(raw(api.LIGHT_SCENE.format(config['point_template_scene'])))
    return donor['GroupSetting'][config['point_template_group']]['PlacementSetting'][config['point_template_name']]


def place_points(scene, groups, template, raw, api):
    emitters = scene['GroupSetting']['DoorLight']['PlacementSetting']
    hashes = {p['RandomHash'] for group in scene['GroupSetting'].values() for p in group.get('PlacementSetting', {}).values()}
    for group in groups:
        for light in group['lights']:
            name = light['name']
            random_hash = api.byml.U32(zlib.crc32(name.encode()))
            if name in emitters or random_hash in hashes:
                raise ValueError(f'Lake light placement collision for {name}')
            hashes.add(random_hash)
            emitters[name] = dict(template, Position=api.fmt.f3(light['position']), RandomHash=random_hash,
                                  PointLightSetting=api.fmt.work(group['setting']))
    capacity = api.byml.loads(raw(LIGHT_CAPACITY))['Light_PointNum']
    count = sum(bool(p.get('PointLightSetting')) for group in scene['GroupSetting'].values()
                for p in group.get('PlacementSetting', {}).values())
    if count > capacity:
        raise ValueError(f'Field light rig needs {count} point light slots, has {capacity}')


def scene_lighting(config, houses, walk, terrace, dressing, raw, resource, api):
    pond, *lab = houses
    facades, pond_facades = [], []
    lab_houses = {house['id']: house for house in lab}
    for wall in config['lab_fronts']:
        house = lab_houses[wall['house']]
        lo, hi = (house['world_bounds'][key] for key in ('min', 'max'))
        axis = wall['axis']
        along = 2 - axis
        center = lo[along] + wall['along_fraction'] * (hi[along] - lo[along])
        for column, shift in enumerate((-wall['spread_m'], wall['spread_m'])):
            for level, lift in enumerate((-1.8, 1.8)):
                position = [0., wall['center_y'] + lift, 0.]
                position[axis] = wall['wall'] + config['lab_standoff_m']
                position[along] = center + shift
                facades.append({'name': f'LakeHyliaHousing_LabFill_{wall["id"]}_{column}_{level}',
                                'position': position, 'house': wall['house']})

    front = config['pond_fronts']
    for row in front['rows']:
        start, end = row['span']
        intervals = max(1, math.ceil((end - start) / front['spacing_m']))
        axis = row['wall_axis']
        for column in range(intervals + 1):
            along = start + (end - start) * column / intervals
            if column == 0:
                along += row.get('first_column_shift_m', 0.)
            for level, height in enumerate(front['height_offsets_m']):
                local = [0., height + row.get('vertical_offset_m', 0.), 0.]
                local[axis] = row['wall'] - front['standoff_m']
                local[2 - axis] = along
                position = api.local_offset(pond['position'], pond['rotation'], local)
                pond_facades.append({'name': f'LakeHyliaHousing_Pond_{row["id"]}_{column}_{level}',
                                     'position': position, 'house': pond['id']})
    tower = [{'name': f'LakeHyliaHousing_PondTower_{face}',
              'position': api.local_offset(pond['position'], pond['rotation'], local), 'house': pond['id']}
             for face, local in config['pond_tower_local'].items()]

    height = config['path']['height_m']
    paths = []
    for index, part in enumerate(walk['placements']):
        samples = (.3, .72) if math.dist(part['start'], part['end']) > 4 else (.55,)
        for sample, fraction in enumerate(samples):
            position = [a + fraction * (b - a) for a, b in zip(part['start'], part['end'])]
            position[1] += height
            paths.append({'name': f'LakeHyliaHousing_Approach_{index}_{sample}', 'position': position})
    for index, (x, z) in enumerate(((-3.1, -1.5), (-3.1, 1.2), (.5, 1.), (3.1, 1.))):
        position = api.local_offset(terrace['origin'], terrace['rotation'], [x, height, z])
        paths.append({'name': f'LakeHyliaHousing_Terrace_{index}', 'position': position})
    for index, local in enumerate(config['stairs_local']):
        position = api.local_offset(pond['position'], pond['rotation'], local)
        paths.append({'name': f'LakeHyliaHousing_Stairs_{index}', 'position': position})

    lantern_group, = [group for group in dressing if group['actor'] == 'LakeHyliaHousing_WallLantern']
    lab_lanterns, pond_lanterns = [], []
    for fixture in lantern_group['placements']:
        # The stock lamp cage is centred about 12 cm into local -X.
        position = api.local_offset(fixture['position'], fixture['rotation'], [-.1166, -.28, 0.])
        lamps = pond_lanterns if fixture['id'].startswith('Pond') else lab_lanterns
        lamps.append({'name': f'LakeHyliaHousing_Lantern_{fixture["id"]}',
                      'position': position, 'house': fixture.get('house')})
    report = {'facade': {'setting': FACADE_POINT, 'lights': facades},
              'pond_facade': {'setting': POND_FACADE_POINT, 'lights': pond_facades},
              'pond_tower': {'setting': POND_TOWER_POINT, 'lights': tower},
              'path': {'setting': POINT, 'lights': paths},
              'lantern': {'setting': LANTERN_POINT, 'lights': lab_lanterns},
              'pond_lantern': {'setting': POND_LANTERN_POINT, 'lights': pond_lanterns}}
    lights = api.byml.loads(raw(LIGHTS))
    place_points(lights, report.values(), point_template(raw, api), raw, api)
    output = {LIGHTS: api.byml.dumps(lights)}
    for kind, group in report.items():
        tune = config[kind]
        path = group['setting']
        output[path] = api.byml.dumps({'Name': path.rsplit('/', 1)[-1].split('.')[0],
                                       'ColorTemperature': tune['color_temperature'], 'IsUseColorTemperature': True,
                                       'IsEnableExposure': False, 'Intensity': tune['intensity'],
                                       'SourceRadius': tune['source_radius_m']})
        resource.need(path, len(output[path]) + 8192)
    resource.need(LIGHTS, max(len(output[LIGHTS]), resource.get(LIGHTS) + len(output[LIGHTS]) - len(raw(LIGHTS))) + 262144)
    return output, report


def shed_walk(config, radii, pond, scene, anchors, tables, resource, raw, api, used):
    name, source = 'LakeHyliaHousing_ShoreShed', config['source_actor']
    output, bounds, meshes = make_runtime_actor(name, source, source + '__Physical',
                                                tables, resource, raw, api, radii)
    native = api.zstool.Sarc(raw(f'Pack/Actor/{source}.pack.zs'))
    airwall = api.byml.loads(native.read(f'Phive/ShapeParam/{source}__Airwall.phive__ShapeParam.bgyml'))
    profile = api.scene_experiments.roof_profile(bounds, airwall)
    anchor = anchors[config['grass_anchor_hash']]
    shore = [a + b for a, b in zip(anchor['Translate'], config['grass_offset'])]
    hint = config['stair_hint_local']
    stair_foot = api.local_offset(pond['position'], pond['rotation'], hint)
    end = [stair_foot[0], config['landing_y'], stair_foot[2]]
    water_y = anchors[config['water_anchor_hash']]['Translate'][1]
    heading = pond['rotation'][1]
    dx, dz = math.sin(heading), math.cos(heading)
    run = (end[0] - shore[0]) * dx + (end[2] - shore[2]) * dz
    width, landing_run = config['width'], config['landing_run']
    if not 0. < landing_run < run:
        raise ValueError('The shed walkway needs room for both the approach and the landing')
    start = [end[0] - run * dx, water_y - config['water_entry_depth_m'], end[2] - run * dz]
    approach_span = (run - landing_run) / 2
    heights = [start[1], config['first_join_y'], end[1] - config['riser_m'], end[1]]
    yaw = heading - math.pi / 2
    native_rise = (profile['front'][1] - profile['back'][1]) * config['vertical_scale']
    placements = []
    for i, (low_y, high_y) in enumerate(zip(heights, heights[1:])):
        is_landing = i == 2
        distance = i * approach_span
        span = landing_run if is_landing else approach_span
        low_edge = [start[0] + distance * dx, low_y, start[2] + distance * dz]
        high_edge = [start[0] + (distance + span) * dx, high_y, start[2] + (distance + span) * dz]
        riser = config['riser_m'] if i else 0.
        roof_rise = high_y - low_y - riser
        pitch = math.atan2(roof_rise, span) - math.asin(native_rise / math.hypot(span, roof_rise))
        tread = {'x_span': [0., span], 'z_span': [-width / 2, width / 2],
                 'pitch_degrees': math.degrees(pitch), 'vertical_scale': config['vertical_scale'],
                 'start_y': low_edge[1] - 1e-8, 'top_y': high_edge[1]}
        (local_pos, local_rot, scale), fit = api.scene_experiments.roof_transform(bounds, profile, tread)
        position = api.local_offset([low_edge[0], 0., low_edge[2]], [0., yaw, 0.], local_pos)
        rotation = [local_rot[0], heading, 0.]
        label = name + f'_{i}'
        h = api.windmill_elevator.fresh_id(label, used)
        scene['Actors'].append({'Gyaml': name, 'Hash': h, 'Bakeable': False, 'Phive': {'Placement': {'ID': h}},
                                 'SRTHash': api.byml.U32(zlib.crc32(label.encode())), 'Translate': position,
                                 'Rotate': rotation, 'Scale': scale})
        placements.append({'hash': int(h), 'position': position, 'rotation': rotation, 'scale': scale, 'is_landing': is_landing,
                           'start': [low_edge[0], fit['roof_start_y'], low_edge[2]], 'end': high_edge})
    return output, {'actor': name, 'source_actor': source, 'start': start, 'end': end, 'width': width, 'landing_run': landing_run, 'heading': heading,
                    'collision_bounds': bounds, 'roof_profile': profile, 'water_y': water_y,
                    'placements': placements, 'native_mesh_dependencies': meshes,
                    'stair_hint_local': hint, 'estimated_stair_foot': stair_foot, 'endpoint_status': config['basis']}


def pond_terrace(config, radii, walk, scene, tables, resource, raw, api, used):
    name, source = 'LakeHyliaHousing_PondTerraceStone', config['source_actor']
    info = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == source)
    lo, hi = ([info[key][k] for k in 'XYZ'] for key in ('ModelAabbMin', 'ModelAabbMax'))
    output, bounds, meshes = make_runtime_actor(name, source, None, tables, resource, raw, api, radii,
                                                slab_bounds={'min': lo, 'max': hi})
    origin = walk['end']
    rotation = [0., walk['heading'], 0.]
    half = walk['width'] / 2
    outer = half + config['side_width_m']
    # Local +Z continues the wooden landing. Local +X points toward the
    # house. Both stone sections meet the wood along an edge in plan.
    run = config['corner_run_m']
    extension = [-half - config['outer_extension_m'], -half]
    runs = (('Corner', [-half, outer], [0., run]),
            ('AlongWall', [half, outer], [-walk['landing_run'], 0.]),
            ('Extension', extension, [0., run]),
            ('FrontExtension', extension, [-run, 0.]))
    placements, undersides = [], []
    srts = {a['SRTHash'] for a in scene['Actors'] if 'SRTHash' in a}
    inverted = [math.pi, walk['heading'], 0.]
    thickness = config['slab_thickness_m']
    for role, xs, zs in runs:
        nx = math.ceil((xs[1] - xs[0]) / (hi[0] - lo[0]))
        nz = math.ceil((zs[1] - zs[0]) / (hi[2] - lo[2]))
        for i in range(nx):
            for k in range(nz):
                # Narrow the tile beside the shed, keeping its wood-side edge.
                width_factor = config['shed_end_width_factor'] if role == 'AlongWall' and k == nz - 1 else 1.
                tile_x = [xs[0] + width_factor * (xs[1] - xs[0]) * j / nx for j in (i, i + 1)]
                tile_z = [zs[0] + (zs[1] - zs[0]) * j / nz for j in (k, k + 1)]
                scale = [(tile_x[1] - tile_x[0]) / (hi[0] - lo[0]),
                         thickness / (hi[1] - lo[1]),
                         (tile_z[1] - tile_z[0]) / (hi[2] - lo[2])]
                offset = [tile_x[0] - lo[0] * scale[0], -hi[1] * scale[1], tile_z[0] - lo[2] * scale[2]]
                position = api.local_offset(origin, rotation, offset)
                label = f'{name}_{role}_{i}_{k}'
                tile = place(scene, name, label, position, rotation, scale, used, srts, api)
                placements.append(dict(tile, role=role, x_span=tile_x, z_span=tile_z))
                # Match the top stone's footprint and put the textured face on the underside.
                under_offset = [offset[0], -thickness + lo[1] * scale[1], tile_z[1] + lo[2] * scale[2]]
                under_position = api.local_offset(origin, rotation, under_offset)
                under = place(scene, name, label + '_Underside', under_position, inverted, scale, used, srts, api)
                undersides.append(dict(under, tile_hash=tile['hash']))
    return output, {'actor': name, 'source_actor': source, 'origin': origin, 'rotation': rotation,
                    'collision_bounds': bounds, 'placements': placements, 'undersides': undersides,
                    'native_mesh_dependencies': meshes}
