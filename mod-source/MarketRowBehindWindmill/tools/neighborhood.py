"""Furnish the built adult neighborhoods with stock props and staged point lights."""
import json
import math

import carpenter_construction as construction
import carpenter_flags as flags
import farore_well
import housing_residents
import pedestal_quest

VILLAGE = ('KakarikoVillage_Child', 'Dynamic')
VILLAGE_STATIC = ('KakarikoVillage_Child', 'Static')
VILLAGE_ADULT = ('KakarikoVillage_Adult', 'Dynamic')
RANCH_CHILD = ('HyruleField_Child', 'Dynamic')
RANCH_ADULT = ('HyruleField_Adult', 'Dynamic')
RANCH_STATIC = ('HyruleField_Adult', 'Static')
CUCCO = 'Animal_Cucco_KakarikoVillage_Adult'
CUCCO_DONOR = 14591126422164778079
CUCCO_SHAPE = 'Animal_Cucco_cct_Standing'
FOREST = ('KokiriForest_Child', 'Dynamic')
FOREST_ADULT = ('KokiriForest_Adult', 'Dynamic')
MARKET = ('Market_Child', 'Dynamic')
CASTLE = ('HyruleCastle', 'Dynamic')
SHADOW = ('ShadowTemple', 'Dynamic')

# Stock scene, actor, placement hash, and whether to retain its solid mesh.
DONORS = {
    'Fence': (VILLAGE_STATIC, 'Land_Kakariko_Fence_A_02', 10799040366617543504, True),
    'Flagstone': (VILLAGE, 'Land_Kakariko_FlagStone_A_04', 14140858891471228302, True),
    'EdgeStone': (VILLAGE_ADULT, 'Land_Kakariko_FlagStone_A_08', 12614391265021806710, False),
    'SmallStone': (VILLAGE, 'Land_Kakariko_FlagStone_A_05', 14391956087935491275, False),
    'StonePaving': (SHADOW, 'Land_ShadowTemple_Floor_C_02', 15559234777379318068, True),
    'EntranceWood': (VILLAGE, 'Land_Kakariko_Stairs_A_04', 8929810509648637817, True),
    'FernPot': (FOREST, 'Land_Kokiri_LampPlantPot_A_01', 17228823946060107877, True),
    'SeedlingPot': (FOREST, 'Land_Kokiri_LampPlantPot_A_02', 17225779437036668126, True),
    'Wisteria': (CASTLE, 'Land_HrlCastle_Plant_L_02', 5043278323516224553, False),
    'FiddleheadFern': (FOREST_ADULT, 'Land_Kokiri_Plant_G_01', 4826126339495299992, False),
    'LeafRosette': (RANCH_STATIC, 'Obj_Plant_Grass_A_01', 11168192012016841724, False),
    'Bush': (MARKET, 'Land_HrlCity_Low_Tree_A_02', 2935818806543924883, False),
    'Ivy': (VILLAGE, 'Land_Kakariko_ProceduralIvy_C', 15857285668574587747, False),
    'HangingIvy': (FOREST_ADULT, 'Land_Kokiri_IvyHanging_A_02', 8613534778886295442, False),
    'IvyClimbCorner': (CASTLE, 'Land_IvyClimbable_A_02', 4310875705961478725, False),
    'WallBanner': (VILLAGE, 'Land_Kakariko_Banner_A_08', 2341896651770457331, False),
    'WideBanner': (VILLAGE_ADULT, 'Land_Kakariko_Banner_A_16', 3343932309108334383, False),
    'RanchCloth': (RANCH_ADULT, 'Land_LonLon_GateCloth_A_01', 4075307756770251859, False),
    'DriedHerbs': (MARKET, 'Land_HrlCity_ShopMedicine_Inside_driedFlowersC', 17445187726879528453, False),
    'Stool': (RANCH_ADULT, 'Land_LonLon_Stool_A_01', 8503020120365718134, True),
    'Barrel': (RANCH_CHILD, 'Land_LonLon_FieldProp_A_10', 8110505145891449380, True),
    'BuntingCrates': (RANCH_STATIC, 'Obj_LonLon_Obstacle_A_01', 5061176138300108141, True),
    'Luggage': (VILLAGE, 'Land_Kakariko_Luggage_A_01', 2801800388477668636, True),
    'WallLamp': (VILLAGE_STATIC, 'Land_Kakariko_Lamp_A_01', 8261942521064766314, False),
    'Lantern': (VILLAGE, 'Land_Kakariko_Lamp_A_04', 4597062488256375062, False),
    'Torch': (VILLAGE, 'Land_Kakariko_Bonfire_A_01', 16394639636064016487, True),
    'Stove': (VILLAGE, 'Land_Kakariko_CookingStove_A_01', 15410199785150050129, True),
    'CookingPot': (VILLAGE, 'Obj_Kakariko_CookingPot_A_02', 8517827374032015030, False),
}
REUSE = {
    'StonePaving': 'LakeHyliaHousing_PondTerraceStone',
    'FernPot': 'LakeHyliaHousing_LabKokiriPot',
    'SeedlingPot': 'LakeHyliaHousing_LabKokiriSmallPot',
    'Stool': 'LakeHyliaHousing_PondStool',
    'Barrel': 'LakeHyliaHousing_PondBarrel',
    'BuntingCrates': 'LakeHyliaHousing_LabCrates',
    'WallLamp': 'LakeHyliaHousing_WallLantern',
    'Torch': 'MarketRowWindmill_GateTorch',
}
POINT_DIR = 'System/GameGraphics/LocationalLightPointSetting/'
POINT_SUFFIX = '.game__gfx__LocationalLightPointSetting.bgyml'
POINTS = {
    'Lantern': (3400., .9, .32),
    'Torch': (2950., 1.85, .62),
}
# Positions of the visible light sources in model coordinates.
FIXTURES = {
    'WallLamp': ('Lantern', (-.1166, -.28, 0.)),
    'Lantern': ('Lantern', (0., -.29, 0.)),
    'Torch': ('Torch', (0., 1.98, .03)),
}
PAVERS = {'Flagstone', 'EdgeStone', 'SmallStone', 'StonePaving', 'EntranceWood'}


