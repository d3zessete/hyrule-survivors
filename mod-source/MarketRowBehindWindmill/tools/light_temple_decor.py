"""Fit the ceremonial furnishings to the measured Forest Temple shells."""
import math

import character_idle
import character_talk as talk
import pond_playarea


ACTORS = {role: f'LightTemple_{role}' for role in (
    'Arch', 'Shaft', 'Chandelier', 'Sconce', 'GalleryColumn', 'ColumnStitch', 'Banner', 'GalleryRail',
    'ColumnShelf', 'RingSeamStone',
    'CorridorPainting', 'PortraitBlocker', 'SagePortraitHint', 'ImpaPortraitHint', 'RauruPortraitHint')}
PORTRAIT = 'LightTemple_CorridorPortrait'
SAGE_HINT = ACTORS['SagePortraitHint']
IMPA_HINT = ACTORS['ImpaPortraitHint']
RAURU_HINT = ACTORS['RauruPortraitHint']
HINT_ACTORS = (SAGE_HINT, IMPA_HINT, RAURU_HINT)
HINT_BY_SAGE = {'Impa': IMPA_HINT, 'Rauru': RAURU_HINT}
HINT_RADIUS = 1.6
# The room repeats hundreds of these fixed bodies and rigid models. Reserve
# extra space over the donor heap without multiplying a 2 MiB cushion.
REPEATED_PROP_HEADROOM = 512 * 1024
HINT_TEXT = {
    'en': "This floor hides two false memories.\nUse Nayru's Love to change age\nand explore as a child and an adult.",
    'de': 'Hier sind zwei falsche Erinnerungen.\nNutze Nayrus Umarmung und erkunde\ndie Ebene in beiden Altersstufen.',
    'fr': 'Deux faux souvenirs se cachent ici.\nGrâce à l’amour de Nayru, explore\ncet étage enfant et adulte.',
    'es': 'Esta planta oculta dos recuerdos falsos.\nUsa el amor de Nayru para explorarla\ncomo niño y como adulto.',
    'it': 'Qui si celano due falsi ricordi.\nUsa l’amore di Nayru per esplorare\nil piano da bambino e da adulto.',
}
IMPA_HINT_TEXT = {
    'en': "Press both switches at the same\ntime. Use Nayru's Love, and I can\nhold one down for you.",
    'de': 'Beide Schalter müssen zugleich\ngedrückt sein. Mit Nayrus Umarmung\nkann ich einen für dich halten.',
    'fr': 'Appuie sur les deux interrupteurs\nen même temps. Avec l’Amour de Nayru,\nje peux en maintenir un enfoncé.',
    'es': 'Mantén pulsados ambos interruptores\na la vez. Con el Amor de Nayru,\npuedo mantener uno pulsado por ti.',
    'it': 'Tieni premuti entrambi gli interruttori\ninsieme. Con l’Amore di Nayru,\nposso tenerne premuto uno per te.',
    'ja': '両方のスイッチを同時に押すのよ。\nネールの愛を使えば、私が片方を\n押さえてあげるわ。',
    'ko': '두 스위치를 동시에 눌러야 해.\n넬의 사랑을 쓰면 하나는 내가\n계속 눌러 줄게.',
    'nl': "Druk beide schakelaars tegelijk in.\nGebruik Nayru's liefde, dan kan ik\ner eentje voor je ingedrukt houden.",
    'pl': 'Wciśnij oba przełączniki jednocześnie.\nUżyj zaklęcia „Miłość Nayru”.\nPrzytrzymam wtedy jeden z nich.',
    'pt': 'Pressione os dois interruptores ao\nmesmo tempo. Use o Amor de Nayru\ne eu seguro um deles para você.',
    'ru': 'Нажми оба переключателя одновременно.\nИспользуй «Любовь Нейру»,\nи я помогу удержать один из них.',
    'zh': '两个开关必须同时按下。\n用娜如之爱吧，我可以帮你\n按住其中一个开关。',
    'TWzh': '兩個開關必須同時按下。\n用娜如之愛吧，我可以幫你\n按住其中一個開關。',
}
RAURU_HINT_TEXT = {
    'en': 'One must stop. One must connect.\nUse my help.',
    'de': 'Einer muss stoppen. Einer muss\nsein Ziel erreichen. Ruf mich.',
    'fr': 'L’un doit s’arrêter. L’autre doit\natteindre sa cible. Appelle-moi.',
    'es': 'Uno debe detenerse. El otro debe\nllegar. Pide mi ayuda.',
    'it': 'Uno deve fermarsi. L’altro deve\nraggiungere il bersaglio. Chiamami.',
}
POINT_PATH = 'System/GameGraphics/LocationalLightPointSetting/{}.game__gfx__LocationalLightPointSetting.bgyml'
TAPESTRY_MODEL = 'Obj_TapestryChallengeMenu_Static'
LANTERN_POINT = POINT_PATH.format('LightTemple_LanternGold')
SKY_POINT = POINT_PATH.format('LightTemple_StainedGlass')
UNDERFLOOR_POINT = POINT_PATH.format('LightTemple_UnderfloorFill')
POINTS = (LANTERN_POINT, SKY_POINT, UNDERFLOOR_POINT)
SPOT_PATH = 'System/GameGraphics/LocationalLightSpotSetting/{}.game__gfx__LocationalLightSpotSetting.bgyml'
TAPESTRY_SPOT = SPOT_PATH.format('LightTemple_TapestrySpot')
CORNER_RAY_SCENE = 'ForestTemple'
CORNER_RAY_EMITTER = 'As_Room17_Floor_01'


def portrait_actor(subject):
    return PORTRAIT if subject == 'IronKnuckle' else PORTRAIT + subject


