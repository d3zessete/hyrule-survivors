"""Adult lake foundations, frontage lights, and lakeside props."""
import math

import lake_details
from lake_details import place

WALL = 'LakeHyliaHousing_PondFoundation'
CRATES = 'LakeHyliaHousing_LabCrates'
STORAGE = 'LakeHyliaHousing_LabStorage'
WAGON = 'LakeHyliaHousing_LabWagon'
CATCH_DECK = 'LakeHyliaHousing_PondCatchDeck'
DRESSING = {'emblem': 'LakeHyliaHousing_LabEmblem', 'shed': 'LakeHyliaHousing_LabCrateShed',
            'flags': 'LakeHyliaHousing_PondHouseFlag', 'tattered_flag': 'LakeHyliaHousing_PondTatteredFlag',
            'path': 'LakeHyliaHousing_PondFlagstone'}


def add_drawbridges(config, screen, lower_deck_top, radii, pond, scene, tables, resource, raw, api, used, srts):
    source = config['source_actor']
    info = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == source)
    lo = [info['ModelAabbMin'][k] for k in 'XYZ']
    hi = [info['ModelAabbMax'][k] for k in 'XYZ']
    # A_02 is the raised bridge. Its deck is on +Z and the chain assembly
    # extends back along -Z. Keep collision on the board side only.
    output, bounds, _ = lake_details.make_runtime_actor(
        WALL, source, None, tables, resource, raw, api, radii,
        slab_bounds={'min': [lo[0], lo[1], -.4], 'max': hi})
    dry_water, = [a for a in scene['Actors'] if a['Gyaml'] == 'Obj_LakeHrl_WaterPlane_A_04']
    bottom = dry_water['Translate'][1] - config['below_low_water_m']

    def panel(label, start, end, origin, heading, bottom, top, depth_scale):
        dx, dz = [b - a for a, b in zip(start, end)]
        yaw = math.atan2(-dz, dx)
        scale = [math.hypot(dx, dz) / (hi[0] - lo[0]), (top - bottom) / (hi[1] - lo[1]), depth_scale]
        bottom_center = [(start[0] + end[0]) / 2, bottom - origin[1], (start[1] + end[1]) / 2]
        base = api.local_offset(bottom_center, [0., yaw, 0.],
                                [-(lo[0] + hi[0]) / 2 * scale[0], -lo[1] * scale[1], -hi[2] * scale[2]])
        position = api.local_offset(origin, [0., heading, 0.], base)
        placement = place(scene, WALL, label, position, [0., heading + yaw, 0.], scale, used, srts, api)
        return dict(placement, span_xz=[start, end], top_y=top)

    origin, heading = pond['position'], pond['rotation'][1]
    panels = []
    join = config['deck_join']
    for run in config['runs']:
        start, end = run['start_xz'], run['end_xz']
        dx, dz = [b - a for a, b in zip(start, end)]
        top = origin[1] + run['top_offset_m']
        count = math.ceil(math.hypot(dx, dz) / config['maximum_panel_width_m'])
        # The runs turn around the houses. The local +Z face points outward.
        for i in range(count):
            start_tile, end_tile = [[start[0] + dx * u, start[1] + dz * u]
                                    for u in (i / count, (i + 1) / count)]
            panel_top = top
            if (run['id'], i) == (join['run'], join['panel']):
                end_tile[1] += join['back_extension_m']
                panel_top = lower_deck_top - join['below_surface_m']
            placement = panel(f'{WALL}_{run["id"]}_{i}', start_tile, end_tile, origin, heading,
                              bottom, panel_top, config['depth_scale'])
            panels.append(dict(placement, run=run['id']))
    foundations = {'actor': WALL, 'source_actor': source, 'runs': config['runs'], 'bottom_y': bottom,
                   'collision_bounds': bounds, 'panels': panels}
    lab = panel(f'{WALL}_LabScreen', screen['start_xz'], screen['end_xz'], [0., 0., 0.], 0.,
                screen['bottom_y'], screen['top_y'], screen['depth_scale'])
    return output, foundations, dict(lab, bottom_y=screen['bottom_y'])