def asset_palette(keys, shared, existing, resource, raw, scene_path, api, lake_radii):
    import lake_details

    tables = {path: api.byml.loads(shared[path]) for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    palette, packs, stock_scenes = {}, {}, {}
    for key in sorted(keys):
        location, source, source_hash, solid = DONORS[key]
        path = scene_path(*location)
        if path not in stock_scenes:
            stock_scenes[path] = {actor['Hash']: actor['Gyaml'] for actor in api.byml.loads(raw(path))['Actors']}
        if stock_scenes[path].get(source_hash) != source:
            raise ValueError(f'Unexpected neighborhood donor {source} at {path} / {source_hash}')
        name = REUSE.get(key, 'HousingScenery_' + key)
        # Paving and the compressed stair model use fitted boxes.
        shape = source + '__Physical' if solid and key not in ('StonePaving', 'EntranceWood') else None
        if key in REUSE:
            pack = f'Pack/Actor/{name}.pack.zs'
            packs[pack] = existing[pack]
            dependencies = [f'Phive/Shape/Dcc/{shape}.Nin_Ounce_NVN2.bphsh'] if shape else []
            asset = dict(actor=name, source_actor=source, collision_shape=shape,
                         native_mesh_dependencies=dependencies, physical=solid)
        elif key == 'EntranceWood':
            model = models[source]
            bounds = {edge.lower(): [model[f'ModelAabb{edge}'][axis] for axis in 'XYZ']
                      for edge in ('Min', 'Max')}
            files, collision, meshes = lake_details.make_runtime_actor(
                name, source, None, tables, resource, raw, api, lake_radii, slab_bounds=bounds)
            packs.update(files)
            asset = dict(actor=name, source_actor=source, collision_shape=api.paths(name)['shape'],
                         collision_bounds=collision, native_mesh_dependencies=meshes, physical=True)
        else:
            files, asset = api.static_props.make(name, source, shape, tables, resource, raw, api)
            packs.update(files)
        palette[key] = dict(asset, source_scene=path, source_hash=source_hash)
    for path, rows in tables.items():
        old_size = len(shared[path])
        shared[path] = api.byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(shared[path]) - old_size)
    return palette, packs, models