def messages(language, *, locale=None):
    hint = {'Hint': HINT_TEXT.get(language, HINT_TEXT['en'])}
    impa = IMPA_HINT_TEXT.get(locale, IMPA_HINT_TEXT.get(language, IMPA_HINT_TEXT['en']))
    return {
        SAGE_HINT: hint,
        IMPA_HINT: {'Hint': impa},
        RAURU_HINT: {**hint, 'RauruHint': RAURU_HINT_TEXT.get(language, RAURU_HINT_TEXT['en'])},
    }


def compile_assets(destination):
    from pond_round import system_speaker

    for actor, cards in messages('en').items():
        pond_playarea.compile_door(actor, destination, tuple(cards), system_speaker, check=True)


def arrival_spot(area):
    return SPOT_PATH.format(area + '_ArrivalSpot')


def corner_spot(name):
    return SPOT_PATH.format(f'LightTemple_{name}Spot')


def place_camera_blockers(scene, area, config, forest, floor, entrance_y, used, srts, api):
    from community_hall import place_camera_walls

    walls = place_camera_walls(scene, config['wall_panels'], used, srts, api, scene=area)

    edges = config['stair_edges']

    def line_panels(prefix, points):
        bottom = edges['bottom_y']
        depth = edges['depth_m']
        for index, ((ax, az), (bx, bz)) in enumerate(zip(points, points[1:]), 1):
            length = math.hypot(bx - ax, bz - az)
            half = length / 2 + depth / 2
            rotation = [0., math.atan2(az - bz, bx - ax), 0.]
            midpoint = [(ax + bx) / 2, bottom, (az + bz) / 2]
            name = f'{prefix}{index}'
            bounds = [[-half, 0., -depth / 2], [half, entrance_y - bottom, depth / 2]]
            wall = place_camera_walls(scene, {name: bounds}, used, srts, api, scene=area,
                                      frame=(midpoint, rotation))[name]
            walls[name] = dict(wall, edge_xz=[[ax, az], [bx, bz]])

    # Leave both traces open toward the corridor. Native rail corners guide
    # the inner trace and the wall-sconce faces guide the outer trace.
    line_panels('StairOuter', edges['outer_xz'])
    rail = [forest[key]['Translate'][::2] for key in edges['core_corner_hashes']]
    line_panels('StairCore', rail)

    # Each panel spans the wall between two openings in the former rotating
    # ring. Keep the passage axes clear for the camera to follow through.
    x, y, z = floor['center']
    ring = config['ring']
    radius = ring['radius_m']
    doorway = math.asin(ring['clear_width_m'] / (2. * radius))
    half_span = radius * math.tan(math.pi / 8. - doorway)
    bounds = [[-half_span, 0., 0.], [half_span, ring['height_m'], ring['depth_m']]]
    for index in range(8):
        yaw = (index + .5) * math.tau / 8.
        origin = [x + radius * math.sin(yaw), y - .15, z + radius * math.cos(yaw)]
        name = f'RoundRing{index + 1}'
        walls.update(place_camera_walls(scene, {name: bounds}, used, srts, api, scene=area,
                                        frame=(origin, [0., yaw, 0.])))
    return walls


def place_ring_backing(scene, area, ring, floor, model, forest, used, srts, api):
    from lake_details import place

    x, y, z = floor['center']
    config = ring['seam_backing']
    span_x, span_z = (model['ModelAabbMax'][axis] - model['ModelAabbMin'][axis] for axis in 'XZ')
    scale = [config['width_m'] / span_x, 1., ring['height_m'] / span_z]
    panels = []
    # Match the native trim at each ring joint and recess the slab toward the alcove.
    for trim_hash in config['trim_hashes']:
        trim = forest[trim_hash]
        if trim['Gyaml'] != 'Land_ForestTemple_Pillar_A_01':
            raise ValueError('Unexpected ring seam trim donor')
        tx, _, tz = trim['Translate']
        yaw = math.atan2(tx - x, tz - z)
        center = api.local_offset(trim['Translate'], [0., yaw, 0.], [0., 0., config['recess_m']])[::2]
        # Present the slab's top face to the room and close the view from the alcove side.
        for face, pitch in (('Room', -math.pi / 2.), ('Alcove', math.pi / 2.)):
            rotation = [pitch, yaw, 0.]
            position = api.static_props.fit(model, center, y - .15, rotation, scale, api)
            panel = place(scene, ACTORS['RingSeamStone'], f'{area}/RingSeam/{trim_hash}/{face}',
                          position, rotation, scale, used, srts, api)
            panels.append(dict(panel, trim_hash=trim_hash, face=face, center_xz=center))
    return panels