def add_catch_decks(config, side_wall, lower_top, radii, pond, scene, tables, resource, raw, api, used, srts):
    source = config['source_actor']
    output, bounds, meshes = lake_details.make_runtime_actor(
        CATCH_DECK, source, source + '__Physical', tables, resource, raw, api, radii)
    origin, heading = pond['position'], pond['rotation'][1]

    def deck(label, x_span, z_span, top, vertical_scale, size_factor=1., yaw_degrees=0.):
        x, z = [(span[0] + span[1]) / 2 for span in (x_span, z_span)]
        x_span = [x + size_factor * (edge - x) for edge in x_span]
        z_span = [z + size_factor * (edge - z) for edge in z_span]
        local, rotation, scale = api.scene_experiments.inverted_transform(
            bounds, x_span, z_span, top - origin[1], vertical_scale * size_factor)
        yaw = math.radians(yaw_degrees)
        # Pivot about the deck centre to preserve the top height and wall join.
        local = api.local_offset([x, 0., z], [0., yaw, 0.], [local[0] - x, local[1], local[2] - z])
        position = api.local_offset(origin, [0., heading, 0.], local)
        rotation[1] += heading + yaw
        placement = place(scene, CATCH_DECK, label, position, rotation, scale, used, srts, api)
        return dict(placement, actor=CATCH_DECK, source_actor=source, x_span=x_span,
                    z_span=z_span, top_y=top, yaw_degrees=yaw_degrees, native_mesh_dependencies=meshes)

    wall_x, rear_z = side_wall['start_xz']
    front_x, front_z = side_wall['end_xz']
    if front_x != wall_x or front_z >= rear_z:
        raise ValueError('The decks need a side wall running from the rocks toward the front')
    start = config['right_outer_x']
    gap_start, gap_end = config['stair_opening_x_span']
    if not start < gap_start < gap_end < wall_x:
        raise ValueError('The stair opening must lie inside the lower deck')
    z_span = config['z_span']
    # The side wall meets the planks at the hinge. The native mesh bounds
    # extend further because the chains run behind that edge.
    chain_overhang = -(wall_x - gap_end) * bounds['Min']['Z'] / bounds['Max']['Z']
    end = wall_x + chain_overhang
    sections = [deck(f'{CATCH_DECK}_Lower_{index}', span, z_span, lower_top, config['vertical_scale'])
                for index, span in enumerate(([start, gap_start], [gap_end, end]))]
    lower = {'x_span': [start, end], 'z_span': z_span, 'top_y': lower_top, 'wall_join_x': wall_x,
             'stair_opening_x_span': [gap_start, gap_end], 'sections': sections}
    upper = config['upper']
    side = upper['side_extension_m']
    upper_x = [wall_x - upper['inset_m'] - side, wall_x + side]
    setback = upper['rock_setback_m']
    upper_z = [front_z + upper['front_trim_m'] + setback, rear_z + upper['back_extension_m'] + setback]
    upper_deck = deck(f'{CATCH_DECK}_Upper', upper_x, upper_z,
                      lower_top + upper['rise_above_lower_m'], upper['vertical_scale'],
                      upper['size_factor'], upper['tuck_yaw_degrees'])
    return output, lower, dict(upper_deck, wall_run=side_wall['id'])


def turn_shed_side_stone(terrace, walk, additions, api):
    tile, = [p for p in terrace['placements'] if p['role'] == 'AlongWall' and p['z_span'][0] == -walk['landing_run']]
    actor, = [a for a in additions if a['Hash'] == tile['hash']]
    underside, = [p['hash'] for p in terrace['undersides'] if p['tile_hash'] == tile['hash']]
    additions[:] = [a for a in additions if a['Hash'] != underside]
    bounds = terrace['collision_bounds']
    lo, hi = ([bounds[key][axis] for axis in 'XYZ'] for key in ('Min', 'Max'))
    origin = terrace['origin']
    bottom = walk['water_y'] - .5
    # The upward face becomes the left face along the final roof section.
    scale = [(origin[1] - bottom) / (hi[0] - lo[0]), tile['scale'][1], walk['landing_run'] / (hi[2] - lo[2])]
    side = walk['width'] / 2
    position = api.local_offset(origin, terrace['rotation'],
                                [side - lo[1] * scale[1], bottom - origin[1] + hi[0] * scale[0],
                                 -walk['landing_run'] - lo[2] * scale[2]])
    rotation = api.matrix_euler(api.matmul(api.euler_matrix(terrace['rotation']),
                                           api.euler_matrix([0., 0., -math.pi / 2])))
    actor.update(Translate=position, Rotate=rotation, Scale=scale)
    return {'child_hash': tile['hash'], 'underside_child_hash': underside,
            'position': position, 'rotation': rotation, 'scale': scale,
            'bottom_y': bottom, 'top_y': origin[1]}