def placement_plan(config, frames, palette, models, prefix, api):
    plans, lights = [], []
    for zone, settings in config['zones'].items():
        anchor, heading = frames[settings['frame']]
        for key, item in settings['items'].items():
            prop = item['prop']
            asset = palette[prop]
            model = models[asset['source_actor']]
            pitch = math.radians(item.get('pitch', 0.))
            yaw = math.radians(item.get('yaw', 0.))
            roll = math.radians(item.get('roll', 0.))
            rotate = [pitch, yaw, roll]
            rotation = [pitch, heading[1] + yaw, roll]
            scale = item.get('scale', [1., 1., 1.])
            if isinstance(scale, (float, int)):
                scale = [float(scale)] * 3
            relative = api.market_groups.bounds(model, rotate, scale, [0., 0., 0.], api)
            repeat = item.get('repeat', {'count': 1, 'step': [0., 0., 0.]})
            for i in range(repeat['count']):
                label = f'{zone}_{key}' + (f'_{i + 1:02}' if repeat['count'] > 1 else '')
                x, y, z = [start + i * delta for start, delta in zip(item['at'], repeat['step'], strict=True)]
                # Pavers sit just above the deck. Sink fence posts as specified in the layout.
                edge = relative['max' if prop in PAVERS else 'min']
                local = [x - (relative['min'][0] + relative['max'][0]) / 2, y - edge[1],
                         z - (relative['min'][2] + relative['max'][2]) / 2]
                footprint = {k: [a + b for a, b in zip(extent, local, strict=True)]
                             for k, extent in relative.items()}
                if asset['physical'] and prop not in PAVERS:
                    for passage, (lo, hi) in config['clearances'].get(settings['frame'], {}).items():
                        if all(footprint['min'][j] < hi[j] and footprint['max'][j] > lo[j] for j in range(3)):
                            raise ValueError(f'{label} intrudes into {passage}')
                position = api.local_offset(anchor, heading, local)
                project = settings['project']
                plans.append(dict(id=label, prop=prop, actor=asset['actor'], project=project,
                                  frame=settings['frame'], local_bounds=footprint, position=position,
                                  rotation=rotation, scale=scale))
                if prop in FIXTURES:
                    profile, offset = FIXTURES[prop]
                    light_pos = api.local_offset(position, rotation, [a * b for a, b in zip(offset, scale, strict=True)])
                    lights.append(dict(name=prefix + label, fixture=label, profile=profile, project=project,
                                       position=light_pos))
    return plans, lights


def add_site(edition, site, variants, config, frames, palette, packs, models, resource, raw, scene_path, api):
    import lake_details

    maps, report = edition['maps'], edition['report']
    prefix = f'HousingScenery_{site}_'
    plans, lights = placement_plan(config, frames, palette, models, prefix, api)
    used_keys = sorted({p['prop'] for p in plans})
    assets = {key: palette[key] for key in used_keys}
    for asset in assets.values():
        path = f'Pack/Actor/{asset["actor"]}.pack.zs'
        maps[path] = packs[path]

    project_report = report['construction']
    placements = {}
    for variant in variants:
        dynamic_path = scene_path(variant, 'Dynamic')
        static, dynamic = (api.byml.loads(maps[scene_path(variant, layer)]) for layer in ('Static', 'Dynamic'))
        used, srts = farore_well.identity((static, dynamic))
        added = []
        for plan in plans:
            label = f'{variant}/{prefix}{plan["id"]}'
            placed = lake_details.place(dynamic, plan['actor'], label, plan['position'], plan['rotation'],
                                        plan['scale'], used, srts, api)
            project = plan['project']
            if project == flags.GERUDO_PASS:
                dynamic['Actors'][-1]['Presence'] = pedestal_quest.presence(flags.GERUDO_PASS)
            else:
                dynamic['Actors'][-1]['Presence'] = construction.presence(project)
                project_report['placements'][variant][project].append(placed['hash'])
            added.append(dict(plan, hash=placed['hash']))
        maps[dynamic_path] = api.byml.dumps(dynamic)
        next(scene for scene in report['scenes'][variant] if scene['path'] == dynamic_path)['added'] += len(added)
        placements[variant] = added

    template = lake_details.point_template(raw, api)
    settings = {}
    for profile in sorted({light['profile'] for light in lights}):
        temperature, intensity, radius = POINTS[profile]
        name = f'HousingScenery_{profile}'
        path = settings[profile] = POINT_DIR + name + POINT_SUFFIX
        maps[path] = api.byml.dumps(dict(Name=name, ColorTemperature=temperature, IsUseColorTemperature=True,
                                        IsEnableExposure=False, Intensity=intensity, SourceRadius=radius))
        resource.need(path, len(maps[path]) + 8192)
    for state, path in construction.BUILT_SCENES[site].items():
        scene = api.byml.loads(maps[path])
        groups = [dict(setting=path, lights=[light for light in lights
                                             if light['profile'] == profile and light['project'] in state])
                  for profile, path in settings.items()]
        lake_details.place_points(scene, groups, template, raw, api)
        count = sum(len(group['lights']) for group in groups)
        output = api.byml.dumps(scene)
        resource.need(path, resource.get(path) + len(output) - len(maps[path]) + count * 1024)
        maps[path] = output
        project_report['light_states'][state]['added'] += count
    report['added_lights'] += len(lights)
    report['neighborhood'] = dict(assets=assets, frames=frames, clearances=config['clearances'], placements=placements,
                                  lighting=dict(settings=settings, emitters=lights))


