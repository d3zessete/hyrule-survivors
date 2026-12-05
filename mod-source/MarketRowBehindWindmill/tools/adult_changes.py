"""Apply adult-only placement adjustments to the generated overlays."""
import copy
import math
import zlib

import carpentry
import carpenter_construction as construction
import carpenter_flags as flags
import character_talk
import forest_temple_warp
import pedestal_quest


PINK_FLOWERS = 'LakeHyliaHousing_TerraceVaseFlower'
VASE_WISTERIA = 'LakeHyliaHousing_TerraceWisteria'
LAKE_LOGIC = 'Logic/HyruleField_LakeHylia_Adult_Prefab_4174.logic.module.ainb'


def actor(scene, name):
    match, = [item for item in scene['Actors'] if item['Gyaml'] == name]
    return match


def shift(position, delta):
    return [value + offset for value, offset in zip(position, delta, strict=True)]


def move_camp(scene, camp, role, position, rotation=None):
    placement = camp[role]
    item, = [a for a in scene['Actors'] if a['Hash'] == placement['hash']]
    item['Translate'] = placement['position'] = position
    if rotation is not None:
        item['Rotate'] = placement['rotation'] = rotation


def enable_lab_house_cameras(lake, houses, source_packs, resource, api):
    """Use the native house collision for cameras on the adult lab row."""
    meshes = lake['report']['lab_camera_meshes'] = {}
    for house in houses:
        actor = 'LakeHyliaHousing_' + house['id']
        path = f'Pack/Actor/{actor}.pack.zs'
        archive = api.zstool.Sarc(source_packs[path])
        members = {name: archive.read(name) for name in archive.names()}
        physics = api.paths(actor)
        body = api.byml.loads(members[physics['body']])
        # The copied flag body opts out of camera queries. The house's mesh,
        # placement and ordinary physics already match its native surfaces.
        if body.pop('EnableLayerHitMask', None) != 'FilterCamera':
            raise ValueError(f'Unexpected camera mask on {actor}')
        members[physics['body']] = api.byml.dumps(body)
        pack = api.zsmod.sarc_pack(members, like=source_packs[path])
        lake['maps'][path] = pack
        resource.need(path, len(pack) + 65536)
        shape = api.byml.loads(members[physics['shape']])
        meshes[actor] = dict(source_actor=house['source_actor'], source_hash=house['source_hash'],
                            shape=house['shape'], mesh=shape['PhshMesh'])


def place(scene, name, label, position, used, srts, api):
    from lake_details import place as place_prop
    return dict(place_prop(scene, name, label, position, [0.] * 3, [1.] * 3, used, srts, api), actor=name)