def add_stair_landing(config, terrace, pond, scene, used, srts, api):
    name = terrace['actor']
    bounds = terrace['collision_bounds']
    lo, hi = ([bounds[key][axis] for axis in 'XYZ'] for key in ('Min', 'Max'))
    side = config['side_m']
    scale = [size / (b - a) for a, b, size in zip(lo, hi, (side, config['thickness_m'], side))]
    x, z = config['center_xz']
    top = config['top_y']
    origin = pond['position']
    local = [x - (lo[0] + hi[0]) * scale[0] / 2, top - origin[1] - hi[1] * scale[1],
             z - (lo[2] + hi[2]) * scale[2] / 2]
    rotation = terrace['rotation']
    position = api.local_offset(origin, rotation, local)
    placement = place(scene, name, f'{name}_StairLanding', position, rotation, scale, used, srts, api)
    height = config['guard_height_m']
    extension = config['guard_depth_extension_m']
    depth = config['thickness_m'] + 2 * extension
    guard_width = side - config['guard_stair_trim_m']
    guard_scale = [guard_width / (hi[0] - lo[0]), depth / (hi[1] - lo[1]), height / (hi[2] - lo[2])]
    # Pitch turns the stone's local Y thickness into pond-local Z depth.
    # Keep the same midpoint while extending toward both the front and rocks.
    rear_edge = z + side / 2 + extension
    # Keep the high-X end under the bridge and trim the low-X stair end.
    left_edge = x + side / 2
    guard_local = [left_edge - hi[0] * guard_scale[0], top - origin[1] - lo[2] * guard_scale[2],
                   rear_edge + lo[1] * guard_scale[1]]
    guard_position = api.local_offset(origin, rotation, guard_local)
    guard_rotation = api.matrix_euler(api.matmul(api.euler_matrix(rotation),
                                                 api.euler_matrix([-math.pi / 2, 0., 0.])))
    guard = place(scene, name, f'{name}_StairGuard', guard_position, guard_rotation, guard_scale, used, srts, api)
    return dict(placement, actor=name, guard=dict(guard, bottom_y=top, top_y=top + height,
                                                 x_span=[left_edge - guard_width, left_edge],
                                                 z_span=[rear_edge - depth, rear_edge]), **config)


def add_lab_crates(stacks, scene, tables, resource, raw, api, used, srts):
    source = 'Obj_LonLon_Obstacle_A_01'
    output, asset = api.static_props.make(CRATES, source, source + '__Physical', tables, resource, raw, api)
    model = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == source)
    placed = place_crate_stacks(stacks, scene, model, CRATES, used, srts, api)
    return output, dict(asset, placements=placed)


def add_lab_storage(config, house, scene, tables, resource, raw, api, used, srts):
    source = config['source_actor']
    native, = [a for a in api.byml.loads(raw(config['source_scene']))['Actors'] if a['Hash'] == config['source_hash']]
    if native['Gyaml'] != source:
        raise ValueError('Unexpected lab storage donor')
    output, asset = api.static_props.make(STORAGE, source, source + '__Physical', tables, resource, raw, api)
    model = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == source)
    local_heading = [0., math.radians(config['yaw_degrees']), 0.]
    scale = [1.] * 3
    local_bounds = api.market_groups.bounds(model, local_heading, scale, [0.] * 3, api)
    house_shape = house['collision_bounds']
    x = house_shape['Min']['X'] * house['scale'][0]
    z = house_shape['Max']['Z'] * house['scale'][2]
    ground = config['ground_y']
    bottom = ground - config['sink_m']
    center = [x - config['side_gap_m'] - local_bounds['max'][0],
              bottom - house['position'][1] - local_bounds['min'][1], z - local_bounds['max'][2]]
    position = api.local_offset(house['position'], house['rotation'], center)
    rotation = api.matrix_euler(api.matmul(api.euler_matrix(house['rotation']), api.euler_matrix(local_heading)))
    placed = place(scene, STORAGE, STORAGE, position, rotation, scale, used, srts, api)
    corner = api.local_offset(house['position'], house['rotation'], [x, ground - house['position'][1], z])
    return output, dict(asset, **placed, source_scene=config['source_scene'], source_hash=config['source_hash'],
                        house=house['id'], corner=corner, ground_y=ground, sink_m=config['sink_m'])