def add_pond_fill(edition, config, frames, resource, raw, api):
    maps, report = edition['maps'], edition['report']
    name = 'LakeHyliaHousing_PorchFill'
    setting = POINT_DIR + name + POINT_SUFFIX
    maps[setting] = api.byml.dumps(dict(Name=name, ColorTemperature=6500., IsUseColorTemperature=True,
                                       IsEnableExposure=False, Intensity=config['intensity'],
                                       SourceRadius=config['source_radius_m']))
    resource.need(setting, len(maps[setting]) + 8192)

    lights = []
    for label, emitter in config['emitters'].items():
        origin, rotation = frames[emitter['frame']]
        lights.append(dict(name=f'{name}_{label}', position=api.local_offset(origin, rotation, emitter['at'])))
    group = dict(setting=setting, lights=lights)
    add_built_pond_lights(edition, group, resource, raw, api)
    report['pond_fill'] = group


def add_lake_venue_lights(edition, sign_offset, resource, raw, api):
    report = edition['report']
    sign = report['community_hall']['sign']
    hammer = report['pond_play_area']['entrance']
    kokiri = report['silver_tower']['entrance']['host']
    mounts = (
        ('InnSign', sign['position'], sign['rotation'], sign_offset),
        ('HammerEntrance', hammer['threshold'], hammer['host']['rotation'], [0., 2.52, .80]),
        ('TowerHost', kokiri['position'], kokiri['rotation'], [.40, 1.65, .78]),
    )
    emitters = [dict(name=f'LakeHyliaHousing_Warm_{name}', position=api.local_offset(position, rotation, offset))
                for name, position, rotation, offset in mounts]
    group = dict(setting=api.POINT, lights=emitters)
    add_built_pond_lights(edition, group, resource, raw, api)
    report['venue_lighting'] = group


def add_lab_wall_torch(edition, field, position, resource, raw, scene_path, api):
    from lake_details import place
    from pond_playarea import SCENERY, TORCH

    maps, report = edition['maps'], edition['report']
    path = scene_path(field, 'Dynamic')
    dynamic = api.byml.loads(maps[path])
    static = api.byml.loads(maps[scene_path(field, 'Static')])
    used, srts = farore_well.identity((static, dynamic))
    item = place(dynamic, TORCH, 'LakeHyliaHousing/LabMiddleWallTorch', position, [0.] * 3, [1.] * 3, used, srts, api)
    dynamic['Actors'][-1]['Presence'] = construction.presence('C')
    maps[path] = api.byml.dumps(dynamic)
    next(layer for layer in report['scenes'][field] if layer['path'] == path)['added'] += 1
    report['lab_wall_torch'] = dict(item, actor=TORCH, donor=SCENERY[TORCH], project='C')
    group = dict(setting=api.POINT, lights=[dict(name='LakeHyliaHousing_LabMiddleWallTorch',
                                                position=api.local_offset(position, [0.] * 3, [0., .20, .43]))])
    add_built_pond_lights(edition, group, resource, raw, api, project='C')


def add_built_pond_lights(edition, group, resource, raw, api, *, project='D'):
    import lake_details

    maps, report = edition['maps'], edition['report']
    count = len(group['lights'])
    template = lake_details.point_template(raw, api)
    for state, path in construction.BUILT_SCENES['lake'].items():
        if project in state:
            original = maps[path]
            scene = api.byml.loads(original)
            lake_details.place_points(scene, (group,), template, raw, api)
            maps[path] = api.byml.dumps(scene)
            resource.need(path, resource.get(path) + len(maps[path]) - len(original) + count * 1024)
            report['construction']['light_states'][state]['added'] += count
    report['added_lights'] += count


