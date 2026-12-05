"""Size the travel markers and light their locations in every map variant."""
from collections import defaultdict
import zlib

import carpenter_construction as construction
import pedestal_quest as quest

GROUP = 'TravelPedestals'
SPOT_NAME = 'MarketRowWindmill_TravelPedestalWhite'
SPOT = f'System/GameGraphics/LocationalLightSpotSetting/{SPOT_NAME}.game__gfx__LocationalLightSpotSetting.bgyml'
LAKE_SPOT_NAME = 'LakeHyliaHousing_TravelPedestalSoft'
LAKE_SPOT = SPOT.replace(SPOT_NAME, LAKE_SPOT_NAME)
OVERHEAD = 'LakeHyliaHousing_Overhead'
OVERHEAD_SPOT = SPOT.replace(SPOT_NAME, OVERHEAD)
DONOR_SCENE = construction.LIGHT_SCENE.format('DeathMountainTrail_Child')
SCALE = (.8, 2., .8)


def resize_pads(maps, scene, pads, models, scene_path, api):
    paths = {layer: scene_path(scene, layer) for layer in ('Static', 'Dynamic')}
    layers = {layer: api.byml.loads(maps[path]) for layer, path in paths.items()}
    actors = {layer: {a['Hash']: a for a in data['Actors']} for layer, data in layers.items()}
    for pad in pads:
        for placement in (pad, *([pad['child']] if 'child' in pad else [])):
            marker = actors[placement['pad_layer']][placement['pad']]
            model = models[marker['Gyaml']]
            rotation = marker.get('Rotate', [0.] * 3)
            original = marker['Scale']
            scale = [a * b for a, b in zip(original, SCALE, strict=True)]
            old_bounds = api.market_groups.bounds(model, rotation, original, [0.] * 3, api)
            new_bounds = api.market_groups.bounds(model, rotation, scale, [0.] * 3, api)
            x, y, z = marker['Translate']
            position = [x, y + old_bounds['min'][1] - new_bounds['min'][1], z]
            marker.update(Scale=scale, Translate=position)
            trigger = actors['Static'][placement['trigger']]
            tx, ty, tz = trigger['Scale']
            trigger['Scale'] = [tx * SCALE[0], ty, tz * SCALE[2]]
            placement.update(marker_position=position, marker_scale=scale,
                             original_marker_scale=original, floor_y=y + old_bounds['min'][1])
    for layer, path in paths.items():
        maps[path] = api.byml.dumps(layers[layer])
    return tuple(paths.values())


def add_spots(maps, lights, template, resource, raw, api, group=GROUP):
    for path, placements in lights.items():
        original = maps[path] if path in maps else raw(path)
        data = api.byml.loads(original)
        if group in data['GroupSetting']:
            raise ValueError(f'Duplicate {group} light group in {path}')
        emitters = {name: dict(template, Position=api.fmt.f3(position), RandomHash=api.byml.U32(zlib.crc32(name.encode())))
                    for name, position in placements.items()}
        data['GroupSetting'][group] = {'EnableGroupOffset': False, 'Hash': api.byml.U32(zlib.crc32(group.encode())),
                                       'PlacementSetting': emitters}
        maps[path] = api.byml.dumps(data)
        resource.need(path, max(resource.get(path), len(original) + 65536) + len(maps[path]) - len(original))


def add_lake_overhead(edition, stock_lake, template, resource, raw, api):
    report = edition['report']
    lights = {}
    walk = stock_lake['details']['shed_walk']
    for index, section in enumerate(walk['placements'][:2], 1):
        center = [(a + b) / 2 for a, b in zip(section['start'], section['end'], strict=True)]
        center[1] += 4.8
        lights[f'BridgeWay_{index}'] = center
    terrace, rotation = report['neighborhood']['frames']['pondTerrace']
    lights['SmallSeaTerrace'] = api.local_offset(terrace, rotation, [-36.8, 4.8, -4.55])
    paths = {path: lights for state, path in construction.BUILT_SCENES['lake'].items() if 'D' in state}
    add_spots(edition['maps'], paths, template, resource, raw, api, group=OVERHEAD)
    report['pond_overhead'] = {'setting': OVERHEAD_SPOT, 'scenes': paths}