def place_crate_stacks(stacks, scene, model, prefix, used, srts, api):
    native_height = model['ModelAabbMax']['Y'] - model['ModelAabbMin']['Y']
    placed = []
    for stack in stacks:
        rotation = [0., math.radians(stack['yaw_degrees']), 0.]
        scale = stack.get('scale', 1.)
        if not isinstance(scale, list):
            scale = [scale] * 3
        height = native_height * scale[1]
        for level in range(stack['count']):
            bottom = stack['ground_y'] + (height - stack.get('overlap_m', 0.)) * level
            position = api.static_props.fit(model, stack['center_xz'], bottom, rotation, scale, api)
            placement = place(scene, CRATES, f'{prefix}_{stack["id"]}_{level}', position, rotation, scale, used, srts, api)
            placed.append(dict(placement, stack=stack['id'], bottom_y=bottom, top_y=bottom + height))
    return placed


def add_dressing(config, lake, crates, rise, scene, tables, resource, raw, api, used, srts):
    models = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    pond = lake['placements'][0]
    lanterns, = [group for group in lake['details']['outdoor_dressing']
                 if group['actor'] == 'LakeHyliaHousing_WallLantern']
    fixtures = {item['id']: item for item in lanterns['placements']}
    lamp_model = models[lanterns['source_actor']]
    output, reports = {}, {}
    for key, name in DRESSING.items():
        spec = config[key]
        source = spec['source_actor']
        native, = [actor for actor in api.byml.loads(raw(spec['source_scene']))['Actors']
                   if actor['Hash'] == spec['source_hash']]
        if native['Gyaml'] != source:
            raise ValueError(f'Unexpected lake dressing donor for {source}')
        files, asset = api.static_props.make(name, source, spec.get('shape'), tables, resource, raw, api,
                                             radii=lake['radii_m'])
        output.update(files)
        reports[key] = dict(asset, source_scene=spec['source_scene'], source_hash=spec['source_hash'], placements=[])

    def add(key, position, rotation, scale, **details):
        report = reports[key]
        name = report['actor']
        label = f'{name}_{len(report["placements"])}'
        placement = place(scene, name, label, position, rotation, scale, used, srts, api)
        report['placements'].append(dict(placement, **details))

    def mount(lantern):
        # The cloned lantern's mounting plane is at its model -X face.
        return api.local_offset(lantern['position'], lantern['rotation'], [lamp_model['ModelAabbMin']['X'], 0., 0.])

    emblem = config['emblem']
    lantern = fixtures[emblem['lantern']]
    x, y, z = mount(lantern)
    dx, dy, dz = emblem['center_offset']
    scale = [emblem['scale']] * 3
    rotation = [0., math.radians(emblem['yaw_degrees']), 0.]
    model = models[emblem['source_actor']]
    bounds = api.market_groups.bounds(model, rotation, scale, [0., 0., 0.], api)
    lo, hi = bounds['min'], bounds['max']
    position = [x + dx - (hi[0] + lo[0]) / 2, y + rise + dy - (hi[1] + lo[1]) / 2, z + dz - lo[2]]
    add('emblem', position, rotation, scale, lantern=emblem['lantern'], wall_z=z + dz, project='C')

    lamp_lo, lamp_hi = ('ModelAabbMin', 'ModelAabbMax')
    lamp_center = [(lamp_model[lamp_lo][axis] + lamp_model[lamp_hi][axis]) / 2 for axis in 'XYZ']
    center_dx = api.local_offset([0.] * 3, lantern['rotation'], lamp_center)[0]
    middle = x + dx - center_dx
    spacing = emblem['lantern_spacing_m']
    _, lamp_y, lamp_z = lantern['position']
    left = [middle - spacing, lamp_y + rise, lamp_z]
    right = [middle + spacing, lamp_y + rise, lamp_z]
    lamp_actor = lanterns['actor']
    left_lamp = place(scene, lamp_actor, f'{lamp_actor}/LabGreenGableLeft', left, lantern['rotation'],
                      lantern['scale'], used, srts, api)
    reports['emblem']['lab_lanterns'] = dict(left=left_lamp, right=right, source_hash=lantern['hash'],
                                               right_shift=right[0] - lantern['position'][0])

    position = api.local_offset(pond['position'], pond['rotation'], emblem['pond_center'])
    rotation = [0., pond['rotation'][1] + math.pi, 0.]
    lo, hi = (model['ModelAabb' + edge] for edge in ('Min', 'Max'))
    offset = [-(lo[axis] + hi[axis]) * emblem['scale'] / 2 for axis in 'XY'] + [-lo['Z'] * emblem['scale']]
    position = api.local_offset(position, rotation, offset)
    add('emblem', position, rotation, scale, project='D', wall_mount=emblem['pond_center'])

    shed = config['shed']
    crate = next(p for p in crates['placements'] if p['stack'] == shed['crate_stack'])
    crate_box = api.market_groups.bounds(models[crates['source_actor']], crate['rotation'], crate['scale'],
                                        crate['position'], api)
    _, _, z = crate['position']
    rotation = crate['rotation']
    scale = [shed['scale']] * 3
    model = models[shed['source_actor']]
    # Local -Z is the shed's rear. Seat it against the west crate face.
    half_depth = (model['ModelAabbMax']['Z'] - model['ModelAabbMin']['Z']) * scale[2] / 2
    front = crate_box['min'][0]
    position = api.static_props.fit(model, [front - half_depth, z], crate['bottom_y'], rotation, scale, api)
    add('shed', position, rotation, scale, crate_hash=crate['hash'], rear_x=front)

    flags = config['flags']
    lantern = fixtures[flags['lantern']]
    wall = mount(lantern)
    model = models[flags['source_actor']]
    rotation = [0., pond['rotation'][1] + math.radians(flags['yaw_degrees']), 0.]
    thickness = model['ModelAabbMax']['Z'] - model['ModelAabbMin']['Z']
    for dx, dy, dz in flags['offsets']:
        x, y, z = api.local_offset(wall, pond['rotation'], [dx, dy, dz - thickness / 2])
        position = api.static_props.fit(model, [x, z], y, rotation, [1.] * 3, api)
        add('flags', position, rotation, [1.] * 3, lantern=flags['lantern'])

    flag = config['tattered_flag']
    x, y, z = api.local_offset(pond['position'], pond['rotation'], flag['pond_offset'])
    rotation = [0., pond['rotation'][1] + math.radians(flag['yaw_degrees']), 0.]
    scale = [1.] * 3
    position = api.static_props.fit(models[flag['source_actor']], [x, z], y, rotation, scale, api)
    add('tattered_flag', position, rotation, scale)

    path = config['path']
    model = models[path['source_actor']]
    for x, height, z, yaw in path['tiles']:
        cx, ground, cz = api.local_offset(pond['position'], pond['rotation'], [x, height, z])
        rotation = [0., pond['rotation'][1] + math.radians(yaw), 0.]
        scale = [1.] * 3
        position = api.static_props.fit(model, [cx, cz], ground, rotation, scale, api)
        # Native Y=0 is the soil surface between stones.
        position[1] = ground - path['sink_m']
        add('path', position, rotation, scale, estimated_ground_y=ground)
    return output, reports


