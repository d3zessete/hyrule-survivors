"""Fit furniture and hanging props to the hall and its covered courtyard."""
import math

import farore_well
from lake_details import place


def tile_wall(scene, label, span, inside, floor, columns, model, ids, api, *, pitch=-math.pi / 2):
    from pond_playarea import FLOOR

    width, thickness, height = (model['ModelAabbMax'][axis] - model['ModelAabbMin'][axis] for axis in 'XYZ')
    left, right = span
    column_pitch = (right - left) / columns
    seam_overlap = .02
    factor = (column_pitch + seam_overlap) / width
    scale = [factor] * 3
    row_pitch = height * factor - seam_overlap
    outside = inside + math.copysign(thickness * factor - seam_overlap, -pitch)
    walls = []
    for face, z, angle in (('Inside', inside, pitch), ('Outside', outside, -pitch)):
        rotation = [angle, 0., 0.]
        for row in range(2):
            bottom = floor - .05 + row * row_pitch
            for column in range(columns):
                center = [left + (column + .5) * column_pitch, z]
                position = api.static_props.fit(model, center, bottom, rotation, scale, api)
                item = place(scene, FLOOR, f'{label}/{face}/{row}/{column}', position, rotation, scale, *ids, api)
                walls.append(dict(item, face=face, row=row, column=column,
                                  bounds=api.market_groups.bounds(model, rotation, scale, position, api)))
    return walls