def trim_village_stone(stairs, closure, experiments, config, api):
    """Retire sheltered liners and refit contiguous panels in the adult maps."""
    placements = [*closure['placements'], *experiments['placements']]
    by_hash = {p['hash']: p for p in placements}
    lo, hi = stairs['local_collision_min'], stairs['local_collision_max']
    slab_depth = hi[1] - lo[1]
    approach = experiments['carpentry']['approach']
    ramp, = [p for p in placements if p['role'] == 'HouseRamp']
    floors = {'ApproachBridgeWallInner': min(approach['bridge_start'][1], approach['bridge_end'][1]),
              'EndingWallInner': approach['grass_exit_y'],
              'HouseRampSideInner': ramp['start_y']}
    enclosed = {'HouseCornerUnderside', 'HouseDeckUnderside', 'NorthEndBack', 'FrontSkirtBack'}
    liners = {}
    for tile in placements:
        role = tile['role']
        buried = (role in floors and
                  by_hash[tile['back_of']]['top_edge'][0][1] <= floors[role] - slab_depth)
        if role in enclosed or buried:
            liners.setdefault(role, []).append(tile['hash'])

    # Span the original north end wall plane with one outward-facing slab.
    north_tile, *north_extras = [tile for tile in closure['placements'] if tile['role'] == 'NorthEnd']
    west = closure['west_x']
    east = max(tile['position'][0] + hi[0] * tile['scale'][0] for tile in (north_tile, *north_extras))
    ground, top = closure['ground_y'], config['north_end_top_y']
    scale = [(east - west) / (hi[0] - lo[0]), north_tile['scale'][1], (top - ground) / (hi[2] - lo[2])]
    position = [west - lo[0] * scale[0], ground - lo[2] * scale[2], north_tile['position'][2]]
    north_removed = [tile['hash'] for tile in north_extras]
    north_run = {'role': 'NorthEnd', 'axis': 0, 'span_m': [west, east], 'removed': north_removed,
                 'tiles': [{'child_hash': north_tile['hash'], 'position': position, 'scale': scale}]}

    wall_roles = {'FrontSkirt', 'PlazaFoundation', 'UpperDeckFoundation',
                  'HouseCornerWall', 'HouseCornerSlopeWall', 'JettyPier', 'RopePillar', 'ElevatorHoistWall'}
    runs = {}
    for tile in placements:
        role = tile['role']
        if role not in wall_roles:
            continue
        axis = 0 if role in {'FrontSkirt', 'PlazaFoundation'} else 2
        rotation = tuple(tile['rotation'])
        matrix = api.euler_matrix(rotation)
        world_axis = max(range(3), key=lambda i: abs(matrix[i][axis]))
        sign = matrix[world_axis][axis]
        if not math.isclose(abs(sign), 1.):
            continue
        fixed_position = tuple(v for i, v in enumerate(tile['position']) if i != world_axis)
        scales = tuple(s for i, s in enumerate(tile['scale']) if i != axis)
        key = (role, axis, world_axis, sign, fixed_position, rotation, scales)
        runs.setdefault(key, []).append(tile)

    maximum = config['maximum_tile_span_m']
    removed = {h for group in liners.values() for h in group} | set(north_removed)
    wall_runs = [north_run]
    for (role, axis, world_axis, sign, *_), tiles in runs.items():
        if len(tiles) < 2:
            continue
        low, high = sorted((sign * lo[axis], sign * hi[axis]))
        column = []
        for tile in tiles:
            offset, scale = tile['position'][world_axis], tile['scale'][axis]
            column.append((offset + low * scale, offset + high * scale, tile))
        column.sort(key=lambda item: item[0])
        if any(abs(a[1] - b[0]) > 1e-6 for a, b in zip(column, column[1:])):
            continue
        start, end = column[0][0], column[-1][1]
        count = math.ceil((end - start) / maximum)
        if count >= len(column):
            continue
        span = (end - start) / count
        fitted = []
        for i, (_, _, tile) in enumerate(column[:count]):
            scale, position = tile['scale'].copy(), tile['position'].copy()
            scale[axis] = span / (high - low)
            position[world_axis] = start + i * span - low * scale[axis]
            fitted.append({'child_hash': tile['hash'], 'position': position, 'scale': scale})
        retired = [tile['hash'] for _, _, tile in column[count:]]
        removed.update(retired)
        wall_runs.append({'role': role, 'axis': world_axis, 'span_m': [start, end], 'removed': retired, 'tiles': fitted})

    return {'removed_child_hashes': sorted(removed), 'removed_liners': liners, 'wall_runs': wall_runs,
            'maximum_wall_tile_span_m': maximum}


def fill_stair_wall(scene, variant, stairs, experiments, used, srts, api):
    from lake_details import place as place_prop

    _, upper = [p for p in experiments['placements'] if p['role'] == 'GrassEntryStep']
    lo, hi = stairs['local_collision_min'], stairs['local_collision_max']
    asset = {'actor': stairs['actor'], 'collision_bounds': {'Min': dict(zip('XYZ', lo)),
                                                           'Max': dict(zip('XYZ', hi))}}
    placement_list = []

    def emit(stone, role, index, position, rotation, scale, **geometry):
        label = f'{variant}/{role}/{index}'
        placement = place_prop(scene, stone['actor'], label, position, rotation, scale, used, srts, api)
        scene['Actors'][-1]['Presence'] = construction.presence('A')
        placement_list.append(dict(placement, actor=stone['actor'], **geometry))
        return placement

    wall = carpentry.Carpenter(emit, asset, None, None, None, api)
    # Recess the face underneath the pad and tuck its stair end into the
    # sidewall thickness. The tread and bridge entrance stay clear.
    slab_depth = hi[1] - lo[1]
    z = upper['z_span'][0] - .015
    top = upper['surface_y'] - slab_depth
    left, right = upper['x_span']
    ground = experiments['carpentry']['approach']['wall_ground_y']
    wall.wall('StairLandingNorthWall', [left, top, z], [right, top, z], [0., 0., -1.], ground)
    return placement_list


