"""Private free-roam copy of the intact Ganondorf boss chamber."""

from functools import partial
import math
from pathlib import Path
import zlib

import character_talk as talk
from mansion_garden import PALETTE_PACK
import pond_playarea as hall
import pond_round
import waystone_travel as travel

AREA = 'InsideGanonCastle_OrganRoomExplore'
WORK = f'Work/Banc/Scene/InsideGanonCastle/{AREA}.bcett.json'
STOCK = 'InsideGanonCastle'
START = AREA + '_Entrance'
RETURN_POT = AREA + '_ReturnPot'
ENTER_POT = 'LakeHylia_OrganRoomPot'
ARRIVE = AREA + '_Arrival'
POTS = (ENTER_POT, RETURN_POT)
FLOWS = (*POTS, ARRIVE)
EVENT_DONORS = {talk.event_name(ARRIVE): 'FaroreWindArrive'}
ROOM_PREFIX = 'Land_InsideGanonCastle_Room26_A_'
ORGAN_WALL = ROOM_PREFIX + '06'
ORGAN_SET = 'Dm_Land_InsideGanonCastle_A_03'
WHITE_SKY = 'Land_Demo_SkySphereWhite_A'
WHITE_SKY_PROJECT = 'Model/Land_Demo.Land_Demo_SkySphereWhite_A.bfres.zs'
TILE = 'Obj_InsideGanonCastle_BrokenFloor_A_01'
SUPPORT = AREA + '_Ground'
ARRIVAL_HASH = 11474052871889909221
LOWER_LANDING_HASH = 1025516303278290589
ROOM_MESHES = (1, 2, 3, 6, 7, 8)
ROOM_Y = 171.05
ROOM_RADIUS = {'calc': 120., 'display': 140., 'load': 190.}
WORLD = f'WorldMgr/WorldParam/{AREA}.game__wm__WorldParam.bgyml'
PALETTE = f'WorldMgr/ResEnvPalette/{AREA}.game__wm__ResEnvPalette.bgyml'
WARM_SPOT = (f'System/GameGraphics/LocationalLightSpotSetting/'
             f'{AREA}_LowerFloor.game__gfx__LocationalLightSpotSetting.bgyml')
LAMP_GROUP = 'LowerFloor'
TEXT = {
    'en': ('Visit Ganondorf’s organ chamber?', 'Return to Lake Hylia?', 'Explore', 'Return', 'Cancel'),
    'de': ('Ganondorfs Orgelkammer besuchen?', 'Zum Hylia-See zurückkehren?', 'Erkunden', 'Zurück', 'Abbrechen'),
    'fr': ('Visiter la salle de l’orgue de Ganondorf ?', 'Retourner au lac Hylia ?', 'Explorer', 'Retourner', 'Annuler'),
    'es': ('¿Visitar la sala del órgano de Ganondorf?', '¿Volver al lago de Hylia?', 'Explorar', 'Volver', 'Cancelar'),
    'it': ('Visitare la sala dell’organo di Ganondorf?', 'Tornare al lago Hylia?', 'Esplora', 'Torna', 'Annulla'),
}


def messages(language):
    entrance, exit_, explore, leave, cancel = TEXT.get(language, TEXT['en'])
    return {ENTER_POT: {'Prompt': entrance, '0001': explore, '0002': cancel},
            RETURN_POT: {'Prompt': exit_, '0001': leave, '0002': cancel}}


def configure(chart, *, entering):
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    boot = talk.event_name(ARRIVE)
    if entering:
        route = pond_round.change_scene(event, 'VisitOrganRoom', AREA, START, boot=boot)
    else:
        routes = [pond_round.change_scene(event, f'Return{age}ToLake', scene, travel.START, boot=boot)
                  for age, scene in (('Child', travel.CHILD), ('Adult', travel.ADULT))]
        route = travel.select_era(event, 'ReturnInSameEra', *routes)
    pond_round.choice(chart.events[0], event, {0: route}, default=1)