def prepare(config, maps, tables, resource, raw, api, radii):
    from community_hall import PLAYER_WALL, PLAYER_WALL_SHAPE, runtime_air_wall
    from light_temple_encounters import FOREST, SIDE_ROOM_WALL_HASH

    donors = {}
    assets = {}
    for role, spec in config['assets'].items():
        source = spec['actor']
        path = spec['source_scene']
        if path not in donors:
            donors[path] = {a['Hash']: a for a in api.byml.loads(raw(path))['Actors']}
        placements = [donors[path][key] for key in spec['hashes']]
        if any(a['Gyaml'] != source for a in placements):
            raise ValueError(f'Unexpected {role} donor in {path}')
        shape = source + '__Physical' if spec.get('physical') else None
        asset = dict(source_actor=source, collision_shape=shape, source_scene=path,
                     source_hashes=spec['hashes'], native=placements)
        budget = {'instance_headroom': REPEATED_PROP_HEADROOM} if role in ('GalleryColumn', 'ColumnStitch') else {}
        files, details = api.static_props.make(ACTORS[role], source, shape, tables, resource, raw, api,
                                              radii=spec.get('radii', radii), **budget)
        maps.update(files)
        asset.update(details)
        if role == 'CorridorPainting':
            subjects = [spec for floor in config['corridor_painting']['floors'].values() for spec in floor]
            subjects.extend(config['sage_painting']['floors'].values())
            if len({spec['id'] for spec in subjects}) != len(subjects):
                raise ValueError('Each portrait must have a unique subject ID')
            asset['portraits'] = {subject['id']: prepare_portrait(subject, maps, tables, resource, raw, api, spec['radii'])
                                  for subject in subjects}
        assets[role] = asset

    wall = donors[FOREST][SIDE_ROOM_WALL_HASH]
    if wall['Gyaml'] != PLAYER_WALL:
        raise ValueError('Unexpected portrait blocker donor')
    actor = ACTORS['PortraitBlocker']
    maps.update(runtime_air_wall(actor, PLAYER_WALL, PLAYER_WALL_SHAPE, tables, resource, raw, api,
                                 hit_mask='HitOnlyPlayer'))
    assets['PortraitBlocker'] = dict(actor=actor, source_actor=PLAYER_WALL, source_scene=FOREST,
                                    source_hash=SIDE_ROOM_WALL_HASH, collision_shape=PLAYER_WALL_SHAPE)
    for hint in HINT_ACTORS:
        prepare_hint(hint, PLAYER_WALL, config['assets']['CorridorPainting']['radii'], maps, tables, resource, raw, api)

    fill = config['underfloor_fill']
    for path, name, kelvin, intensity, radius in (
            (LANTERN_POINT, 'Temple lanterns', 3050., 8., .85),
            (SKY_POINT, 'Temple stained glass', 8100., 3.5, 1.8),
            (UNDERFLOOR_POINT, 'Temple underfloor fill', fill['temperature_k'], fill['intensity'], fill['source_radius_m'])):
        maps[path] = api.byml.dumps(dict(Name=name, Intensity=intensity, SourceRadius=radius, IsEnableExposure=False,
                                       IsUseColorTemperature=True, ColorTemperature=kelvin))
        resource.need(path, len(maps[path]) + 8192)
    return assets


def prepare_hint(actor, source, radii, maps, tables, resource, raw, api):
    from fairy_waystone import bind_root

    output, _ = api.static_props.make(actor, source, None, tables, resource, raw, api, radii=radii)
    path, = output
    pack = api.zstool.Sarc(output[path])
    files = {name: pack.read(name) for name in pack.names()}
    actor_path = api.fmt.actor_path(actor)
    root = api.byml.loads(files[actor_path])
    components = root['Components']
    files.pop(components.pop('ModelInfoRef')[1:])
    talk.bind_actor(actor, files, root, resource, raw, api, check=True)
    client_path = f'Attention/ClientParam/{actor}_Check.game__attention__ClientParam.bgyml'
    client = api.byml.loads(files[client_path])
    for probe in client['CheckList']:
        fan = probe['CheckTypeAreaFan']
        if fan['AttentionFanRadius']:
            fan.update(AttentionFanRadius=HINT_RADIUS, AttentionFanAngle=120., IsEnableYRotation=True,
                       IsAngleCheckIgnoreWhileLockOn=False, IsIgnoreClientSize=True)
        probe['CheckLine']['Offset']['Y'] = .45
    files[client_path] = api.byml.dumps(client)
    bind_root(actor, files, components, resource, api)
    files[actor_path] = api.byml.dumps(root)
    maps[path] = api.zsmod.sarc_pack(files)
    for item in (actor_path, client_path):
        resource.need(item, max(resource.get(item), len(files[item]) + 8192))
    resource.need(path, len(maps[path]) + 65536)


def prepare_portrait(spec, maps, tables, resource, raw, api, radii):
    from ainb import AINB
    from lake_talk import make_speaker

    source = spec['actor']
    details = dict(source_actor=source, subject=spec['id'])
    if 'source_scene' in spec:
        scene, source_hash = spec['source_scene'], spec['source_hash']
        donor, = [actor for actor in api.byml.loads(raw(scene))['Actors'] if actor['Hash'] == source_hash]
        if donor['Gyaml'] != source:
            raise ValueError('Unexpected portrait donor')
        details.update(source_hash=source_hash, source_scene=scene)
    animation = None
    if project := spec.get('animation_project'):
        animation = (spec.get('animation_asset', f'AS/{project}.root.asb'), project)
        details['source_animation'] = animation[0] + '.zs'
    actor = portrait_actor(spec['id'])
    idle = spec['idle']
    clip = spec.get('direct_clip')
    details['animation_command'] = idle
    if clip:
        details['animation_path'] = f'AS/{actor}.root.asb.zs'
    compiled = {f'AI/{actor}.root.ainb': AINB.from_dict(character_idle.graph(idle)).to_binary()}
    output = make_speaker(actor, source, None, idle, compiled, tables, resource, raw, api,
                          passive=True, animation_override=animation, ambient_clip=clip)
    if material := spec.get('material_source'):
        # Use the Fire Keese dictionary model's fire material without its
        # dictionary pose, the live actor's burn component, or combat AI.
        material_pack = api.zstool.Sarc(raw(f'Pack/Actor/{material}.pack.zs'))
        material_root = api.byml.loads(material_pack.read(api.fmt.actor_path(material)))
        material_model = material_root['Components']['ModelInfoRef'][1:]
        variations = [variant for variant in api.byml.loads(material_pack.read(material_model))['ModelVariationAnims']
                      if variant['Fmab'].endswith('.fmab')]
        path = f'Pack/Actor/{actor}.pack.zs'
        pack = api.zstool.Sarc(output[path])
        files = {name: pack.read(name) for name in pack.names()}
        model_path = api.paths(actor)['model']
        model = api.byml.loads(files[model_path])
        files[model_path] = api.byml.dumps(dict(model, ModelVariationAnims=variations))
        output[path] = api.zsmod.sarc_pack(files)
        resource.need(model_path, max(resource.get(model_path), len(files[model_path]) + 8192))
        resource.need(path, len(output[path]) + 65536)
        details['material_source'] = material
    maps.update(output)
    info = next(row for row in reversed(tables[api.fmt.ACTORINFO]) if row['__RowId'] == actor)
    info.update({axis.title() + 'Radius': limit for axis, limit in radii.items()})
    return details