def update_village(edition, config, variants, scene_path, banc_path, load, stairs, experiments, used, srts, api):
    byml = api.byml
    maps, report = edition['maps'], edition['report']
    warp_config = config['forest_temple_warp']
    warp_settings = dict(warp_config, pad_rotation=warp_config['outbound_pad_rotation'])
    warp_donor = forest_temple_warp.templates(warp_config, load, scene_path, banc_path)
    config = config['refresh']
    points = report['construction']['light_states']
    staged = report['construction']['placements']
    samples, steps, walls, warps = {}, {}, {}, {}
    prefix = character_talk.PREFIX
    barrel_lamp = prefix + 'MiddleDoorLamp'
    bench_fill = prefix + 'Detail_MilkBench'
    lamp_offsets = {prefix + name: delta for name, delta in config['landing_lamp_offsets'].items()}
    for variant in variants:
        static_path = scene_path(variant, 'Static')
        dynamic_path = scene_path(variant, 'Dynamic')
        static, dynamic = (byml.loads(maps[path]) for path in (static_path, dynamic_path))
        static_count, dynamic_count = len(static['Actors']), len(dynamic['Actors'])
        cluster, = [a for a in static['Actors'] if a['Gyaml'] == 'Land_Kakariko_Rock_A_01'
                    and a['SRTHash'] == config['windmill_rock_steps_srt']]
        if 'Presence' in cluster or not cluster['Bakeable']:
            raise ValueError(f'{variant} must retain its stock windmill rock steps')
        steps[variant] = int(cluster['Hash'])
        camp = report['carpenter_prototype']['placements'][variant]
        move_camp(dynamic, camp, 'carpenter', shift(camp['carpenter']['position'], config['carpenter_delta']),
                  [0., math.pi, 0.])
        for role in ('bonfire', 'bonfire_pot'):
            move_camp(dynamic, camp, role, shift(camp[role]['position'], config['bonfire_delta']))
        for name, delta in lamp_offsets.items():
            fixture = actor(dynamic, name)
            fixture['Translate'] = shift(fixture['Translate'], delta)
        lamp = actor(dynamic, barrel_lamp)
        lamp['Presence'] = construction.presence('A')
        staged[variant]['B'].remove(lamp['Hash'])
        staged[variant]['A'].append(int(lamp['Hash']))
        house = actor(dynamic, prefix + 'BackdropHouse')
        house['Translate'] = shift(house['Translate'], config['backdrop_delta'])
        samples[variant] = [place(dynamic, name, f'{variant}/SquareInspection/{name}', position,
                                  used, srts, api) for name, position in config['square_rocks'].items()]
        bench = actor(dynamic, prefix + 'StairBench')
        bench_position = shift(bench['Translate'], config['bench_fill_offset'])
        walls[variant] = fill_stair_wall(dynamic, variant, stairs, experiments, used, srts, api)
        staged[variant]['A'].extend(p['hash'] for p in walls[variant])
        params_path = banc_path(variant)
        params = byml.loads(maps[params_path]) if params_path in maps else load(params_path)
        warps[variant] = forest_temple_warp.place(warp_settings, warp_donor, variant, static, dynamic,
                                                 params, used, srts, api, flag=pedestal_quest.SECRETS['kakariko'])
        report['scenes'][variant][0]['added'] += len(static['Actors']) - static_count
        report['scenes'][variant][1]['added'] += len(dynamic['Actors']) - dynamic_count
        maps[static_path] = byml.dumps(static)
        maps[dynamic_path] = byml.dumps(dynamic)
        maps[params_path] = byml.dumps(params)

    # Copy the working white point from the lookout pillars.
    both = byml.loads(maps[construction.LIGHT_SCENES['AB']])
    original = both['GroupSetting']['DoorLight']['PlacementSetting']
    fill = copy.deepcopy(original[prefix + 'Detail_Pillar_0_0'])
    fill['Position'] = dict(zip('XYZ', bench_position, strict=True))
    fill['RandomHash'] = byml.U32(zlib.crc32(bench_fill.encode()))
    for state, path in construction.LIGHT_SCENES.items():
        scene = byml.loads(maps[path])
        emitters = scene['GroupSetting']['DoorLight']['PlacementSetting']
        if 'A' in state:
            emitters[bench_fill] = fill
            emitters[barrel_lamp] = copy.deepcopy(original[barrel_lamp])
        else:
            del emitters[barrel_lamp]
        for name, delta in lamp_offsets.items():
            if name in emitters:
                light = emitters[name]
                position = shift([light['Position'][axis] for axis in 'XYZ'], delta)
                light['Position'] = dict(zip('XYZ', position, strict=True))
        if 'B' in state:
            for name, light in emitters.items():
                if name.startswith(prefix + 'Backdrop_'):
                    pos = shift([light['Position'][axis] for axis in 'XYZ'], config['backdrop_delta'])
                    light['Position'] = dict(zip('XYZ', pos, strict=True))
        points[state]['added'] += {'A': 2, 'B': -1, 'AB': 1}[state]
        maps[path] = byml.dumps(scene)
    report['added_lights'] += 1
    report['square_inspection'] = samples
    report['windmill_rock_steps'] = steps
    report['milk_bench_fill'] = {'name': bench_fill, 'position': bench_position, 'project': 'A'}
    report['stair_wall_gap'] = walls
    report['forest_temple_warp'] = warps