def add(scenes, area, config, maps, shared, resource, raw, api, *, storage_floor):
    from pond_playarea import FLOOR, FLOOR_SOURCE, LAMP, SCENERY

    byml, fmt = api.byml, api.fmt
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    stock_scenes = {}
    assets = {}
    hall_static, hall = scenes
    ids = farore_well.identity(scenes)

    def donor(item, source):
        path = item['source_scene']
        if path not in stock_scenes:
            stock_scenes[path] = {actor['Hash']: actor['Gyaml'] for actor in byml.loads(raw(path))['Actors']}
        if stock_scenes[path].get(item['source_hash']) != source:
            raise ValueError(f'Unexpected furnishing donor {source} in {path}')
        return {key: item[key] for key in ('source_scene', 'source_hash')}

    def place_furnishing(item, group, floor=None, *, label_suffix=''):
        source = item['source_actor']
        origin = donor(item, source)
        rotation = [math.radians(item.get('pitch', 0.)), math.radians(item.get('yaw', 0.)), 0.]
        scale = item.get('scale', [1.] * 3)
        model = models[source]
        if floor is None:
            # The Hammer Hall lamp already has a private pack. The smaller
            # lamp and dried flowers keep their native pre-actor renderers.
            name = LAMP if source == SCENERY[LAMP][0] else source
            asset = dict(actor=name, source_actor=source, beam_underside_y=item['beam_underside_y'])
            height = (model['ModelAabbMax']['Y'] - model['ModelAabbMin']['Y']) * scale[1]
            bottom = item['beam_underside_y'] + .02 - height
        else:
            name = 'LakeHyliaHousing_Furnishing_' + source
            if source not in assets:
                shape = item.get('collision_shape', source + '__Physical')
                files, assets[source] = api.static_props.make(name, source, shape, tables, resource, raw, api)
                maps.update(files)
            asset = assets[source]
            bottom = floor + item.get('base_offset', 0.)
        position = api.static_props.fit(model, item['center_xz'], bottom, rotation, scale, api)
        placement = place(hall, name, f'{area}/{group}/{source}{label_suffix}', position, rotation, scale, *ids, api)
        bounds = api.market_groups.bounds(model, rotation, scale, position, api)
        return dict(asset, **origin, **placement, bounds=bounds)

    floor, = [actor['Translate'][1] for actor in hall_static['Actors'] if actor['Hash'] == config['plateau_floor_anchor']]
    bedroom = config['bedroom']
    tile = models[FLOOR_SOURCE]
    width, thickness, height = (tile['ModelAabbMax'][axis] - tile['ModelAabbMin'][axis] for axis in 'XYZ')
    walls = tile_wall(hall, f'{area}/Bedroom/YardArches', bedroom['yard_arch_x_span'], bedroom['yard_arch_z'],
                      floor, bedroom['wall_panels'], tile, ids, api)
    seam_overlap = .02
    window = config['window_cover']
    cover_scale = [window['width_m'] / width, window['thickness_m'] / thickness, window['height_m'] / height]
    window_cover = []
    # The lower hall grille looks toward -Z. Offset the oversized stone so the opening crops its edge.
    x, z = window['center_xz']
    for face, pitch, depth in (('Inside', math.pi / 2, z),
                               ('Outside', -math.pi / 2, z - window['thickness_m'] + seam_overlap)):
        rotation = [pitch, 0., 0.]
        position = api.static_props.fit(tile, [x, depth], window['bottom_y'], rotation, cover_scale, api)
        item = place(hall, FLOOR, f'{area}/LowerHallWindow/{face}', position, rotation, cover_scale, *ids, api)
        window_cover.append(dict(item, face=face, bounds=api.market_groups.bounds(tile, rotation, cover_scale, position, api)))
    beds = [place_furnishing(item, 'Beds', floor, label_suffix=f'/{i}') for i, item in enumerate(config['beds'])]
    carpet = place_furnishing(config['carpet'], 'Carpet', floor)
    bedroom_carpets = [place_furnishing(dict(config['carpet'], **item), 'BedroomCarpets', floor, label_suffix=f'/{i}')
                       for i, item in enumerate(config['bedroom_carpets'])]
    table = place_furnishing(config['table'], 'Table', floor)
    seating = [place_furnishing(item, 'Seating', floor + .028, label_suffix=f'/{i}')
               for i, item in enumerate(config['seating'])]
    floors = {'lower': storage_floor, 'upper': floor}
    sides = [dict(place_furnishing(item, 'SideFurnishings', floors[item['level']], label_suffix=f'/{i}'),
                  level=item['level']) for i, item in enumerate(config['side_furnishings'])]
    serving = config['serving']
    surfaces = {}
    for name, settings in serving['surfaces'].items():
        stand = table
        yaw = settings.get('yaw', 0.)
        if 'model' in settings:
            item = dict(serving['models'][settings['model']], center_xz=settings['center_xz'], yaw=yaw)
            stand = place_furnishing(item, f'Serving/{name}', floors[settings['level']])
        lo, hi = (stand['bounds'][key] for key in ('min', 'max'))
        center = [(lo[axis] + hi[axis]) / 2 for axis in (0, 2)]
        height = lo[1] + settings['top_m']
        dishes = []
        for i, spec in enumerate(settings['dishes']):
            x, z = spec['offset_xz']
            position = api.local_offset([center[0], 0., center[1]], [0., math.radians(yaw), 0.], [x, 0., z])[::2]
            item = dict(serving['models'][spec['model']], center_xz=position,
                        base_offset=spec.get('base_offset', 0.), yaw=yaw + spec.get('yaw', 0.))
            dish = place_furnishing(item, f'Serving/{name}', height, label_suffix=f'/{i}')
            dishes.append(dict(dish, support_hash=stand['hash'], surface_y=height))
        surfaces[name] = dict(placement=stand, center_xz=center, surface_y=height, dishes=dishes)
    ceiling = [place_furnishing(item, 'Ceiling', label_suffix=f'/{i}') for i, item in enumerate(config['ceiling'])]
    herbs = config['herbs']
    for cluster in herbs['clusters']:
        x, z = cluster['center_xz']
        turn = [0., math.radians(cluster['yaw']), 0.]
        for i, bundle in enumerate(herbs['bundles']):
            dx, dz = bundle['offset_xz']
            center = api.local_offset([x, 0., z], turn, [dx, 0., dz])[::2]
            item = dict(herbs['sources'][bundle['source']], center_xz=center,
                        beam_underside_y=cluster['beam_underside_y'] - bundle['drop_m'],
                        yaw=cluster['yaw'] + bundle['yaw'])
            prop = place_furnishing(item, 'Herbs', label_suffix=f'/{cluster["id"]}/{i}')
            ceiling.append(dict(prop, cluster=cluster['id']))
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data
    return dict(bedroom=dict(beds=beds, carpets=bedroom_carpets, floor_y=floor, walls=walls, footprint=bedroom),
                upstairs_carpet=carpet, table=table, seating=seating, side_furnishings=sides, ceiling=ceiling,
                serving=surfaces, window_cover=window_cover)