def add(village, lake, stock_lake, shared, resource, raw, scene_path, api):
    byml = api.byml
    models = {row['__RowId']: row for row in byml.loads(shared[api.fmt.ACTORINFO])}
    returns = village['report']['pedestal_quest']['return_pedestals']
    well_variants = returns['Well']['variants']
    donor = byml.loads(raw(DONOR_SCENE))['GroupSetting']['GoronCityEntrance']['PlacementSetting']['GoronCityEntrance_AS_A_05']
    source = donor['SpotLightSetting'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    setting = byml.loads(raw(source))
    setting.update(Name=SPOT_NAME, ColorTemperature=6500., IsUseColorTemperature=True, Intensity=850.,
                   InnerAngle=17., OuterAngle=40., SourceRadius=.14, SourceAttenuationDistance=5.,
                   IsEnableExposure=False, IsEnableFlickering=False)
    template = dict(donor, Latitude=-90., Longitude=0., SpotLightSetting=api.fmt.work(SPOT),
                    IsSetPositionDirect=True)
    shared[SPOT] = byml.dumps(setting)
    resource.need(SPOT, max(resource.get(source), len(shared[SPOT]) + 8192))
    lake_spots = (
        (LAKE_SPOT, dict(setting, Name=LAKE_SPOT_NAME, Intensity=45.)),
        (OVERHEAD_SPOT, dict(setting, Name=OVERHEAD, ColorTemperature=4400., Intensity=270.,
                             InnerAngle=27., OuterAngle=58., SourceRadius=.42, SourceAttenuationDistance=11.)),
    )
    for path, params in lake_spots:
        lake['maps'][path] = byml.dumps(params)
        resource.need(path, max(resource.get(source), len(lake['maps'][path]) + 8192))

    def light_scene(lights, paths, pads):
        for path in paths:
            for key, pad, height in pads:
                x, _, z = pad['position']
                lights[path][f'{GROUP}_{key}'] = [x, pad['floor_y'] + height, z]

    for edition, site, child, name in (
        (village, 'kakariko', 'KakarikoVillage_Child', 'Forest'),
        (lake, 'lake', 'HyruleField_Child', 'Gerudo'),
    ):
        maps, report = edition['maps'], edition['report']
        lights = defaultdict(dict)
        for scene, outbound in report['pedestals'].items():
            pads = [(name, outbound, 3.1)]
            if site == 'kakariko':
                if scene in well_variants:
                    pads.append(('Well', well_variants[scene], 1.95))
                pads.extend((key, pad, 2.65) for key, pad in report['test_pedestals'][scene]['pads'].items())
            resize_pads(maps, scene, [pad for _, pad, _ in pads], models, scene_path, api)
            paths = ((construction.LIGHT_SCENE.format(child),) if scene == child else
                     (construction.UNBUILT_SCENES[site], *construction.BUILT_SCENES[site].values()))
            light_scene(lights, paths, pads)
        site_template = dict(template, SpotLightSetting=api.fmt.work(LAKE_SPOT)) if site == 'lake' else template
        add_spots(maps, lights, site_template, resource, raw, api)
        report['pedestal_spotlights'] = dict(lights)
    add_lake_overhead(lake, stock_lake, dict(template, SpotLightSetting=api.fmt.work(OVERHEAD_SPOT)),
                      resource, raw, api)

    returns['Well'].update(well_variants[quest.RETURN_SITES['Kakariko'][1]])
    maps = village['maps']
    dungeon_lights = defaultdict(dict)
    shared_maps = set()
    for key, pad in returns.items():
        if key == 'Well':
            continue
        scene = pad['scene']
        shared_maps.update(resize_pads(maps, scene, (pad,), models, scene_path, api))
        light_scene(dungeon_lights, (construction.LIGHT_SCENE.format(scene),), ((key, pad, 2.65),))
    add_spots(maps, dungeon_lights, template, resource, raw, api)
    lake['maps'].update({path: maps[path] for path in shared_maps | dungeon_lights.keys()})
    for edition in (village, lake):
        edition['report']['pedestal_spotlights'].update(dungeon_lights)