def trim_lake_dressing(edition, config, lake, field, scene_path, api):
    maps, report = edition['maps'], edition['report']
    byml = api.byml
    path = scene_path(field, 'Dynamic')
    dynamic = byml.loads(maps[path])
    old = {group['actor'].removeprefix('LakeHyliaHousing_'): group['placements']
           for group in lake['details']['outdoor_dressing']}
    retired = {asset: {p['id']: p['hash'] for p in old[asset] if p['id'] in names}
               for asset, names in config.items()}
    if any(retired[asset].keys() != set(names) for asset, names in config.items()):
        raise ValueError('Unexpected lake placements in the adult dressing retirement list')
    removed = set()
    for group in retired.values():
        for child_hash in group.values():
            api.windmill_elevator.fresh_id(f'{path}/{child_hash}', removed)
    for key in ('tattered_flag', 'path'):
        group = report['dressing'].pop(key)
        removed.update(p['hash'] for p in group['placements'])
        del maps[f'Pack/Actor/{group["actor"]}.pack.zs']
    dynamic['Actors'] = [a for a in dynamic['Actors'] if a['Hash'] not in removed]
    projects = report['construction']['placements'][field]
    if not removed.issubset(projects['C'] + projects['D']):
        raise ValueError('Expected only staged lake placements to be removed')
    for project, ids in projects.items():
        projects[project] = [actor_id for actor_id in ids if actor_id not in removed]
    maps[path] = byml.dumps(dynamic)
    report['scenes'][field][0]['added'] -= len(removed)
    report['retired_outdoor_dressing'] = retired
    edition['replace'].update(f'Pack/Actor/LakeHyliaHousing_{name}.pack.zs'
                              for name, placements in retired.items() if len(placements) == len(old[name]))

    lanterns = report['lighting']['lantern']['lights']
    retired_lights = {f'LakeHyliaHousing_Lantern_{name}' for name in config['WallLantern']}
    lanterns[:] = [light for light in lanterns if light['name'] not in retired_lights]
    for state, light_path in construction.LAKE_LIGHT_SCENES.items():
        if 'C' not in state:
            continue
        scene = byml.loads(maps[light_path])
        emitters = scene['GroupSetting']['DoorLight']['PlacementSetting']
        for name in retired_lights:
            del emitters[name]
        maps[light_path] = byml.dumps(scene)
        report['construction']['light_states'][state]['added'] -= len(retired_lights)
    report['added_lights'] -= len(retired_lights)