def configure_arrival(chart):
    from evfl.util import make_index
    from light_temple import wait_for_loading

    chart.events.clear()
    event = travel.EventGraph(chart)
    reveal = event.action('RevealOrganRoomVisit', 'UISystemActor', 'EventEventFadeIn',
                          {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
    reset = event.action('RestoreFreeCamera', 'EventCamera',
                         'EventTriggerSendReserveCameraResetMessageToPlayerCamera', {'CameraResetPolicy': 1}, reveal)
    chart.entry_points[0].main_event = make_index(wait_for_loading(event, reset))
    chart.actors.pop(0)


def compile_assets(destination):
    for actor in POTS:
        hall.compile_door(actor, destination, ('Prompt',), partial(configure, entering=actor == ENTER_POT), check=True)
    talk.compile_assets(ARRIVE, destination, talk.message_file(ARRIVE), ('Unused',), configure=configure_arrival)


def light_room(settings, maps, resource, raw, api, lower_y):
    byml, fmt = api.byml, api.fmt

    def member(ref):
        return ref.removeprefix('Work/').removesuffix('.gyml') + '.bgyml'

    def emit(path, value):
        maps[path] = byml.dumps(value)
        resource.need(path, len(maps[path]) + 65536)

    # The stock boss room's high ambient was tuned for baked dungeon
    # lighting. The isolated runtime copy needs its own darker ambient.
    world = byml.loads(raw(member(settings['WorldMgrName'])))
    native = maps[PALETTE_PACK]
    pack = api.zstool.Sarc(native)
    files = {path: pack.read(path) for path in pack.names()}
    palette = byml.loads(files[member(world['DefaultEnvPalette'])])
    palette.update(Name=AREA, AmbientIntensity=1.5, BloomIntensity=.04, ExposureValue=3.9,
                   CausticsReflectionIntensity=0., VolumeFogIsEnabled=False, VolumeFogEnableFog1=False)
    files[PALETTE] = byml.dumps(palette)
    maps[PALETTE_PACK] = api.zsmod.sarc_pack(files, like=native)
    resource.need(PALETTE_PACK, resource.get(PALETTE_PACK) + len(maps[PALETTE_PACK]) - len(native) + 8192)
    resource.need(PALETTE, len(files[PALETTE]) + 8192)
    emit(WORLD, dict(world, Name=AREA, DefaultEnvPalette=fmt.work(PALETTE)))
    settings['WorldMgrName'] = fmt.work(WORLD)

    native_lights = byml.loads(raw(member(settings['LocationalLightScenePlacement'])))
    # Keep the original pools around the organ and add a softer set beneath
    # the raised arena, where most of the stock lighting was baked in.
    boss_lights = native_lights['GroupSetting']['28']
    donor = boss_lights['PlacementSetting']['As_InsideGanonCastle_Room28_01']
    tone = byml.loads(raw(member(donor['SpotLightSetting'])))
    tone.update(Name=AREA + '_LowerFloor', Intensity=58., ColorTemperature=3650., IsUseColorTemperature=True,
                InnerAngle=34., OuterAngle=68., SourceAttenuationDistance=12.5, SourceRadius=.8)
    emit(WARM_SPOT, tone)

    def key(name):
        return byml.U32(zlib.crc32(name.encode()))

    lower_lights = {}
    for row, z in enumerate((-14., -24.6, -34.), 1):
        for side, sign in (('Left', -1.), ('Right', 1.)):
            name = f'{LAMP_GROUP}_{row}_{side}'
            position = [sign * 10.4, lower_y + 4.7, z]
            target = [sign * 3.2, lower_y + .35, z]
            latitude, longitude = api.light_angles(position, target)
            lower_lights[name] = dict(donor, Latitude=latitude, Longitude=longitude, Position=fmt.f3(position),
                                      RandomHash=key(name), SpotLightSetting=fmt.work(WARM_SPOT),
                                      IsSetPositionDirect=True)
    scene = api.LIGHT_SCENE.format(AREA)
    emit(scene, {'Hash': key(AREA), 'GroupSetting': {
        '28': boss_lights, LAMP_GROUP: dict(EnableGroupOffset=False, Hash=key(LAMP_GROUP),
                                          PlacementSetting=lower_lights)}})
    settings['LocationalLightScenePlacement'] = fmt.work(scene)
    return dict(scene=scene, world=WORLD, palette=PALETTE, lower_spot=WARM_SPOT)


def add_visit(lake, settings, pot_config, shared, resource, raw, scene_path, banc_path, api):
    from farore_well import START_POSITIONS, identity
    from lake_details import place
    from light_temple_waypoints import prepare

    byml, fmt = api.byml, api.fmt
    maps, report = lake['maps'], lake['report']
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    prepare(POTS, pot_config, maps, tables, resource, raw, api)
    for actor in FLOWS:
        path = talk.flow_path(actor)
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + 8192)

    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    scale = [pot_config['scale']] * 3

    def place_pot(scene, actor, banc, spot, rotation, used, srts):
        position = api.static_props.fit(models[pot_config['source_actor']], (spot[0], spot[2]), spot[1],
                                       rotation, scale, api)
        pot = place(scene, actor, f'{banc}/{actor}', position, rotation, scale, used, srts, api)
        return dict(pot, actor=actor, event=talk.event_name(actor), source_actor=pot_config['source_actor'],
                    source_scene=pot_config['source_scene'], source_hash=pot_config['source_hash'],
                    collision_shape=pot_config['shape'])

    porch, = (prop for prop in report['neighborhood']['placements'][travel.ADULT]
              if prop['id'] == settings['lakeside_anchor'])
    # The organ-room entrance is adult-only. It sits just beside the
    # decorative pot when the shed has been built, but never needs that flag.
    anchor = [porch['position'][0], report['neighborhood']['frames']['labGreen'][0][1] + porch['local_bounds']['min'][1],
              porch['position'][2]]
    spot = [a + b for a, b in zip(anchor, settings['lakeside_offset'], strict=True)]
    paths = [scene_path(travel.ADULT, layer) for layer in ('Static', 'Dynamic')]
    scenes = [byml.loads(maps[path] if path in maps else raw(path)) for path in paths]
    used, srts = identity(scenes)
    lake_pots = {travel.ADULT: place_pot(scenes[1], ENTER_POT, travel.ADULT, spot, porch['rotation'], used, srts)}
    maps[paths[1]] = byml.dumps(scenes[1])
    next(scene for scene in report['scenes'][travel.ADULT] if scene['path'] == paths[1])['added'] += 1
    starts = byml.loads(shared[START_POSITIONS])
    registry = byml.loads(shared[hall.BANC_INFO])
    room = add(maps, tables, resource, raw, api, scene_path, banc_path, starts, registry, pot=place_pot)
    for path, value in ((START_POSITIONS, starts), (hall.BANC_INFO, registry), *tables.items()):
        if isinstance(value, list):
            value = sorted(value, key=lambda row: row['__RowId'])
        old = shared[path]
        shared[path] = byml.dumps(value)
        resource.need(path, resource.get(path) + max(len(shared[path]) - len(old), 0) + 8192)
    report['organ_room_visit'] = dict(room, lake_pots=lake_pots, lakeside_anchor=porch['hash'])


def add(maps, tables, resource, raw, api, scene_path, banc_path, starts, registry, *, pot):
    from farore_well import identity, place_start
    from lake_details import make_runtime_actor, place
    from light_temple import add_shell

    byml = api.byml
    source_static, source_dynamic = (byml.loads(raw(scene_path(STOCK, layer))) for layer in ('Static', 'Dynamic'))
    static = {'Actors': [], 'FilePath': WORK, 'PhiveHeader': source_static['PhiveHeader']}
    dynamic = {'Actors': [], 'FilePath': WORK}
    used, srts = identity((static, dynamic))
    copied, assets = [], {}

    def copy(source, placement, *, physical=False, stairs=False):
        if source not in assets:
            suffix = {ORGAN_SET: 'Set', TILE: 'FloorTile', WHITE_SKY: 'WhiteSky'}
            name = AREA + '_' + suffix.get(source, source.removeprefix(ROOM_PREFIX))
            if stairs:
                packs, _ = add_shell(name, source, tables, resource, raw, api, ROOM_RADIUS)
            else:
                packs, _ = api.static_props.make(name, source, source + '__Physical' if physical else None,
                                                 tables, resource, raw, api, radii=ROOM_RADIUS)
            maps.update(packs)
            assets[source] = name
        name = assets[source]
        transform = place(static, name, f'{AREA}/{placement["Hash"]}', placement['Translate'],
                          placement.get('Rotate', [0.] * 3), placement.get('Scale', [1.] * 3), used, srts, api)
        source_hash = placement['Hash']
        copied.append(dict(transform, actor=name, source_actor=source,
                           source_hash=int(source_hash) if isinstance(source_hash, int) else None))

    for number in ROOM_MESHES:
        source = f'{ROOM_PREFIX}{number:02}'
        item, = (actor for actor in source_static['Actors'] if actor['Gyaml'] == source)
        copy(source, item, physical=True, stairs=number in (2, 3))
    for tile in source_static['Actors']:
        if tile['Gyaml'] == TILE and tile.get('Dynamic', {}).get('DefaultDungeonRoomIndex') == 63:
            copy(TILE, tile)
    set_model, = (actor for actor in source_dynamic['Actors'] if actor['Gyaml'] == ORGAN_SET)
    copy(ORGAN_SET, set_model)
    # A stock inward-facing white dome covers the clear color behind the
    # windows/doorway. It has no body and doesn't change the room lighting.
    if resource.get(WHITE_SKY_PROJECT) <= 0:
        raise ValueError(f'The white sky model is not registered: {WHITE_SKY_PROJECT}')
    copy(WHITE_SKY, {'Hash': 'WhiteBackdrop', 'Translate': [.06, ROOM_Y - 6., -24.63], 'Scale': [4.] * 3})
    support, _, _ = make_runtime_actor(
        SUPPORT, 'FldObj_AirWall_Player', None, tables, resource, raw, api, ROOM_RADIUS,
        slab_bounds={'min': [-16.6, -.5, -16.6], 'max': [16.6, 0., 16.6]})
    maps.update(support)
    ground = place(static, SUPPORT, f'{AREA}/Ground', [.06, ROOM_Y - .015, -24.63],
                   [0.] * 3, [1.] * 3, used, srts, api)
    lower_anchor, = (actor for actor in source_static['Actors'] if actor['Hash'] == LOWER_LANDING_HASH)
    x, lower_y, z = lower_anchor['Translate']
    lower_ground = place(static, SUPPORT, f'{AREA}/LowerGround', [.06, lower_y - .015, -24.63],
                         [0.] * 3, [1.] * 3, used, srts, api)
    source_start, = [actor for actor in source_dynamic['Actors'] if actor['Hash'] == ARRIVAL_HASH]
    starts[AREA] = {}
    arrival = place_start(starts[AREA], START, f'{AREA}/Entrance', static, dynamic,
                          [x, lower_y + .08, z - 1.8], lower_anchor['Rotate'], api,
                          template=dict(source_start, Dynamic={'PosName': START}))
    starts[AREA][''] = dict(starts[AREA][START])
    return_pot = pot(dynamic, RETURN_POT, AREA, (x + 1.8, lower_y, z - 1.8), [0.] * 3, used, srts)

    settings = byml.loads(raw(banc_path(STOCK)))
    for key in ('DungeonParam', 'SceneBakeType', 'OptimizeChangeBancUnits', 'StaticCompoundMode',
                'StaticCompoundUnitSize', 'NavMeshSceneName', 'SariaSongPlaceMessageAdult'):
        settings.pop(key, None)
    settings.update(Banc={'Main': WORK}, IsEnableBakeAO=False, IsEnableBakeLight=False, IsEnableBakeLightResource=False,
                    IsEnableBakeTextureLOD=False, IsGenerateAutogenGameData=False, IsForceSwitchChildOrAdult=False)
    lighting = light_room(settings, maps, resource, raw, api, lower_y)
    params = banc_path(AREA)
    maps[params] = byml.dumps(settings)
    resource.need(params, len(maps[params]) + 8192)
    for layer, section in (('Static', static), ('Dynamic', dynamic)):
        path = scene_path(AREA, layer)
        maps[path] = byml.dumps(section)
        resource.need(path, len(maps[path]) + 65536)
    reference, = (row for row in registry if row['__RowId'] == STOCK)
    registry.append(dict(reference, __RowId=AREA, BancMain=WORK))
    return dict(area=AREA, source=STOCK, return_pot=return_pot, arrival=arrival, floor=ground, lower_floor=lower_ground,
                lower_landing_source=LOWER_LANDING_HASH, scenery=copied, lighting=lighting)