def place(dynamic, area, config, assets, models, forest, used, srts, api, *, ceiling):
    from community_hall import place_barrier
    from lake_adult import DRESSING
    from lake_details import place as place_actor
    from light_temple_puzzle import EMBLEM

    props = {}
    lanterns = []
    skylights = []

    def add(role, actor, position, rotation, scale):
        group = props.setdefault(role, [])
        label = f'{area}/Decor/{role}/{len(group)}'
        placed = place_actor(dynamic, actor, label, position, rotation, scale, used, srts, api)
        group.append(dict(placed, actor=actor))
        return label

    column_model = models[assets['GalleryColumn']['source_actor']]
    column_actor = ACTORS['GalleryColumn']
    model_height = column_model['ModelAabbMax']['Y'] - column_model['ModelAabbMin']['Y']
    stack = config['gallery_column_stack']
    offsets = stack['offset_fractions']
    visible_height = offsets[-1] + 1. - stack['concealed_top_fraction']
    stitch = config['column_stitches']
    sun_crest = config['sun_crests']
    stitch_model = models[assets['ColumnStitch']['source_actor']]
    stitch_spans = [stitch_model['ModelAabbMax'][axis] - stitch_model['ModelAabbMin'][axis] for axis in 'XYZ']
    column_width, column_depth = (column_model['ModelAabbMax'][axis] - column_model['ModelAabbMin'][axis]
                                  for axis in 'XZ')
    turn_on_face = api.euler_matrix([0., math.pi, 0.])

    def column_base(role, x, y, z, yaw, scale_xz, top, *, right=False):
        width, depth = scale_xz
        scale = [width, (top - y) / (visible_height * model_height), depth]
        rotation = [0., yaw, 0.]
        position = api.static_props.fit(column_model, [x, z], y, rotation, scale, api)
        add(role, column_actor, position, rotation, scale)
        base = props[role][-1]
        if right:
            base['mirror_stitches'] = True
        return base

    def stack_columns(role):
        bases = tuple(props[role])
        # The inverted sections overlap the neighboring capitals. The last
        # upright section tucks its capital into the ceiling.
        for base in bases:
            x, y, z = base['position']
            height = model_height * base['scale'][1]
            for level, offset in enumerate(offsets[1:], 1):
                rotation = [math.pi if level % 2 else 0., base['rotation'][1], 0.]
                position = api.static_props.fit(column_model, [x, z], y + offset * height, rotation, base['scale'], api)
                add(role, column_actor, position, rotation, base['scale'])
                props[role][-1].update(base=base['hash'], stack_level=level)
            # Roll the pedestal face a quarter turn so local X, which has
            # the flat ends, runs vertically. Local Y still faces outward.
            cover_height = height * stitch['height_fraction']
            width, depth = column_width * base['scale'][0], column_depth * base['scale'][2]
            for level in range(0, len(offsets) - 1, 2):
                band = y + (offsets[level] + stitch['band_fraction']) * height
                for face, (across, normal) in enumerate(((width, depth), (depth, width)) * 2):
                    yaw = base['rotation'][1] + face * math.pi / 2.
                    rotation = [yaw + math.pi / 2., 0., math.pi / 2.]
                    # Local Y points out of the pillar. A half turn about
                    # that axis flips the motif within the visible face.
                    if base.get('mirror_stitches'):
                        rotation = api.matrix_euler(api.matmul(api.euler_matrix(rotation), turn_on_face))
                    thickness = normal * stitch['thickness_fraction']
                    scale = [cover_height / stitch_spans[0], thickness / stitch_spans[1],
                             stitch['width_fraction'] * across / stitch_spans[2]]
                    distance = (normal * stitch['face_fraction'] - thickness) / 2.
                    center = api.local_offset([x, 0., z], [0., yaw, 0.], [0., 0., distance])
                    position = api.static_props.fit(stitch_model, center[::2], band - cover_height / 2.,
                                                    rotation, scale, api)
                    add('ColumnStitch', ACTORS['ColumnStitch'], position, rotation, scale)
                    cover = props['ColumnStitch'][-1]
                    cover.update(pillar=base['hash'], joint_level=level, face=face)
                    emblem_rotation = [0., yaw, 0.]
                    emblem_position = api.local_offset([x, band, z], emblem_rotation,
                                                       [0., 0., normal / 2. + sun_crest['face_offset_m']])
                    add('SunCrest', EMBLEM, emblem_position, emblem_rotation, [sun_crest['scale']] * 3)
                    props['SunCrest'][-1].update(pillar=base['hash'], stitch=cover['hash'])
        return bases

    for role in ('Arch', 'Shaft', 'Chandelier'):
        for original in assets[role]['native']:
            position = original['Translate']
            rotation = original.get('Rotate', [0.] * 3)
            label = add(role, ACTORS[role], position, rotation, original.get('Scale', [1.] * 3))
            if role == 'Chandelier':
                lanterns.append(dict(name=label, position=api.local_offset(position, rotation, [0., -2.98, 0.])))

    seam = config['seam']
    inner, outer = seam['side_x']
    front, back = seam['depth_z']
    floor, seam_ceiling = (seam[key] for key in ('floor_y', 'ceiling_y'))
    tile = models[pond_playarea.FLOOR_SOURCE]
    spans = [tile['ModelAabbMax'][axis] - tile['ModelAabbMin'][axis] for axis in 'XYZ']
    # Rotate the existing solid stone slabs upright to close the two returns.
    seam_size = (outer - inner, back - front, seam_ceiling - floor)
    seam_scale = [size / span for size, span in zip(seam_size, spans, strict=True)]
    for side in (-1, 1):
        heading = [math.pi / 2, side * math.pi / 2 - math.pi / 2, 0.]
        mid = [side * (outer + inner) / 2, (front + back) / 2]
        position = api.static_props.fit(tile, mid, floor, heading, seam_scale, api)
        add('StoneReturn', pond_playarea.FLOOR, position, heading, seam_scale)

    crest = DRESSING['emblem']
    for z, yaw in ((-39.29, 0.), (-42.77, math.pi)):
        rotation = [0., yaw, 0.]
        scale = [.77] * 3
        position = api.static_props.fit(models[crest], [0., z], seam['crest_y'], rotation, scale, api)
        add('Crest', crest, position, rotation, scale)

    fit = config['side_columns']
    column_bases = []
    column_hashes = {}
    for index, fixture in enumerate(fit['fixtures']):
        x, z = fixture['xz']
        y = fit['floor_y']
        column_bases.append((x, y, z))
        for side in fixture.get('sides', (-1, 1)):
            base = column_base('SideColumn', side * x, y, z, -side * math.pi / 2, fit['scale_xz'], fit['top_y'],
                               right=side in fixture.get('right_sides', ()))
            column_hashes[index, side] = base['hash']
    stack_columns('SideColumn')

    corridor = config['corridor_columns']
    # The descent approaches the frames looking along +Z, with -X on the right.
    for doorway in corridor['doorways']:
        x, z = doorway['xz']
        for side in (-1, 1):
            column_base('CorridorColumn', side * x, corridor['floor_y'], z, -side * math.pi / 2,
                        corridor['scale_xz'], doorway['top_y'], right=side < 0)
    stack_columns('CorridorColumn')

    for fixture in config['banners']:
        x, y, z = fixture['at']
        scale = fixture['scale']
        for side in (-1, 1):
            rotation = [0., -side * math.pi / 2, 0.]
            position = api.static_props.fit(models[assets['Banner']['source_actor']], [side * x, z], y, rotation, scale, api)
            add('Banner', ACTORS['Banner'], position, rotation, scale)

    for fixture in config['sconces']:
        column = fixture.get('column')
        if column is None:
            x, y, z = fixture['at']
            facing = -1.
        else:
            x, y, z = column_bases[column]
            x += fit['lantern_mount_radius_m']
            y += fixture['height_m']
            facing = 1.
        size = fixture['scale']
        for side in (-1, 1):
            rotation = [0., facing * side * math.pi / 2, 0.]
            mount = [side * x, y, z]
            label = add('Sconce', ACTORS['Sconce'], mount, rotation, [size] * 3)
            if column is not None:
                props['Sconce'][-1]['column'] = column_hashes[column, side]
            bulb = api.local_offset(mount, rotation, [0., .33 * size, .58 * size])
            lanterns.append(dict(name=label, position=bulb))

    def hang_portrait(portrait, painting, mount, rotation, wall_axis, wall_side, base_y, *, sage=False):
        role = 'SagePainting' if sage else 'CorridorPainting'
        asset = assets['CorridorPainting']
        model = models[asset['source_actor']]
        scale = [portrait.get('frame_scale', painting['scale'])] * 3
        back = model['ModelAabbMin']['Z'] * scale[2]
        center_y = (model['ModelAabbMin']['Y'] + model['ModelAabbMax']['Y']) / 2
        position = api.local_offset(mount, rotation, [0., -center_y * scale[1], painting['wall_gap_m'] - back])
        add(role, ACTORS['CorridorPainting'], position, rotation, scale)
        props[role][-1].update(source_actor=asset['source_actor'], source_scene=asset['source_scene'],
                               source_hash=asset['source_hashes'][0], collision_shape=asset['collision_shape'])
        subject = asset['portraits'][portrait['id']]
        figure = models[subject['source_actor']]
        frame_width, frame_height = [scale[i] * (model['ModelAabbMax'][axis] - model['ModelAabbMin'][axis])
                                     for i, axis in enumerate('XY')]
        face_up = portrait.get('forward_axis') == 'Y'
        display_axes = 'XZY' if face_up else 'XYZ'
        width, height, depth = [figure['ModelAabbMax'][axis] - figure['ModelAabbMin'][axis]
                                for axis in display_axes]
        size = min(.79 * frame_width / width, .80 * frame_height / height, 3.2 if sage else 1.8)
        thickness = min(size * .17, .24 / depth)
        default_scale = [size, thickness, size] if face_up else [size, size, thickness]
        figure_scale = portrait.get('scale', default_scale)
        figure_scale = [axis * portrait.get('figure_scale_factor', 1.) for axis in figure_scale]
        pitch = math.pi / 2 if face_up else 0.
        posed = api.market_groups.bounds(figure, [pitch, 0., 0.], figure_scale, [0.] * 3, api)
        figure_center_x = (posed['min'][0] + posed['max'][0]) / 2
        figure_center_y = (posed['min'][1] + posed['max'][1]) / 2
        figure_rotation = [pitch, rotation[1], rotation[2]]
        # Center the shallow relief in front of the painted surface.
        front = model['ModelAabbMax']['Z'] * scale[2]
        inset = api.local_offset(position, rotation, [-figure_center_x, -figure_center_y,
                                                      front - posed['min'][2] + .015])
        relief_role = 'SagePortrait' if sage else 'CorridorPortrait'
        add(relief_role, portrait_actor(portrait['id']), inset, figure_rotation, figure_scale)
        props[relief_role][-1].update(subject)
        frame = api.market_groups.bounds(model, rotation, scale, position, api)
        relief = api.market_groups.bounds(figure, figure_rotation, figure_scale, inset, api)
        low = [min(a, b) - .08 for a, b in zip(frame['min'], relief['min'], strict=True)]
        high = [max(a, b) + .08 for a, b in zip(frame['max'], relief['max'], strict=True)]
        low[1] = base_y - .08
        outer = high if wall_side > 0 else low
        outer[wall_axis] = mount[wall_axis] + wall_side * .02
        blocker_role = 'SagePortraitBlocker' if sage else 'PortraitBlocker'
        label = f'{area}/Decor/{blocker_role}/{portrait["id"]}'
        blocker = place_barrier(dynamic, ACTORS['PortraitBlocker'], label, (low, high), used, srts, api)
        props.setdefault(blocker_role, []).append({**blocker, **assets['PortraitBlocker']})
        lanterns.append(dict(name=f'{area}/{role}Light/{portrait["id"]}',
                             position=api.local_offset(position, rotation, [0., .4, .8])))
        if sage:
            # Put the interaction on the walkable floor in front of the relief
            # so the new physical blocker cannot occlude the Check prompt.
            hint = HINT_BY_SAGE.get(portrait['id'], SAGE_HINT)
            add('SagePortraitHint', hint, [mount[0], base_y + .05, low[2] - .08], rotation, [1.] * 3)
            props['SagePortraitHint'][-1].update(painting_hash=props[role][-1]['hash'],
                                                 event=talk.event_name(hint), check_radius_m=HINT_RADIUS)

    walls = config['camera_blockers']['wall_panels']
    painting = config['corridor_painting']
    for default_slot, portrait in zip(painting['slots'], painting['floors'][area], strict=True):
        slot = portrait.get('slot', default_slot)
        lo, hi = walls[slot['wall']]
        side = math.copysign(1., lo[0] + hi[0])
        mount = [lo[0] if side > 0 else hi[0], floor + painting['center_height_m'], slot['center_z']]
        hang_portrait(portrait, painting, mount, [0., -side * math.pi / 2, 0.], 0, side, floor)

    painting = config['sage_painting']
    lo, hi = walls[painting['wall']]
    side_floor = painting['floor_y']
    mount = [(lo[0] + hi[0]) / 2, side_floor + painting['center_height_m'], lo[2]]
    hang_portrait(painting['floors'][area], painting, mount, [0., math.pi, 0.], 2, 1, side_floor, sage=True)

    gallery_center_z = config['rails']['center_xz'][1]
    for fixture in config['gallery_columns']:
        x, y, z = fixture['at']
        for side in (-1, 1):
            column_base('GalleryColumn', side * x, y, z, -side * math.pi / 2,
                        fixture['scale_xz'], ceiling['underside_y'], right=side * (z - gallery_center_z) > 0.)
    bases = stack_columns('GalleryColumn')

    # Mirror the first corridor pair across the two faces of the stock arch.
    arch_asset = assets['Arch']
    arch, = arch_asset['native']
    arch_bounds = api.market_groups.bounds(models[arch_asset['source_actor']], arch.get('Rotate', [0.] * 3),
                                            arch.get('Scale', [1.] * 3), arch['Translate'], api)
    first = corridor['doorways'][0]
    x, z = first['xz']
    before_arch = arch_bounds['min'][2] + arch_bounds['max'][2] - z
    for side in (-1, 1):
        column_base('LandingColumn', side * x, corridor['floor_y'], before_arch, -side * math.pi / 2,
                    corridor['scale_xz'], first['top_y'], right=side < 0)
    stack_columns('LandingColumn')

    rails = config['rails']
    shelf_model = models[assets['ColumnShelf']['source_actor']]
    shelves = config['column_shelves']
    for side in (-1, 1):
        rotation = [0., side * math.pi / 2, 0.]
        pair = [column for column in bases if side * column['position'][0] > 0]
        shelf, bounds = fit_shelf(pair, column_model, shelf_model, rotation, side, shelves, api)
        add('ColumnShelf', ACTORS['ColumnShelf'], *shelf)
        props['ColumnShelf'][-1].update(pillars=[column['hash'] for column in pair], world_bounds=bounds)

    cx, cz = rails['center_xz']
    model = models[assets['GalleryRail']['source_actor']]
    width = model['ModelAabbMax']['X'] - model['ModelAabbMin']['X']
    for source_hash in rails['source_hashes']:
        x, _, z = forest[source_hash]['Translate']
        yaw = math.atan2(cx - x, cz - z)
        rotation = [0., yaw, 0.]
        end = math.hypot(cx - x, cz - z) * math.tan(math.pi / 6) + rails['corner_overlap_m']
        if source_hash == rails['stairs_edge']:
            gap = rails['stairs_gap_m'] / 2
            spans = ((-end, -gap), (gap, end))
        else:
            near = end / 3
            overlap = rails['panel_overlap_m'] / 2
            spans = ((-end, -near + overlap), (-near - overlap, near + overlap), (near - overlap, end))
        for lo, hi in spans:
            xz = api.local_offset([x, 0., z], rotation, [(lo + hi) / 2, 0., .16])[::2]
            scale = [(hi - lo) / width, .81, 1.]
            position = api.static_props.fit(model, xz, rails['floor_y'] - .16, rotation, scale, api)
            add('GalleryRail', ACTORS['GalleryRail'], position, rotation, scale)
            props['GalleryRail'][-1].update(source_edge=source_hash, span=[lo, hi])

    for i, position in enumerate(config['skylights']):
        skylights.append(dict(name=f'{area}/StainedGlass/{i}', position=position))
    groups = (dict(setting=LANTERN_POINT, lights=lanterns), dict(setting=SKY_POINT, lights=skylights))
    return dict(placements=props, lights=groups, seam=seam), groups