def replace_vase_flowers(edition, config, lake, field, shared, resource, raw, scene_path, api):
    byml, fmt = api.byml, api.fmt
    source = config['source_actor']
    donor, = [a for a in byml.loads(raw(config['source_scene']))['Actors']
              if a['Hash'] == config['source_hash'] and a['Gyaml'] == source]
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    files, asset = api.static_props.make(VASE_WISTERIA, donor['Gyaml'], None, tables, resource, raw, api,
                                        radii=lake['radii_m'])
    maps = edition['maps']
    maps.update(files)
    path = scene_path(field, 'Dynamic')
    scene = byml.loads(maps[path])
    actors = {actor['Hash']: actor for actor in scene['Actors'] if actor['Gyaml'] == PINK_FLOWERS}
    archived, = [group for group in lake['details']['outdoor_dressing'] if group['actor'] == PINK_FLOWERS]
    placements = []
    for flower in archived['placements']:
        if flower['id'] not in config['scales']:
            continue
        actor = actors[api.windmill_elevator.fresh_id(f'{path}/{flower["hash"]}', set())]
        bounds = api.market_groups.bounds(models[archived['source_actor']], actor['Rotate'], actor['Scale'],
                                          actor['Translate'], api)
        center = [(bounds['min'][axis] + bounds['max'][axis]) / 2 for axis in (0, 2)]
        rotation = [math.pi, actor['Rotate'][1], 0.]
        scale = [config['scales'][flower['id']]] * 3
        position = api.static_props.fit(models[source], center, bounds['min'][1], rotation, scale, api)
        actor.update(Gyaml=VASE_WISTERIA, Translate=position, Rotate=rotation, Scale=scale)
        placements.append(dict(id=flower['id'], hash=int(actor['Hash']), source_placement=flower['hash'],
                               position=position, rotation=rotation, scale=scale))
    if len(placements) == len(actors):
        edition['replace'].add(f'Pack/Actor/{PINK_FLOWERS}.pack.zs')
    maps[path] = byml.dumps(scene)
    edition['report']['vase_wisteria'] = dict(asset, source_scene=config['source_scene'], source_hash=config['source_hash'],
                                             placements=placements)
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data


def refit_lab_wagon(edition, config, field, shared, scene_path, api):
    maps, report = edition['maps'], edition['report']
    path = scene_path(field, 'Dynamic')
    scene = api.byml.loads(maps[path])
    wagon = report['lab_wagon']
    model = next(row for row in api.byml.loads(shared[api.fmt.ACTORINFO])
                 if row['__RowId'] == wagon['source_actor'])
    rotation = [0., math.radians(config['yaw_degrees'] + config['turn_degrees']), 0.]
    position = api.static_props.fit(model, config['center_xz'], config['ground_y'] + config['raise_m'],
                                    rotation, wagon['scale'], api)
    move_camp(scene, report, 'lab_wagon', position, rotation)
    maps[path] = api.byml.dumps(scene)