def add_lab_wagon(config, source_scene, scene, tables, resource, raw, api, used, srts):
    source = config['source_actor']
    donor, = [a for a in api.byml.loads(raw(source_scene))['Actors'] if a['Hash'] == config['source_hash']]
    if donor['Gyaml'] != source:
        raise ValueError(f'Unexpected Lon Lon Ranch wagon donor {donor["Gyaml"]}')
    output, asset = api.static_props.make(WAGON, source, source + '__Physical', tables, resource, raw, api)
    model = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == source)
    rotation, scale = [0., math.radians(config['yaw_degrees']), 0.], donor.get('Scale', [1., 1., 1.])
    position = api.static_props.fit(model, config['center_xz'], config['ground_y'], rotation, scale, api)
    placement = place(scene, WAGON, WAGON, position, rotation, scale, used, srts, api)
    return output, dict(asset, **placement, source_scene=source_scene, source_hash=config['source_hash'])


def deck_lights(pond, lower, upper, landing, height, api):
    origin, rotation = pond['position'], pond['rotation']
    lights = []
    decks = [(f'LowerDeck_{index}', deck, (.25, .75), 1.15)
             for index, deck in enumerate(lower['sections'])]
    decks.append(('UpperDeck', upper, (.2, .5, .8), height))
    for label, deck, columns, lift in decks:
        left, right = deck['x_span']
        front, back = deck['z_span']
        center = [(left + right) / 2, 0., (front + back) / 2]
        turn = [0., math.radians(deck['yaw_degrees']), 0.]
        for column, fraction in enumerate(columns):
            x = left + fraction * (right - left)
            for row, depth in enumerate((.23, .68)):
                z = front + depth * (back - front)
                offset = api.local_offset(center, turn, [x - center[0], deck['top_y'] + lift - origin[1], z - center[2]])
                position = api.local_offset(origin, rotation, offset)
                lights.append({'name': f'LakeHyliaHousing_{label}_{column}_{row}', 'position': position})

    x, z = landing['center_xz']
    for index, shift in enumerate((-2.2, 0., 2.2)):
        position = api.local_offset(origin, rotation, [x + shift, landing['top_y'] + height - origin[1], z])
        lights.append({'name': f'LakeHyliaHousing_StairLanding_{index}', 'position': position})
    return lights