def add_lake_cuccos(edition, config, frames, field, raw, scene_path, api):
    import lake_details

    donor_path = scene_path(VILLAGE_ADULT[0], 'Static')
    village = api.byml.loads(raw(donor_path))['Actors']
    donor, = [actor for actor in village if actor['Hash'] == CUCCO_DONOR and actor['Gyaml'] == CUCCO]
    anchor_link, = [link for link in donor['Links'] if any(
        actor['Hash'] == link['Dst'] and actor['Gyaml'] == 'AnchorAction1' for actor in village)]
    maps, report = edition['maps'], edition['report']
    static_path, dynamic_path = (scene_path(field, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (api.byml.loads(maps[path]) for path in (static_path, dynamic_path))
    used, srts = farore_well.identity((static, dynamic))
    placements = {}
    for label, spec in config.items():
        origin, heading = frames[spec['frame']]
        position = api.local_offset(origin, heading, spec['at'])
        rotation = [0., heading[1] + math.radians(spec['yaw']), 0.]
        name = f'{field}/LakeCucco/{label}'
        presence = construction.presence(spec['project'])
        anchor = lake_details.place(static, 'AnchorAction1', f'{name}/Home', position, rotation,
                                    [1., 1., 1.], used, srts, api)
        static['Actors'][-1]['Presence'] = presence
        home = static['Actors'][-1]['Hash']
        placement = lake_details.place(static, CUCCO, name, position, rotation, [1., 1., 1.], used, srts, api)
        actor = static['Actors'][-1]
        # The stock schedule wanders around AnchorAction1 with the placement's MoveRadius.
        actor.update(Presence=presence, MoveRadius=spec['radius'],
                     Dynamic={'IsReturnToHomePosWhenDrown': True},
                     Links=[dict(anchor_link, Src=actor['Hash'], Dst=home)])
        placements[label] = dict(placement, actor=CUCCO, home=anchor['hash'], project=spec['project'],
                                 move_radius=spec['radius'])
    maps[static_path] = api.byml.dumps(static)
    next(scene for scene in report['scenes'][field] if scene['path'] == static_path)['added'] += 2 * len(placements)
    report['cuccos'] = {'source_scene': donor_path, 'source_actor': CUCCO, 'source_hash': CUCCO_DONOR,
                        'collision_shape': CUCCO_SHAPE, 'placements': placements}


def add(village, lake, variants, field, result, shared, resource, raw, scene_path, api, *, pond_route):
    row_config = json.loads((api.MOD / 'row.json').read_text())['neighborhood']
    lake_config = json.loads((api.MOD.parent / 'LakeHyliaHousing/housing.json').read_text())['neighborhood']
    keys = {item['prop'] for config in (row_config, lake_config)
            for zone in config['zones'].values() for item in zone['items'].values()}
    existing = result['lake_output'] | result['windmill_output'] | village['maps'] | lake['maps']
    stock_lake = result['lake_report']
    palette, packs, models = asset_palette(keys, shared, existing, resource, raw, scene_path, api,
                                          stock_lake['radii_m'])

    row = result['windmill_report']
    structures = {p['role']: p['surface_y'] for p in row['scene_experiments']['placements'] if 'surface_y' in p}
    lookout = row['scene_experiments']['carpentry']['lookout']
    flat = [0., 0., 0.]
    row_frames = {name: ([0., y, 0.], flat) for name, y in {
        'plaza': row['scene_experiments']['terrace_surface_y'], 'porch': row['house_steps']['landing_y'],
        'lookout': lookout['platform_y'],
        'jetty': structures['JettyShed'], 'lowerJetty': structures['StepDownShed'], 'hillside': 0.,
    }.items()}
    add_site(village, 'kakariko', variants, row_config, row_frames, palette, packs, models,
             resource, raw, scene_path, api)
    housing_residents.add(village, 'kakariko', variants, row_config, row_frames, shared, resource, raw, scene_path, api)

    pond = stock_lake['placements'][0]
    lake_report = lake['report']
    green = next(p for p in lake_report['lab_crates']['placements'] if p['stack'] == 'FrontGreenSide')
    x, _, z = pond['position']
    terrace = stock_lake['details']['pond_terrace']
    lake_frames = {'pondFront': (pond['position'], pond['rotation']),
                   'pondTerrace': ([x, terrace['origin'][1], z], pond['rotation']),
                   'pondBridgeLanding': (terrace['origin'], terrace['rotation']),
                   'pondLower': ([x, lake_report['catch_deck']['top_y'], z], pond['rotation']),
                   'pondUpper': ([x, lake_report['upper_catch_deck']['top_y'], z], pond['rotation']),
                   'labWest': ([0., lake_report['lab_storage']['ground_y'], 0.], flat),
                   'labGreen': ([0., green['bottom_y'], 0.], flat)}
    add_site(lake, 'lake', (field,), lake_config, lake_frames, palette, packs, models, resource, raw, scene_path, api)
    housing_residents.add(lake, 'lake', (field,), lake_config, lake_frames, shared, resource, raw, scene_path, api,
                          pond_route=pond_route)
    housing_residents.relocate_from_hometowns(lake['maps'], raw, scene_path, api)
    add_lake_cuccos(lake, lake_config['cuccos'], lake_frames, field, raw, scene_path, api)
    add_pond_fill(lake, lake_config['pond_fill'], lake_frames, resource, raw, api)