def fit_shelf(pair, column_model, shelf_model, rotation, side, config, api):
    bounds = api.market_groups.bounds
    if len(pair) != 2:
        raise ValueError(f'Expected two gallery pillars on side {side}')
    bases = [bounds(column_model, column['rotation'], column['scale'], column['position'], api) for column in pair]
    radii = [side * bound[edge][0] for bound in bases for edge in ('min', 'max')]
    inner, outer = min(radii) - config['inboard_m'], max(radii) + config['outboard_m']
    z0, z1 = min(bound['min'][2] for bound in bases), max(bound['max'][2] for bound in bases)
    lo, hi = (shelf_model['ModelAabb' + edge] for edge in ('Min', 'Max'))
    factor = max((outer - inner) / (hi['Z'] - lo['Z']), (z1 - z0) / (hi['X'] - lo['X']))
    scale = [factor] * 3
    top = min(bound['min'][1] for bound in bases) + config['overlap_m']
    floor = top - (hi['Y'] - lo['Y']) * factor
    center = [side * (inner + outer) / 2., (z0 + z1) / 2.]
    position = api.static_props.fit(shelf_model, center, floor, rotation, scale, api)
    return (position, rotation, scale), bounds(shelf_model, rotation, scale, position, api)


def ceiling_layout(config, room, model, floor, api):
    shell = api.market_groups.bounds(model, room.get('Rotate', [0.] * 3),
                                     room.get('Scale', [1.] * 3), room['Translate'], api)
    low, high = shell['min'], shell['max']
    padding = config['wall_overlap_m']
    x, z = config['opening_center_xz']
    half_x, half_z = (size / 2. for size in config['opening_size_xz'])
    opening_x, opening_z = [x - half_x, x + half_x], [z - half_z, z + half_z]
    span_x, span_z = [low[0] - padding, high[0] + padding], [low[2] - padding, high[2] + padding]
    if not (span_x[0] < opening_x[0] < opening_x[1] < span_x[1]
            and span_z[0] < opening_z[0] < opening_z[1] < span_z[1]):
        raise ValueError('The entrance ceiling opening must lie inside the boss wing')
    height = floor + config['height_fraction'] * (high[1] - floor) + config['rise_m']
    return dict(x_span=span_x, z_span=span_z, opening_x=opening_x, opening_z=opening_z,
                floor_y=floor, shell_top_y=high[1], underside_y=height,
                thickness_m=config['thickness_m'], shaft_courses=config['shaft_courses'],
                tapestry_clearance_m=config['tapestry_clearance_m'])


