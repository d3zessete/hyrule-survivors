"""Open the castle garden hallway from the adult pond house."""
from functools import partial
import math
from pathlib import Path

import character_talk as talk
import hall_clock
import pond_round
import waystone_travel as travel


CASTLE = 'HyruleCastle'
CASTLE_MUSIC = ('BGM_HyruleGarden', 'BGM_ZeldaGarden')
MARKET_MUSIC = 'BGM_Market'
AREA = 'LakeHyliaHousing_CommunityHall'
WORK_PATH = f'Work/Banc/Scene/LakeHyliaHousing/{AREA}.bcett.json'
TITLE = 'Lake Hylia Hall'
LOCATION_MESSAGES = 'LocationMsg/Location.msbt'
LOCATION_INFO = 'RSDB/Location.Product.111.rstbl.byml.zs'
LOCATION_AREAS = 'Banc/BancBasedResource/LocationArea.byml.zs'
DOOR = 'PondGableDoor'
ROOM_DOOR = AREA + 'ClosedDoor'
ENTRY = 'LakeHyliaHousing_DoorCheckCommunityHall'
ARRIVAL = 'CommunityHallEntrance'
RETURN = 'CommunityHallReturn'
EXIT = 'LakeHyliaHousing_CommunityHallExit'
ARRIVE_EVENT = 'LakeHyliaHousing_CommunityHallArrive'
DOOR_ACTORS = (ENTRY, EXIT)
FLOWS = (*DOOR_ACTORS, ARRIVE_EVENT)
EVENT_DONORS = {talk.event_name(EXIT): 'ShadowTemple_Gimmick_Departure',
                talk.event_name(ARRIVE_EVENT): 'FaroreWindArrive'}
INNER_AIRWALL = 'Land_HrlCastle_Airwall_Inner_Placed_A_01'
CAMERA_WALL = 'FldObj_AirWall_CameraSightAndCameraBody'
CAMERA_BARRIER = AREA + 'CameraBarrier'
PLAYER_WALL = 'FldObj_AirWall_Player'
PLAYER_WALL_SHAPE = 'FldObj_AirWall_Base_Body_0'
PLAYER_WALL_HASH = 9060983233839893363
PLAYER_BARRIER = AREA + 'PlayerBarrier'
LAKE_SIGN = 'MarketRowWindmill_Signboard'
MARKET_CHATTER = {
    'LowerHall': ('SoundLocator_MarketCrowd', 8116435014749867683),
    'Loft': ('SoundLocator_MarketCrowd_2', 17343902309828859660),
}
LIGHT = f'System/GameGraphics/LocationalLightPointSetting/{AREA}.game__gfx__LocationalLightPointSetting.bgyml'
WALKABLE_SHELLS = {
    'Garden': ('Land_HrlCastle_GardenInside_A', 17866635865733036048),
    'Storage': ('Land_HrlCastle_Storage_Room_A_01', 4549255924769785056),
    'Corridor': ('Land_HrlCastle_Corridor_Garden_A_01', 4463859878090044195),
    'Wisteria': ('Land_HrlCastle_Wisteria_Garden_A_01', 15925876317649602869),
    'FrontCastle': ('Land_HrlCastle_HyruleCastle_B', 17444362281939864136),
    'FrontGarden': ('Land_HrlCastle_Front_Garden_A_01', 12397280973737875582),
}
PACK_ACTORS = (*[AREA + name for name in WALKABLE_SHELLS], ROOM_DOOR, EXIT, CAMERA_BARRIER, PLAYER_BARRIER)
STORY_EVENTS = ('HyruleCastle_', 'HrlCastle_', 'GotoHyruleCastle_', 'DoorOfTime_', 'Get_StoneOfWater_')