def add_lake_carpenter_nook(edition, config, lake, field, shared, resource, scene_path, raw, api):
    from farore_well import identity
    from lake_details import place as place_prop

    byml = api.byml
    maps, report = edition['maps'], edition['report']
    tables = {path: byml.loads(shared[path]) for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    tent = config['tent']
    donor, = [a for a in byml.loads(raw(tent['source_scene']))['Actors'] if a['Hash'] == tent['source_hash']]
    if donor['Gyaml'] != tent['source_actor']:
        raise ValueError('Unexpected Gerudo archery tent donor')
    name = 'LakeHyliaHousing_CarpenterTent'
    files, asset = api.static_props.make(name, donor['Gyaml'], tent['shape'], tables, resource, raw, api,
                                        radii=lake['radii_m'])
    maps.update(files)
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data
    terrace = lake['details']['pond_terrace']
    site = config['site']
    origin, heading = site['position'], [0., math.radians(site['yaw_degrees']), 0.]
    bounds = terrace['collision_bounds']
    lo, hi = ([bounds[edge][axis] for axis in 'XYZ'] for edge in ('Min', 'Max'))

    static_path, dynamic_path = (scene_path(field, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (byml.loads(maps[path]) for path in (static_path, dynamic_path))
    used, srts = identity((static, dynamic))
    before = len(dynamic['Actors'])

    def platform(role):
        settings = config['platforms'][role]
        x, y, z = settings['at']
        width, thickness, depth = settings['size']
        scale = [size / (b - a) for size, a, b in zip(settings['size'], lo, hi, strict=True)]
        center = api.local_offset(origin, heading, [x, y, z])
        position = api.local_offset(center, heading, [-(lo[0] + hi[0]) * scale[0] / 2, -hi[1] * scale[1],
                                                     -(lo[2] + hi[2]) * scale[2] / 2])
        stone = terrace['actor']
        placement = place_prop(dynamic, stone, f'{field}/PondCarpenter/{role}', position, heading, scale, used, srts, api)
        return dict(placement, actor=stone, center=center, top_y=center[1], bottom_y=center[1] - thickness,
                    x_span=[x - width / 2, x + width / 2], z_span=[z - depth / 2, z + depth / 2])

    camp = report['carpenter_prototype']['placements'][field]
    presence = next(a['Presence'] for a in dynamic['Actors'] if a['Hash'] == camp['carpenter']['hash'])
    floors = {}
    for role in ('seat', 'step', 'tent_base'):
        floors[role] = platform(role)
        dynamic['Actors'][-1]['Presence'] = presence

    sitter = config['carpenter']
    x, y, z = api.local_offset(origin, heading, sitter['at'])
    seat_y = floors[sitter['support']]['top_y'] + (y - origin[1])
    yaw = heading[1] + math.radians(sitter['yaw_degrees'])
    move_camp(dynamic, camp, 'carpenter', [x, seat_y, z], [0., yaw, 0.])

    base = floors['tent_base']
    position = api.static_props.fit(models[donor['Gyaml']], base['center'][::2], base['top_y'],
                                    heading, tent['scale'], api)
    shelter = place_prop(dynamic, name, f'{field}/PondCarpenter/Tent', position, heading,
                         tent['scale'], used, srts, api)
    dynamic['Actors'][-1]['Presence'] = presence
    shelter.update(asset, source_scene=tent['source_scene'], source_hash=tent['source_hash'],
                   support='tent_base')

    pond = lake['placements'][0]
    hearth = api.local_offset(pond['position'], pond['rotation'], config['cauldron']['at'])
    porch_presence = construction.presence('D')
    porch_actors = report['construction']['placements'][field]['D']
    for role, offset in (('bonfire', 0.), ('bonfire_pot', -.08)):
        prop = camp[role]
        position = api.static_props.fit(models[prop['actor']], hearth[::2], hearth[1] + offset,
                                        pond['rotation'], prop['scale'], api)
        move_camp(dynamic, camp, role, position, pond['rotation'])
        next(actor for actor in dynamic['Actors'] if actor['Hash'] == prop['hash'])['Presence'] = porch_presence
        prop['flag'] = porch_presence['FlagName']
        porch_actors.append(prop['hash'])

    props = {}
    for role, item in config['props'].items():
        name = item['actor']
        support = item['support']
        x, y, z = api.local_offset(origin, heading, item['at'])
        bottom = floors[support]['top_y'] + (y - origin[1])
        scale = [item['scale']] * 3
        position = api.static_props.fit(models[name], [x, z], bottom, heading, scale, api)
        placed = place_prop(dynamic, name, f'{field}/PondCarpenter/{role}', position,
                            heading, scale, used, srts, api)
        dynamic['Actors'][-1]['Presence'] = presence
        props[role] = dict(placed, actor=name, support=support, bottom_y=bottom)
    report['scenes'][field][0]['added'] += len(dynamic['Actors']) - before
    maps[dynamic_path] = byml.dumps(dynamic)

    report['carpenter_nook'] = {
        'site': {'rock_hash': site['rock_hash'], 'position': origin, 'rotation': heading},
        'stone_source': terrace['source_actor'],
        'seat': floors['seat'],
        'step': floors['step'],
        'tent_base': floors['tent_base'],
        'tent': shelter,
        'cauldron': {'position': hearth, 'project': 'D'},
        'props': props,
        'pedestal': {'position': api.local_offset(origin, heading, config['pedestal']['at']),
                     'rotation': heading},
    }


def remove_waystone_tektites(static, actor_hashes, stock):
    from ainb import AINB

    targets = [a for a in static['Actors'] if a['Hash'] in actor_hashes and a['Gyaml'] == 'Enemy_Tektite_Blue']
    group, = [g for g in static['AiGroups'] if any(r['Reference'] in actor_hashes for r in g['References'])]
    bindings = [r for r in group['References'] if r['Reference'] in actor_hashes]
    if (len(targets) != len(actor_hashes) or len(bindings) != len(actor_hashes)
            or group['Logic'].split('/')[-1] + 'b' != LAKE_LOGIC.split('/')[-1]):
        raise ValueError('Unexpected Tektite placements or prefab beside the waystone')
    graph = AINB.from_binary(stock).as_dict()
    nodes = graph['Nodes']
    false_template = next(n for n in nodes if n['Name'] == 'OperateAND')
    for binding in bindings:
        enemy, = [n for n in nodes if n['Name'] == 'ActorLogicEnemyTektite'
                  and any(v['Name'] == 'InstanceName' and v['Default Value'] == binding['Id']
                          for v in n['Properties']['String'])]
        index = enemy['Node Index']
        if any(index in n['Queries'] or any(p.get('Node Index') == index
                                           for links in n['Plugs'].values() for p in links) for n in nodes):
            raise ValueError('A removed Tektite is referenced by other lake logic')
        # Drop the actor binding while preserving the node indices used by the prefab.
        disabled = copy.deepcopy(false_template)
        disabled.update({'Node Index': index, 'GUID': enemy['GUID'], 'Queries': [], 'Plugs': {}})
        disabled['Parameters']['Inputs']['Bool'][0].update(
            {'Node Index': -1, 'Default Value': False, 'Flags': ['Uses Default']})
        nodes[index] = disabled
    binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
    if AINB.from_binary(binary).as_dict() != graph:
        raise ValueError('The lake prefab failed its round-trip check')
    static['Actors'] = [a for a in static['Actors'] if a['Hash'] not in actor_hashes]
    group['References'] = [r for r in group['References'] if r['Reference'] not in actor_hashes]
    for key in ('FarDeleteGroups', 'SimultaneousGroups'):
        if key in static:
            static[key] = [[member for member in members if member not in actor_hashes] for members in static[key]]
    return binary


def update_lake(edition, config, field, scene_path, resource, raw, api, *, waystone_tektites):
    byml = api.byml
    maps, report = edition['maps'], edition['report']
    dynamic_path = scene_path(field, 'Dynamic')
    static_path = scene_path(field, 'Static')
    dynamic, static = (byml.loads(maps[path]) for path in (dynamic_path, static_path))
    soldier = actor(dynamic, 'LakeHyliaHousing_WoundedSoldier')
    soldier_report = report['wounded_soldier']
    start = shift(soldier_report['position'], config['soldier_delta'])
    lab, = [a for a in dynamic['Actors'] if a['Hash'] == config['lab_landmark_hash']
            and a['Gyaml'] == 'Land_LakeHrl_HouseOutside_A_01']
    target = lab['Translate']
    dx, dz = target[0] - start[0], target[2] - start[2]
    ratio = config['soldier_lab_shift_m'] / math.hypot(dx, dz)
    soldier['Translate'] = soldier_report['position'] = shift(start, [dx * ratio, 0., dz * ratio])
    soldier_report['lab_shift'] = {'from': start, 'landmark_hash': int(lab['Hash']),
                                   'distance_m': config['soldier_lab_shift_m']}

    original = raw(LAKE_LOGIC)
    maps[LAKE_LOGIC] = remove_waystone_tektites(static, set(waystone_tektites), original)
    resource.need(LAKE_LOGIC, len(maps[LAKE_LOGIC]) + max(8192, resource.get(LAKE_LOGIC) - len(original)))
    next(info for info in report['scenes'][field] if info['path'] == static_path)[
        'removed_stock_actor_hashes'].extend(waystone_tektites)
    tektite_presence = pedestal_quest.presence(flags.LOADED['C'], negated=True)
    nearby = [h for h in config['lab_tektite_hashes'] if h not in waystone_tektites]
    for target_hash in nearby:
        tektite, = [a for a in static['Actors']
                    if a['Hash'] == target_hash and a['Gyaml'] == 'Enemy_Tektite_Blue']
        if 'Presence' in tektite:
            raise ValueError(f'Lab Tektite {target_hash} already has a presence condition')
        tektite['Presence'] = tektite_presence
    report['lab_tektites'] = {'hashes': nearby, 'presence': tektite_presence, 'removed_waystone_tektites': waystone_tektites,
                              'waystone_logic': LAKE_LOGIC}
    maps[dynamic_path], maps[static_path] = byml.dumps(dynamic), byml.dumps(static)