def place_ceiling(scene, area, layout, tile, used, srts, api):
    from lake_details import place as place_actor

    west, east = layout['x_span']
    back, front = layout['z_span']
    left, right = layout['opening_x']
    near, far = layout['opening_z']
    rotation = [math.pi, 0., 0.]
    spans = [tile['ModelAabbMax'][axis] - tile['ModelAabbMin'][axis] for axis in 'XYZ']
    plates = []
    # Span the room with one course of stone, omitting the center tile.
    for name, x0, x1, z0, z1 in (('West', west, left, back, front), ('East', right, east, back, front),
                                  ('Back', left, right, back, near), ('Front', left, right, far, front)):
        dimensions = (x1 - x0, layout['thickness_m'], z1 - z0)
        scale = [size / span for size, span in zip(dimensions, spans, strict=True)]
        center = [(x0 + x1) / 2., (z0 + z1) / 2.]
        position = api.static_props.fit(tile, center, layout['underside_y'], rotation, scale, api)
        placed = place_actor(scene, pond_playarea.FLOOR, f'{area}/EntranceCeiling/{name}',
                             position, rotation, scale, used, srts, api)
        plates.append(dict(placed, actor=pond_playarea.FLOOR, side=name))
    shaft = place_shaft(scene, area, layout, tile, spans, used, srts, api)
    return dict(layout, plates=plates, shaft=shaft, source_actor=pond_playarea.FLOOR_SOURCE,
                source_scene='Banc/ShadowTemple/ShadowTemple_Dynamic.bcett.byml.zs',
                source_hash=pond_playarea.FLOOR_HASH, collision_shape=api.paths(pond_playarea.FLOOR)['shape'])