def configure_travel(chart, *, area, start):
    from evfl.util import make_index

    from carpenter_flags import HALL_CLOCK_SHIFTED

    event = travel.EventGraph(chart)
    entering = area == AREA
    boot = talk.event_name(ARRIVE_EVENT) if entering else ''
    departure = pond_round.change_scene(event, 'Travel', area, start, boot=boot)
    load = departure.data.nxt.v
    flag = {'GameDataName': HALL_CLOCK_SHIFTED, 'Index': -1}
    mark = event.action('MarkClock', 'GameDataActor', 'EventTriggerSetGameDataBool',
                        dict(flag, Value=entering), load)
    shift = event.action('ShiftClock', hall_clock.ACTOR, hall_clock.COMMAND, {'TimeHour': 0, 'TimeMin': 0}, mark)
    ready = event.switch('ClockIsShifted', 'GameDataActor', 'EventQueryIsGameDataBool',
                         {int(entering): load, int(not entering): shift}, flag)
    departure.data.nxt = make_index(ready)
    adult = event.switch('IsAdult', 'GameDataActor', 'EventQueryIsGameDataBool', {1: departure},
                         {'GameDataName': travel.ERA, 'Index': -1})
    chart.entry_points[0].main_event = make_index(adult)
    chart.actors.pop(0)  # The travel flow uses only system actors.


def compile_assets(romfs, destination):
    from evfl.util import make_index
    from pond_playarea import compile_door

    hall_clock.compile_asset(romfs, destination)
    for actor, area, start in ((ENTRY, AREA, ARRIVAL), (EXIT, travel.ADULT, RETURN)):
        compile_door(actor, destination, (), partial(configure_travel, area=area, start=start), action=talk.OPEN_ACTION)

    def configure_arrival(chart):
        chart.events.clear()
        event = travel.EventGraph(chart)
        reveal = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                              {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1})
        chart.entry_points[0].main_event = make_index(reveal)
        chart.actors.pop(0)

    talk.compile_assets(ARRIVE_EVENT, destination, talk.message_file(ARRIVE_EVENT), ('Unused',),
                        configure=configure_arrival)


def clear_castle(scenes):
    actors = [actor for scene in scenes for actor in scene['Actors']]
    removed = {actor['Hash'] for actor in actors
               if actor['Gyaml'].startswith(('Npc_', 'Animal_Horse_'))
               or (actor['Gyaml'].startswith('FldObj_AirWall_') and actor['Gyaml'] != CAMERA_WALL)
               or actor['Gyaml'] in (INNER_AIRWALL, 'StartPos')
               or (actor['Gyaml'] == 'EventRequestActor'
                   and actor['Dynamic']['RequestEventName'].startswith(STORY_EVENTS))}
    # Remove the complete controller when any of its bound actors are absent.
    removed_groups = {group['Hash'] for scene in scenes for group in scene.get('AiGroups', [])
                      if any(ref['Reference'] in removed for ref in group['References'])}
    for scene in scenes:
        scene['Actors'] = [actor for actor in scene['Actors'] if actor['Hash'] not in removed]
        for actor in scene['Actors']:
            if actor['Gyaml'].startswith(('Land_HrlCastle_Plant_', 'Land_HrlCastle_Hedge_',
                                          'Land_HrlCastle_InnerMesh_')):
                actor['Bakeable'] = False
            if 'Links' in actor:
                actor['Links'] = [link for link in actor['Links'] if link['Dst'] not in removed]
        if 'AiGroups' in scene:
            scene['AiGroups'] = [group for group in scene['AiGroups'] if group['Hash'] not in removed_groups]
        for key in ('FarDeleteGroups', 'SimultaneousGroups'):
            if key in scene:
                scene[key] = [members for group in scene[key]
                              if len(members := [ref for ref in group if ref not in removed]) > 1]
    return [dict(hash=int(actor['Hash']), actor=actor['Gyaml']) for actor in actors if actor['Hash'] in removed]