def place_shaft(scene, area, layout, tile, spans, used, srts, api):
    from lake_details import place as place_actor

    west, east = layout['opening_x']
    back, front = layout['opening_z']
    mid_x, mid_z = (west + east) / 2., (back + front) / 2.
    thickness = layout['thickness_m']
    base, top = layout['underside_y'] + thickness, layout['shell_top_y']
    courses = layout['shaft_courses']
    rise = (top - base) / courses
    tiles = []
    # The native tile's top points into the shaft. Its thickness stays behind
    # that face so the opening keeps the same clear footprint all the way up.
    for side, center, width, yaw in (
            ('West', [west - thickness / 2., mid_z], front - back, math.pi / 2.),
            ('East', [east + thickness / 2., mid_z], front - back, -math.pi / 2.),
            ('Back', [mid_x, back - thickness / 2.], east - west + 2. * thickness, 0.),
            ('Front', [mid_x, front + thickness / 2.], east - west + 2. * thickness, math.pi)):
        rotation = [math.pi / 2., yaw, 0.]
        scale = [size / span for size, span in zip((width, thickness, rise), spans, strict=True)]
        for row in range(courses):
            at = api.static_props.fit(tile, center, base + row * rise, rotation, scale, api)
            tile_placement = place_actor(scene, pond_playarea.FLOOR, f'{area}/EntranceShaft/{side}/{row}',
                                         at, rotation, scale, used, srts, api)
            tiles.append(dict(tile_placement, actor=pond_playarea.FLOOR, side=side, row=row))
    return tiles


def tapestry_center(tapestry, model, api):
    bounds = api.market_groups.bounds(model, tapestry['rotation'], tapestry['scale'], tapestry['position'], api)
    return [(lo + hi) / 2 for lo, hi in zip(bounds['min'], bounds['max'], strict=True)]


def down_axis_spot_angles(origin, target):
    # The stock Temple of Time Triforce light points down and toward its relief
    # with positive tilt and longitude measured from +Z toward +X.
    dx, dy, dz = (end - start for start, end in zip(origin, target, strict=True))
    return math.degrees(math.atan2(math.hypot(dx, dz), -dy)), math.degrees(math.atan2(dx, dz))


def add_spots(lighting_path, area, floor, config, tapestries, model, maps, resource, raw, api, *, ceiling):
    from mansion_garden import SPOT_DOWN
    from pedestal_finish import DONOR_SCENE, add_spots as add_light_group

    group = api.byml.loads(raw(DONOR_SCENE))['GroupSetting']['GoronCityEntrance']['PlacementSetting']
    template = group['GoronCityEntrance_AS_A_05']
    color = config['arrival_colors'][floor]
    palette = dict(zip('RGB', color['rgb'], strict=True), A=1.)
    x, y, z = config['arrival_target']
    arrival_origin = [x, y + config['arrival_height_m'], z]
    report = {}

    def add(name, path, position, target, angles, donor, params, *, fog=True):
        source = donor['SpotLightSetting'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        setting = api.byml.loads(raw(source))
        binary = api.byml.dumps(dict(setting, IsEnableFlickering=False, **params))
        maps[path] = binary
        resource.need(path, max(resource.get(source), len(binary) + 8192))
        label = f'{area}_{name}Spot'
        latitude, longitude = angles
        placement = dict(donor, Latitude=latitude, Longitude=longitude, SpotLightSetting=api.fmt.work(path),
                         IsSetPositionDirect=True, IsValidVolumeFog=fog)
        add_light_group(maps, {lighting_path: {label: position}}, placement, resource, raw, api, group=label)
        report[name] = dict(name=label, group=label, setting=path, position=position, target=target,
                            latitude=latitude, longitude=longitude)

    add('Arrival', arrival_spot(area), arrival_origin, config['arrival_target'], (SPOT_DOWN, 0.), template,
        dict(Name='Temple arrival ' + color['name'], Color=palette, IsUseColorTemperature=False,
             Intensity=560., InnerAngle=30., OuterAngle=63., SourceRadius=.28, SourceAttenuationDistance=8.,
             IsEnableExposure=False))

    forest_lights = api.LIGHT_SCENE.format(CORNER_RAY_SCENE)
    room = api.byml.loads(raw(forest_lights))['GroupSetting']['17']['PlacementSetting']
    ray_template = room[CORNER_RAY_EMITTER]
    def add_ray(name, ray, origin, target, angles, **color):
        add(name, corner_spot(name), origin, target, angles, ray_template,
            dict(Name=f'Temple {name} ray', Intensity=ray['intensity'], **color,
                 InnerAngle=ray['inner_angle'], OuterAngle=ray['outer_angle'], SourceRadius=.35,
                 SourceAttenuationDistance=math.dist(origin, target) + 2., IsEnableExposure=False))
        report[name].update(source_scene=forest_lights, source_emitter=CORNER_RAY_EMITTER)

    for name, ray in config['ceiling_rays'].items():
        x, z = ray['origin_xz']
        tx, tz = ray['target_xz']
        origin = [x, ceiling['underside_y'] - ray['ceiling_inset_m'], z]
        target = [tx, ceiling['floor_y'] + .05, tz]
        elevation, longitude = api.light_angles(origin, target)
        add_ray(name, ray, origin, target, (SPOT_DOWN + 90. + elevation, longitude),
                ColorTemperature=ray['temperature_k'])
    for cloth in tapestries:
        inward = cloth['name'] in config['tapestry_inward']['anchors']
        facing = 'inward' if inward else 'outward'
        spot = config[f'tapestry_{facing}']
        center = tapestry_center(cloth, model, api)
        if inward:
            inboard = spot['inboard_m']
            origin = api.local_offset(center, cloth['rotation'], [0., 0., inboard])
            origin[1] = ceiling['underside_y'] - spot['ceiling_inset_m']
            target = api.local_offset(center, cloth['rotation'], [0., 0., 2. * inboard])
        else:
            origin = api.local_offset(center, cloth['rotation'], [0., spot['above_m'], spot['origin_inboard_m']])
            target = center
        focal = cloth['name'] == config['tapestry_name']
        name = 'Tapestry' if focal else 'Tapestry' + cloth['name'].rsplit('_', 1)[1]
        path = TAPESTRY_SPOT if focal else corner_spot(name)
        add(name, path, origin, target, down_axis_spot_angles(origin, target), ray_template,
            dict(Name=f'Temple tapestry {facing} spot', ColorTemperature=5300., IsUseColorTemperature=True,
                 Intensity=spot['intensity'], InnerAngle=spot['inner_angle'], OuterAngle=spot['outer_angle'],
                 SourceRadius=spot['source_radius_m'], SourceAttenuationDistance=spot['range_m'],
                 IsEnableExposure=False), fog=inward)
        report[name].update(tapestry_hash=cloth['hash'], facing=facing)

    report['Arrival']['color'] = color
    return report