def restore_market_music(lake, zone, resource, scene_path, api):
    from farore_well import identity
    from lake_details import place

    maps = lake['maps']
    path, dynamic_path = (scene_path(AREA, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (api.byml.loads(maps[p]) for p in (path, dynamic_path))
    used, srts = identity((static, dynamic))
    # The Mansion Garden uses its own copy of the castle placements.
    static['Actors'] = [actor for actor in static['Actors'] if actor['Gyaml'] != 'BGM_Silence']
    replaced = []
    for actor in static['Actors']:
        if actor['Gyaml'] in CASTLE_MUSIC:
            actor['Gyaml'] = MARKET_MUSIC
            replaced.append(int(actor['Hash']))
    # Use the stock Market area player so the engine can choose and sequence its cues.
    center = zone['center']
    area = place(static, 'Area', f'{AREA}/MusicArea', center, [0.] * 3, zone['scale'], used, srts, api)
    track = place(static, MARKET_MUSIC, f'{AREA}/Music', center, [0.] * 3, [1.] * 3, used, srts, api)
    actor = static['Actors'][-1]
    actor['Links'] = [{'Name': 'Reference', 'Gyaml': 'Reference', 'Src': actor['Hash'],
                       'Dst': api.byml.U64(area['hash'])}]
    previous = len(maps[path])
    maps[path] = api.byml.dumps(static)
    resource.need(path, resource.get(path) + max(0, len(maps[path]) - previous))
    lake['report']['community_hall']['music'] = dict(actor=MARKET_MUSIC, track=track, area=area, replaced=replaced)


def add_castle_assets(scenes, radii, maps, shared, resource, raw, scene_path, api):
    from light_temple import add_shell
    from pond_playarea import DOOR_MODEL

    byml, fmt = api.byml, api.fmt
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    placements = {actor['Hash']: (actor, layer) for layer, scene in zip(('Static', 'Dynamic'), scenes, strict=True)
                  for actor in scene['Actors']}
    shells = []
    for name, (source, source_hash) in WALKABLE_SHELLS.items():
        actor, layer = placements[source_hash]
        if actor['Gyaml'] != source:
            raise ValueError(f'Unexpected castle shell reference {source_hash}')
        replacement = AREA + name
        files, shapes = add_shell(replacement, source, tables, resource, raw, api, radii)
        maps.update(files)
        actor.update(Gyaml=replacement, Bakeable=False)
        shells.append(dict(shapes, actor=replacement, source_actor=source, source_hash=source_hash,
                           source_scene=scene_path(CASTLE, layer)))

    files, door = api.static_props.make(ROOM_DOOR, DOOR_MODEL, DOOR_MODEL + '__Physical',
                                        tables, resource, raw, api, body_hit_mask='HitOnlyPlayer')
    maps.update(files)
    maps.update(runtime_air_wall(CAMERA_BARRIER, CAMERA_WALL, CAMERA_WALL + '_Body_0', tables, resource, raw, api))
    maps.update(runtime_air_wall(PLAYER_BARRIER, PLAYER_WALL, PLAYER_WALL_SHAPE,
                                 tables, resource, raw, api, hit_mask='HitOnlyPlayer'))
    for path, rows in tables.items():
        binary = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(binary) - len(shared[path]))
        shared[path] = binary
    return shells, door


def runtime_air_wall(actor, source, shape, tables, resource, raw, api, *, hit_mask=None):
    # The stock air walls rely on the original scene's baked physics.
    files, _ = api.static_props.make(actor, source, shape, tables, resource, raw, api,
                                     body_layer='GroundHighRes', body_hit_mask=hit_mask)
    path, = files
    pack = api.zstool.Sarc(files[path])
    members = {name: pack.read(name) for name in pack.names()}
    body_path = api.paths(actor)['body']
    body = api.byml.loads(members[body_path])
    body['SubLayerEntity'] = 'AirWall'
    if hit_mask is None:
        body.pop('EnableLayerHitMask', None)
    members[body_path] = api.byml.dumps(body)
    files[path] = api.zsmod.sarc_pack(members, like=files[path])
    resource.need(body_path, len(members[body_path]) + 8192)
    resource.need(path, len(files[path]) + 65536)
    return files


def place_arch_door(scenes, config, model, api):
    from farore_well import identity
    from lake_details import place

    _, dynamic = scenes
    used, srts = identity(scenes)
    doorway = config['doorway']
    yaw = math.radians(config['door_yaw_degrees'])
    rotation = [0., yaw, 0.]
    scale = [config['door_scale']] * 3
    position = api.static_props.fit(model, doorway[::2], doorway[1], rotation, scale, api)
    door = place(dynamic, ROOM_DOOR, AREA + '/Door', position, rotation, scale, used, srts, api)

    depth = (model['ModelAabbMax']['Z'] - model['ModelAabbMin']['Z']) * scale[2]
    handles = []
    for side, angle in ((-1, yaw + math.pi), (1, yaw)):
        position = api.local_offset(doorway, rotation, [0., 1., side * (depth / 2 + .10)])
        item = place(dynamic, EXIT, f'{EXIT}/{side}', position, [0., angle, 0.], [1.] * 3, used, srts, api)
        handles.append(item)
    return dict(door, threshold=doorway), handles


def cover_weapon_racks(static, dynamic, config, model, api):
    from farore_well import identity
    from lake_adult import CRATES, place_crate_stacks

    storage, = [a for a in static['Actors'] if a['Hash'] == WALKABLE_SHELLS['Storage'][1]]
    origin = storage['Translate']
    floor = origin[1] + config['crate_rack_mesh']['floor_offset']
    used, srts = identity((static, dynamic))
    placements = []
    for rack in config['crate_stacks']:
        center = [a + b for a, b in zip(origin, rack['rack_center'], strict=True)]
        stack = dict(rack, center_xz=center[::2], ground_y=floor)
        placed, = place_crate_stacks((stack,), dynamic, model, AREA, used, srts, api)
        shape = api.market_groups.bounds(model, placed['rotation'], placed['scale'], placed['position'], api)
        lo, hi = shape['min'], shape['max']
        half = rack['rack_half_extents']
        if any(low > c - h or high < c + h for low, high, c, h in zip(lo, hi, center, half, strict=True)):
            raise ValueError(f'The {rack["id"]} crate does not span its weapon mesh bounds')
        placements.append(dict(placed, rack_center=center, rack_half_extents=half))
    return dict(actor=CRATES, rack_mesh=config['crate_rack_mesh'], placements=placements)


def place_market_chatter(static, zones, used, srts, raw, scene_path, api):
    from lake_details import place

    source = scene_path('Market_Child', 'Static')
    market = {actor['Hash']: actor for actor in api.byml.loads(raw(source))['Actors']}
    placements = {}
    for name, (actor, donor_hash) in MARKET_CHATTER.items():
        if market[donor_hash]['Gyaml'] != actor:
            raise ValueError(f'Unexpected Market crowd sound locator for {name}')
        center, scale = zones[name]
        locator = place(static, actor, f'{AREA}/Chatter/{name}', center, [0.] * 3, scale, used, srts, api)
        placements[name] = dict(locator, actor=actor, source_scene=source, source_hash=donor_hash)
    return placements


def set_location(settings, public_location, static, maps, resource, raw, api, *, scene=AREA, title=TITLE):
    location = public_location.replace(f'/{CASTLE}.', f'/{scene}.')
    area, = [actor for actor in static['Actors'] if actor['Gyaml'] == 'LocationArea'
             and actor['Dynamic']['Location'] == CASTLE]
    area['Dynamic']['Location'] = scene
    old_info = maps[LOCATION_INFO] if LOCATION_INFO in maps else raw(LOCATION_INFO)
    info = api.byml.loads(old_info)
    donor, = [row for row in info if row['__RowId'] == public_location]
    info.append(dict(donor, __RowId=location))
    maps[LOCATION_INFO] = api.byml.dumps(sorted(info, key=lambda row: row['__RowId']))
    old_areas = maps[LOCATION_AREAS] if LOCATION_AREAS in maps else raw(LOCATION_AREAS)
    areas = api.byml.loads(old_areas)
    areas[scene] = dict(areas[CASTLE], Zone=[dict(zone, LocationName=location) for zone in areas[CASTLE]['Zone']])
    maps[LOCATION_AREAS] = api.byml.dumps(areas)
    for path, original in ((LOCATION_INFO, old_info), (LOCATION_AREAS, old_areas)):
        resource.need(path, resource.get(path) + len(maps[path]) - len(original) + 8192)
    settings['BaseLocation'] = location
    return dict(name=title, label=scene, location=location)


def place_barrier(dynamic, actor, label, bounds, used, srts, api, *, frame=None):
    from lake_details import place

    lo, hi = bounds
    dimensions = [b - a for a, b in zip(lo, hi, strict=True)]
    if min(dimensions) <= 0.:
        raise ValueError(f'Invalid bounding box for {label}')
    # The native four-metre box is centred in X/Z and starts at Y=0.
    position = [(lo[0] + hi[0]) / 2, lo[1], (lo[2] + hi[2]) / 2]
    rotation = [0.] * 3
    if frame is not None:
        origin, rotation = frame
        position = api.local_offset(origin, rotation, position)
    scale = [length / 4. for length in dimensions]
    placed = place(dynamic, actor, label, position, rotation, scale, used, srts, api)
    return dict(placed, actor=actor, bounds={'min': lo, 'max': hi})


def place_camera_walls(dynamic, bounds, used, srts, api, *, scene=AREA, frame=None, project=None):
    from carpenter_flags import LOADED
    from pedestal_quest import presence

    walls = {}
    for name, box in bounds.items():
        walls[name] = place_barrier(dynamic, CAMERA_BARRIER, f'{scene}/Camera/{name}', box, used, srts, api, frame=frame)
        if project is not None:
            dynamic['Actors'][-1]['Presence'] = presence(LOADED[project])
    return walls


def add_kakariko_camera(village, variants, facade, shared, scene_path, api):
    from farore_well import identity

    wall = 'MarketRowWindmill_EndClosure'
    row_asset = 'MarketRowWindmill_Row'
    models = {row['__RowId']: row for row in api.byml.loads(shared[api.fmt.ACTORINFO])
              if row['__RowId'] in (wall, row_asset)}
    report = village['report']
    report['end_closure_camera'] = {}
    report['housing_row_camera'] = {}
    for variant in variants:
        static, dynamic = (api.byml.loads(village['maps'][scene_path(variant, layer)])
                           for layer in ('Static', 'Dynamic'))
        groups = {'EndWall': [], 'FrontSkirt': []}
        for actor in dynamic['Actors']:
            if actor['Gyaml'] == wall:
                rotation = actor['Rotate']
                group = 'EndWall' if rotation[0] else 'FrontSkirt'
                groups[group].append(api.market_groups.bounds(
                    models[wall], rotation, actor['Scale'], actor['Translate'], api))
        bounds = {}
        for name, panels in groups.items():
            lo = [min(panel['min'][axis] for panel in panels) for axis in range(3)]
            hi = [max(panel['max'][axis] for panel in panels) for axis in range(3)]
            thickness_axis = 2 if name == 'EndWall' else 0
            lo[thickness_axis] -= .25
            hi[thickness_axis] += .25
            lo[1] -= .25
            bounds[name] = (lo, hi)
        used, srts = identity((static, dynamic))
        walls = place_camera_walls(dynamic, bounds, used, srts, api, scene=variant, project='B')
        report['end_closure_camera'][variant] = walls

        row, = [actor for actor in dynamic['Actors'] if actor['Gyaml'] == row_asset]
        model_bounds = api.market_groups.bounds(models[row_asset], row['Rotate'], row.get('Scale', [1.] * 3),
                                                row['Translate'], api)
        _, floor, north = model_bounds['min']
        rear, roof, south = model_bounds['max']
        front = min(part['x'][0] for part in facade.values())
        bottom, top = floor - .3, roof + .15
        north, south = north - .12, south + .12
        thickness = .4
        row_bounds = {
            'RowRear': ([rear - thickness, bottom, north], [rear, top, south]),
            'RowNorthEnd': ([front, bottom, north], [rear, top, north + thickness]),
            'RowSouthEnd': ([front, bottom, south - thickness], [rear, top, south]),
            'RowRoof': ([front, top - thickness, north], [rear, top, south]),
        }
        # Follow the stepped facade. The working middle door gets only a lintel
        # across its opening so the camera can follow Link into the furnished room.
        for name, part in facade.items():
            outer_x, inner_x = part['x']
            start, end = part['z']
            row_bounds[name] = ([outer_x, part.get('bottom_y', bottom), north if start is None else start],
                                [inner_x, top, south if end is None else end])
        row_walls = place_camera_walls(dynamic, row_bounds, used, srts, api, scene=variant, project='B')
        report['housing_row_camera'][variant] = row_walls
        path = scene_path(variant, 'Dynamic')
        village['maps'][path] = api.byml.dumps(dynamic)
        next(layer for layer in report['scenes'][variant] if layer['path'] == path)['added'] += len(walls) + len(row_walls)


def add(lake, config, radii, shared, resource, raw, scene_path, banc_path, api, *,
        furnishings, guests, pond_route):
    from carpenter_flags import HALL_CLOCK_SHIFTED, HALL_PAIR, LOADED
    from farore_well import START_POSITIONS, identity, place_start
    from hall_furnishings import add as furnish
    from lake_adult import CRATES
    from lake_details import place
    from light_temple import add_lighting
    from pedestal_quest import presence
    from pond_playarea import BANC_INFO, DOOR_MODEL, LAMP, POINT
    import hall_guests
    import pond_zora

    byml, fmt = api.byml, api.fmt
    maps = lake['maps']
    hall_clock.add_pack(maps, resource, raw, api)
    arrival_flow = talk.flow_path(ARRIVE_EVENT)
    maps[arrival_flow] = (talk.ASSETS / Path(arrival_flow).name).read_bytes()
    resource.need(arrival_flow, len(maps[arrival_flow]) + 8192)
    stock_paths = [scene_path(CASTLE, layer) for layer in ('Static', 'Dynamic')]
    static, dynamic = (byml.loads(raw(path)) for path in stock_paths)
    template, = [a for a in dynamic['Actors'] if a['Gyaml'] == 'StartPos' and a.get('Name') == 'EntrancePos']
    removed = clear_castle((static, dynamic))
    shells, door_asset = add_castle_assets((static, dynamic), radii, maps, shared, resource, raw, scene_path, api)
    models = {row['__RowId']: row for row in byml.loads(shared[fmt.ACTORINFO])}
    room_door, handles = place_arch_door((static, dynamic), config, models[DOOR_MODEL], api)
    door_stop, approach = pond_zora.hall_stops(pond_route, static, room_door, api)
    gate = HALL_PAIR
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    partner = api.local_offset(door_stop, room_door['rotation'], pond_route['hall_partner_offset'])
    facing_partner = math.atan2(partner[0] - door_stop[0], partner[2] - door_stop[2])
    hall_pair = (
        (pond_zora.HALL_ZORA, pond_zora.MOVEMENT_DONOR, (door_stop, [0., facing_partner, 0.]), approach,
         pond_zora.THINK),
        (pond_zora.HALL_WOMAN, pond_zora.WOMAN_DONOR,
         (partner, [0., facing_partner + math.pi, 0.]),
         ([approach[0][0] - 1.15, *approach[0][1:]], approach[1]), pond_zora.ITCHY),
    )
    routes = []
    used, srts = identity((static, dynamic))
    for actor, donor, night_spot, home, idle in hall_pair:
        flow = (talk.ASSETS / Path(talk.flow_path(actor)).name).read_bytes()
        maps.update(pond_zora.add_pack(pond_route, flow, tables, resource, raw, api, actor=actor, donor=donor,
                                      hall=True))
        routes.append(pond_zora.add_route(static, AREA, night_spot, home, gate, used, srts, api,
                                         actor=actor, donor=donor, waypoints=[], guide_end=night_spot,
                                         guide_idle=idle, guide_start=home[0]))
    pond_zora.add_presence(static, pond_zora.HALL_PRESENCE, [(route['actor'], route) for route in routes],
                           used, maps, resource, api)
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data
    crate_stacks = cover_weapon_racks(static, dynamic, config, models[CRATES], api)
    storage, = [a for a in static['Actors'] if a['Hash'] == WALKABLE_SHELLS['Storage'][1]]
    furniture = furnish((static, dynamic), AREA, furnishings, maps, shared, resource, raw, api,
                        storage_floor=storage['Translate'][1])
    bedroom = furniture['bedroom']
    left, right = bedroom['footprint']['yard_arch_x_span']
    near, far = bedroom['footprint']['walkway_z_span']
    floor = bedroom['floor_y']
    used, srts = identity((static, dynamic))
    guests = hall_guests.add(guests, dynamic, {'lower': storage['Translate'][1], 'upper': floor},
                            furniture['serving'], used, srts, maps, shared, resource, raw, scene_path, api)
    settings = byml.loads(raw(banc_path(CASTLE)))
    location = set_location(settings, settings['BaseLocation'], static, maps, resource, raw, api)
    chatter = place_market_chatter(static, config['chatter_zones'], used, srts, raw, scene_path, api)
    for label, at, dimensions in (
            ('Storage', [-14.9, 126.4, -199.6], [33., 10.5, 15.4]),
            ('Bedroom', [(left + right) / 2, floor - .15, (near + far) / 2], [right - left, 4.6, far - near])):
        place(static, 'IndoorAreaBox', f'{AREA}/Lighting/{label}', at, [0.] * 3, dimensions, used, srts, api)
    camera_walls = place_camera_walls(dynamic, config['camera_bounds'], used, srts, api)
    stove_wall = place_barrier(dynamic, PLAYER_BARRIER, f'{AREA}/Collision/BedroomWest',
                               config['camera_bounds']['BedroomWest'], used, srts, api)
    bedroom['stove_wall'] = dict(stove_wall, source_actor=PLAYER_WALL, source_scene=stock_paths[1],
                                source_hash=PLAYER_WALL_HASH, collision_shape=PLAYER_WALL_SHAPE)

    old_starts = shared[START_POSITIONS]
    starts = byml.loads(old_starts)
    starts[AREA] = {}
    facing = [0., math.radians(config['door_yaw_degrees']) - math.pi, 0.]
    arrival = api.local_offset(config['doorway'], facing, [0., 0., config['arrival_depth_m']])
    # The storage room's stone floor at the arrival point is 5.9 mm below its origin.
    arrival[1] = storage['Translate'][1] - .0059
    arrival_id = place_start(starts[AREA], ARRIVAL, AREA + ARRIVAL, static, dynamic, arrival, facing, api,
                             template=template)
    starts[AREA][''] = dict(starts[AREA][ARRIVAL])
    for layer, scene, source in zip(('Static', 'Dynamic'), (static, dynamic), stock_paths, strict=True):
        scene['FilePath'] = WORK_PATH
        path = scene_path(AREA, layer)
        maps[path] = byml.dumps(scene)
        overhead = max(resource.get(source) - len(raw(source)), 0)
        resource.need(path, len(maps[path]) + overhead + 65536)

    lamps = []
    for fixture in furniture['ceiling']:
        if fixture['actor'] in (LAMP, 'Land_HrlCity_ShopBombBoring_Inside_CeilingLamp_Small_01'):
            lo, hi = (fixture['bounds'][key] for key in ('min', 'max'))
            lamps.append(dict(name=f'{AREA}_Lamp_{fixture["hash"]}',
                              position=[(lo[0] + hi[0]) / 2, lo[1] + .12, (lo[2] + hi[2]) / 2]))
    main_lamp, *additional_lamps = lamps
    lighting = add_lighting(AREA, LIGHT, 4150., [*config['light_positions'], main_lamp['position']],
                            maps, resource, raw, api, accents=({'setting': POINT, 'lights': additional_lamps},),
                            intensity=36., radius=1.35)
    stock_lights = byml.loads(raw(api.LIGHT_SCENE.format(CASTLE)))
    lights = byml.loads(maps[lighting])
    lights['GroupSetting'].update(stock_lights['GroupSetting'])
    maps[lighting] = byml.dumps(lights)
    resource.need(lighting, len(maps[lighting]) + 32768)

    for key in ('StaticCompoundMode', 'StaticCompoundUnitSize', 'SceneBakeType', 'OptimizeChangeBancUnits'):
        settings.pop(key, None)
    settings.update(Banc={'Main': WORK_PATH}, IsForceSwitchChildOrAdult=False, NavMeshSceneName=CASTLE,
                    IsGenerateAutogenGameData=False,
                    LocationalLightScenePlacement=fmt.work(lighting))
    maps[banc_path(AREA)] = byml.dumps(settings)
    old_registry = shared[BANC_INFO]
    registry = byml.loads(old_registry)
    donor, = [row for row in registry if row['__RowId'] == CASTLE]
    # Keep the hall's music and crowd emitters, but suppress the stock dawn/dusk signals here.
    registry.append(dict(donor, __RowId=AREA, BancMain=WORK_PATH, IsEnabledTimeSound=False))
    shared[BANC_INFO] = byml.dumps(sorted(registry, key=lambda row: row['__RowId']))
    resource.need(BANC_INFO, resource.get(BANC_INFO) + len(shared[BANC_INFO]) - len(old_registry))

    field_paths = [scene_path(travel.ADULT, layer) for layer in ('Static', 'Dynamic')]
    field_static, field_dynamic = (byml.loads(maps[path]) for path in field_paths)
    check = lake['report']['pond_play_area']['door_checks'][DOOR]
    door, = [actor for actor in field_dynamic['Actors'] if actor['Hash'] == check['door']]
    x, _, z = check['position']
    return_position = api.local_offset([x, door['Translate'][1], z], door['Rotate'], config['lake_return_offset'])
    return_id = place_start(starts[travel.ADULT], RETURN, travel.ADULT + RETURN, field_static, field_dynamic,
                            return_position, door['Rotate'], api)
    field_used, field_srts = identity((field_static, field_dynamic))
    frame = lake['report']['neighborhood']['frames']['pondFront']
    field_cameras = place_camera_walls(field_dynamic, config['pond_camera_facades'], field_used, field_srts, api,
                                       scene=travel.ADULT, frame=frame, project='D')
    field_cameras.update(place_camera_walls(field_dynamic, config['lab_camera_facades'], field_used, field_srts, api,
                                           scene=travel.ADULT, project='C'))
    sign = place(field_dynamic, LAKE_SIGN, f'{AREA}/WoodenSign', api.local_offset(*frame, config['lake_sign_mount']),
                 [0., frame[1][1] + math.pi, 0.], [1.] * 3, field_used, field_srts, api)
    field_dynamic['Actors'][-1]['Presence'] = presence(LOADED['D'])
    maps[field_paths[1]] = byml.dumps(field_dynamic)
    next(layer for layer in lake['report']['scenes'][travel.ADULT]
         if layer['path'] == field_paths[1])['added'] += 2 + len(field_cameras)

    shared[START_POSITIONS] = byml.dumps(starts)
    resource.need(START_POSITIONS, resource.get(START_POSITIONS) + len(shared[START_POSITIONS]) - len(old_starts))
    lake['report']['community_hall'] = dict(
        scene=AREA, source_scene=CASTLE, door=check, sign=dict(sign, actor=LAKE_SIGN),
        field_cameras=field_cameras,
        entry_event=talk.event_name(ENTRY), removed=removed,
        clock=dict(offset_hours=12, saved_flag=HALL_CLOCK_SHIFTED, time_signals=False),
        shells=shells, room_door=dict(door_asset, **room_door), crate_stacks=crate_stacks,
        lighting=lighting, chatter=chatter, location=location, camera_walls=camera_walls, guests=guests,
        arrival=dict(name=ARRIVAL, hash=arrival_id, position=arrival, rotation=facing),
        exit=dict(placements=handles, event=talk.event_name(EXIT)), resident=routes[0], dance_partner=routes[1],
        return_start=dict(name=RETURN, hash=return_id, position=return_position, rotation=door['Rotate']), **furniture)
