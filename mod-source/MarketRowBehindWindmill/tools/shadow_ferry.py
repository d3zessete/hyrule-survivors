"""Provide Child Link a route from the lower ferry walkway to the dock."""
import math
from pathlib import Path

import carpenter_prototype as prototype
import character_talk as talk
import ferry_bubbles
import ferry_witches
import forest_temple_warp as forest
import fortress_visit
import outfit_state
import pedestal_quest as quest

BLOCK_LOGIC_DONOR = 'Logic/ShadowTemple_Level_Room_B3FB4F_J_Prefab_8554.logic.module.ainb'
BLOCK_LOGIC = 'Logic/MarketRowWindmill_ShadowFerryBlock.logic.module.ainb'
SHIP_LOGIC_DONOR = 'Logic/ShadowTemple_Level_Room_B3FB4F_J_Prefab_0d87.logic.module.ainb'
SHIP_LOGIC = 'Logic/MarketRowWindmill_ShadowFerryShip.logic.module.ainb'
SAIL_EVENT = 'MarketRowWindmill_ShadowFerrySail'
DEPARTURE_FLAG = 'ShadowTemple_RoomB3FB4FJ_Departure'
DEPARTURE_EVENT = 2242922501158856278
OCARINA_POINT = 10482481282363061953
OCARINA_PROXY = 6507992687031699623
SAIL_AREA = 'Area_ChildFerrySail'
SAIL_REQUEST = 'EventRequestActor_ChildFerrySail'
INTRO_AREA = 'Area_ChildFerryWitchesIntro'
INTRO_REQUEST = 'EventRequestActor_ChildFerryWitchesIntro'
ARRIVAL_REQUEST = 'EventRequestActor_ChildFerryWitchesArrival'
SHIP = 4994605815279638863
STALFOS = (8417828195092526960, 3691361476015309359)
FENCE = 'MarketRowWindmill_ShadowFerryFence'
LADDER = 'MarketRowWindmill_ShadowFerryLadder'


def add(config, files, raw, resource, scene_path, tables, identity, api):
    from lake_details import place

    static_path, dynamic_path = (scene_path(quest.SHADOW, layer) for layer in ('Static', 'Dynamic'))
    static, dynamic = (api.byml.loads(files[path]) for path in (static_path, dynamic_path))
    used, srts = identity((static, dynamic))
    block, = [a for a in static['Actors'] if a['Hash'] == config['block']]
    if block['Gyaml'] != 'Obj_MovableBox_A_05' or block['Dynamic']['DefaultDungeonRoomIndex'] != config['room']:
        raise ValueError('Unexpected Shadow Temple ferry block')
    group, = [g for g in static['AiGroups'] if g['Logic'].endswith('/' + Path(BLOCK_LOGIC_DONOR).stem + '.ain')
              and any(r['Reference'] == block['Hash'] for r in g['References'])]
    group['Logic'] = fortress_visit.work_path(BLOCK_LOGIC)
    for path, donor in ((BLOCK_LOGIC, BLOCK_LOGIC_DONOR), (SHIP_LOGIC, SHIP_LOGIC_DONOR)):
        files[path] = (talk.ASSETS / Path(path).name).read_bytes()
        prototype.reserve(files, resource, raw, path, donor)

    report = {'room_id': config['room'], 'block': config['block'], 'block_logic': BLOCK_LOGIC}
    report['sail'] = place_sail_control(static, used, srts, api)
    report['witches'] = place_witches(config, static, used, srts, raw, scene_path, api)
    ferry_bubbles.add_red_pack(files, raw, resource, tables, api, config['bubble_waves']['Red']['attack_speed_mps'])
    hull, = [a for a in static['Actors'] if a['Hash'] == SHIP]
    deck, = [a for a in static['Actors'] if a['Hash'] == OCARINA_POINT]
    barrier = config['stern_barrier']
    center = [barrier['stern_offset_m'], deck['Translate'][1] - hull['Translate'][1] - .2 + barrier['height_m'] / 2, 0.]
    size = [barrier['thickness_m'], barrier['height_m'], barrier['width_m']]
    report['stern_barrier'] = ferry_witches.packs(files, raw, resource, tables, api, center, size)
    for actor in (ferry_witches.INTRO, ferry_witches.SPEECH):
        speech = talk.flow_path(actor)
        files[speech] = (talk.ASSETS / Path(speech).name).read_bytes()
        resource.need(speech, len(files[speech]) + 8192)
    for role, actor, layer in (('fence', FENCE, 'GroundObject'), ('ladder', LADDER, 'GroundHighRes')):
        spec = config[role]
        source_path = scene_path(spec['source_scene'], spec['source_layer'])
        source = spec['source_actor']
        donor_scene = api.byml.loads(raw(source_path))
        if not any(a['Hash'] == spec['source_hash'] and a['Gyaml'] == source for a in donor_scene['Actors']):
            raise ValueError(f'Unexpected Shadow Temple ferry {role} donor')
        pack, info = api.static_props.make(actor, source, f'{source}__Physical', tables, resource, raw, api,
                                           body_layer=layer)
        files.update(pack)
        rotation = [0., math.radians(spec['yaw']), 0.]
        placement = place(dynamic, actor, f'{quest.SHADOW}/Child/{role}', spec['position'], rotation,
                          spec['scale'], used, srts, api)
        dynamic['Actors'][-1].update(Presence=quest.presence(quest.CHILD),
                                     Dynamic={'DefaultDungeonRoomIndex': config['room']})
        report[role] = dict(info, **placement, source_scene=source_path, source_hash=spec['source_hash'])
    report['ladder']['bridge_height'] = config['ladder']['bridge_height']
    boarding, = [a for a in dynamic['Actors'] if a['Hash'] == config['ladder']['boarding_anchor']
                 and a.get('Name') == 'StartPos_SageOfShadow_BattleOnShip']
    report['ladder']['boarding_anchor'] = int(boarding['Hash'])
    files.update({static_path: api.byml.dumps(static), dynamic_path: api.byml.dumps(dynamic)})
    return report


def place_sail_control(static, used, srts, api):
    actors = {a['Hash']: a for a in static['Actors']}
    group, = [g for g in static['AiGroups'] if g['Logic'].endswith('/' + Path(SHIP_LOGIC_DONOR).stem + '.ain')]
    group['Logic'] = fortress_visit.work_path(SHIP_LOGIC)
    for actor_id in (DEPARTURE_EVENT, OCARINA_POINT, OCARINA_PROXY):
        actors[actor_id]['Presence'] = quest.presence(quest.CHILD, negated=True)

    area_ref, = [r for r in group['References'] if r['Id'] == 'Area_1fb6']
    point = actors[OCARINA_POINT]['Translate']
    area = fortress_visit.clone_placement(actors[area_ref['Reference']], f'{SAIL_EVENT}/Area', used, srts, api)
    area.update(Translate=[point[0], point[1] + .6, point[2]], Scale=[1.75, 1.25, 1.75],
                Presence=quest.presence(quest.CHILD))
    # The confirmation requests a local event without binding the actors
    # used by the stock story cutscene.
    request = fortress_visit.clone_placement(actors[DEPARTURE_EVENT], SAIL_EVENT, used, srts, api)
    del request['Links']
    request.update(Translate=point, Dynamic={'RequestEventName': SAIL_EVENT}, Presence=quest.presence(quest.CHILD))
    static['Actors'].extend((area, request))
    group['References'].extend({'Id': name, 'Path': name, 'Reference': a['Hash']}
                               for name, a in ((SAIL_AREA, area), (SAIL_REQUEST, request)))
    return {'logic': SHIP_LOGIC, 'prompt_event': SAIL_EVENT, 'area': int(area['Hash']),
            'request': int(request['Hash']), 'position': point}


def place_witches(config, static, used, srts, raw, scene_path, api):
    actors = {a['Hash']: a for a in static['Actors']}
    group, = [g for g in static['AiGroups'] if g['Logic'] == fortress_visit.work_path(SHIP_LOGIC)]
    ship = actors[SHIP]
    rail, = [rail for rail in static['Rails'] if rail['Hash'] == ship['Rails'][0]['Dst']]
    start, end = (point['Translate'] for point in rail['Points'])
    layout = config['witches']
    rail_length = math.dist(start, end)
    if not 0 < layout['entry_distance_m'] < rail_length or math.dist(start[1:], end[1:]) > .01:
        raise ValueError('Expected a straight Shadow Temple ferry rail along X')
    fraction = layout['entry_distance_m'] / rail_length
    entry = [a + (b - a) * fraction for a, b in zip(start, end, strict=True)]
    room = {'DefaultDungeonRoomIndex': config['room']}
    child = quest.presence(quest.CHILD)
    for actor_id in STALFOS:
        stalfos = actors[actor_id]
        if stalfos['Gyaml'] != 'Enemy_Stalfos' or stalfos['Dynamic']['DefaultDungeonRoomIndex'] != config['room']:
            raise ValueError('Unexpected Shadow Temple ferry Stalfos')
        stalfos['Presence'] = quest.presence(quest.CHILD, negated=True)

    def add(template, name, position, **updates):
        actor = fortress_visit.clone_placement(template, name, used, srts, api)
        actor.update(Translate=position, Presence=child, **updates)
        static['Actors'].append(actor)
        group['References'].append({'Id': name, 'Path': name, 'Reference': actor['Hash']})
        return actor

    area_donor, = [r['Reference'] for r in group['References'] if r['Id'] == 'Area_fd09']
    request = add(actors[DEPARTURE_EVENT], ARRIVAL_REQUEST, end,
                  Dynamic=dict(room, RequestEventName=ferry_witches.EVENT))
    del request['Links']
    intro_area = add(actors[area_donor], INTRO_AREA, entry, Scale=[2., 5., 10.])
    opening = add(actors[DEPARTURE_EVENT], INTRO_REQUEST, entry,
                  Dynamic=dict(room, RequestEventName=ferry_witches.INTRO_EVENT))
    del opening['Links']
    spirit_path = scene_path(quest.SPIRIT, 'Static')
    spirit = {a['Hash']: a for a in api.byml.loads(raw(spirit_path))['Actors']}
    placed = []
    for donor, actor, donor_id, side in ferry_witches.WITCHES:
        template = spirit[donor_id]
        if template['Gyaml'] != donor:
            raise ValueError(f'Unexpected Spirit Temple donor for {actor}')
        offset = ferry_witches.flank_offset(layout, end[0] - start[0], side)
        position = [coord + delta for coord, delta in zip(entry, offset, strict=True)]
        yaw = math.atan2(-offset[0], -offset[2])
        witch = add(template, actor, position, Gyaml=actor, Name=actor,
                    Rotate=[0., yaw, 0.], Dynamic=dict(room, Drop__DropTable='None'))
        del witch['Links']
        placed.append({'actor': actor, 'hash': int(witch['Hash']), 'position': position,
                       'donor_actor': donor, 'donor_scene': spirit_path, 'donor_hash': donor_id,
                       'shapes': [f'{ferry_witches.KOTAKE}_cct_Standing', f'{ferry_witches.KOTAKE}_Tgt_Body']})
    blue_scene = scene_path('ForestTemple', 'Static')
    blue, = [a for a in api.byml.loads(raw(blue_scene))['Actors'] if a['Hash'] == 6231842766408940914]
    sources = {'Red': (scene_path(quest.SHADOW, 'Static'), actors[15559951937083482326]),
               'Blue': (blue_scene, blue)}
    waves = ferry_bubbles.route_waves(start[0], end[0], ship['Dynamic']['Actor_RailLiftMoveSpeed'])
    deck = actors[OCARINA_POINT]['Translate']
    for wave in waves:
        color = wave['color']
        wave_layout = config['bubble_waves'][color]
        source_scene, template = sources[color]
        if template['Gyaml'] != 'Enemy_Bubble_' + color:
            raise ValueError(f'Unexpected stock {color} Bubble')
        dynamic = dict(template['Dynamic'], **room, BubbleBase_IsEschewAbyss=False)
        if color == 'Red':
            # The stock Appear action rises at least this far before its attack.
            dynamic.update(ApperMinHeightLimit=wave_layout['minimum_rise_m'], BubbleBase_IsUseCustomPerceptionRange=False)
            dynamic.pop('BubbleBase_UseCustomPerceptionRangeName', None)
        wave['actors'] = []
        for name, row, direction in ferry_bubbles.launches(wave):
            height = wave_layout['height_from_deck_m']
            lateral = direction * wave_layout['lateral_m']
            if color == 'Blue' and abs(direction) == .5:
                height += wave_layout['inner_lane_raise_m']
                lateral += math.copysign(wave_layout['inner_lane_outward_m'], direction)
            position = [wave['start_x'] - wave_layout['forward_m'][row],
                        deck[1] + height,
                        start[2] + lateral]
            if color == 'Red':
                middle = wave['start_x'] + deck[0] - start[0]
                yaw = math.atan2(middle - position[0], start[2] - position[2])
            else:
                yaw = 0. if direction < 0 else math.pi
            rotation = [0., yaw, 0.]
            bubble = add(template, name, position, Gyaml=ferry_bubbles.RED if color == 'Red' else template['Gyaml'],
                         Name=name, Dynamic=dynamic, Rotate=rotation)
            bubble.pop('Links', None)
            wave['actors'].append({'hash': int(bubble['Hash']), 'name': name, 'actor': bubble['Gyaml'],
                                   'position': position, 'rotation': rotation, 'source_scene': source_scene,
                                   'source_hash': int(template['Hash']), 'shape': ferry_bubbles.SHAPE})
    return dict(layout, actors=placed, bubble_waves=waves, adult_stalfos=list(STALFOS), ship=SHIP,
                request=int(request['Hash']), event=ferry_witches.EVENT, rail_start=start, rail_end=end,
                intro_position=entry, intro_area=int(intro_area['Hash']), intro_request=int(opening['Hash']))


def compile_assets(romfs, destination):
    from ainb import AINB

    native = AINB.from_binary((romfs / forest.FLAG_GATE_DONOR).read_bytes()).as_dict()['Nodes']
    both, age = native[2], native[4]
    if (both['Name'], age['Name']) != ('OperateAND', 'HoldIsChildhoodOrAdulthood'):
        raise ValueError('Unexpected native age gate')

    def save(graph, path):
        binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
        if AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)

    graph = AINB.from_binary((romfs / BLOCK_LOGIC_DONOR).read_bytes()).as_dict()
    graph['Filename'] = Path(BLOCK_LOGIC).stem
    block, = [n for n in graph['Nodes'] if n['Name'] == 'ActorLogicMovableBox']
    movable, = [p for p in block['Parameters']['Inputs']['Bool'] if p['Name'] == 'Movable']
    if movable['Node Index'] != -1 or not movable['Default Value']:
        raise ValueError('Expected an always-movable stock ferry block')
    index = fortress_visit.add_node(graph, age)['Node Index']
    # The block remains available to the ship event and retains its saved
    # answer position. Child Link cannot grab it, even from around the fence.
    fortress_visit.bind_bool(block, 'Movable', (index, 0))
    save(graph, BLOCK_LOGIC)

    graph = AINB.from_binary((romfs / SHIP_LOGIC_DONOR).read_bytes()).as_dict()
    graph['Filename'] = Path(SHIP_LOGIC).stem
    nodes = graph['Nodes']
    index = fortress_visit.add_node(graph, age)['Node Index']
    adult, child = (index, 0), (index, 1)
    control = fortress_visit.add_node(graph, nodes[0])
    control['Properties']['String'][0]['Default Value'] = SAIL_REQUEST
    for node in (nodes[0], nodes[13], nodes[14]):
        fortress_visit.bind_bool(node, 'Logic_Create', adult)
    for node in (nodes[5], nodes[10], nodes[17], nodes[33], nodes[34], nodes[35], nodes[67]):
        drive, = [p for p in node['Parameters']['Inputs']['Bool'] if p['Name'] == 'IsDrive']
        source = (drive['Node Index'], drive['Output Index'])
        fortress_visit.bind_bool(node, 'IsDrive', fortress_visit.bool_gate(graph, both, source, adult))
    for node, flag in ((nodes[28], 6), (nodes[29], 18)):
        fortress_visit.bind_bool(node, 'Logic_Create', fortress_visit.bool_gate(graph, both, (flag, 0), adult))
        respawn, = [p for p in node['Parameters']['Inputs']['Bool'] if p['Name'] == 'RespawnTrigger']
        source = (respawn['Node Index'], respawn['Output Index'])
        fortress_visit.bind_bool(node, 'RespawnTrigger', fortress_visit.bool_gate(graph, both, source, adult))

    area = fortress_visit.add_node(graph, nodes[60])
    sensor = fortress_visit.add_node(graph, nodes[61])
    area['Properties']['String'][1]['Default Value'] = SAIL_AREA
    area_index, sensor_index = area['Node Index'], sensor['Node Index']
    area['Plugs']['Generic'][0]['Node Index'] = sensor_index
    sensor['Parameters']['Inputs']['Pointer'][0]['Node Index'] = area_index
    sensor['Queries'] = [area_index]
    sensor['Properties']['Bool'][0]['Default Value'] = True
    fortress_visit.bind_bool(area, 'Logic_Create', child)
    fortress_visit.bind_bool(control, 'Logic_Create', child)
    pulse = fortress_visit.add_node(
        graph, AINB.from_binary((romfs / forest.PULSE_DONOR).read_bytes()).as_dict()['Nodes'][3])
    # Stock node 23 output 0 goes high while the boat is at rest.
    nodes[31]['Parameters']['Outputs']['Bool'][0]['Is Output'] = True
    triggers = [(sensor_index, 0), child, (23, 0), (31, 0)]
    pulse['Queries'] = [source for source, _ in triggers]
    pulse['Parameters']['Inputs']['Bool'][0]['Sources'] = [
        {'Node Index': source, 'Output Index': port, 'Flags': []} for source, port in triggers]
    pulse['Plugs']['Generic'][0]['Node Index'] = sensor_index
    fortress_visit.bind_bool(control, 'EventRequestTrigger', (pulse['Node Index'], 1))
    bubble = AINB.from_binary((romfs / ferry_bubbles.LOGIC_DONOR).read_bytes()).as_dict()['Nodes'][0]
    if bubble['Name'] != 'ActorLogicEnemyBubbleBase':
        raise ValueError('Unexpected native Bubble logic')
    waves = ferry_witches.compile_assets(romfs, destination, DEPARTURE_FLAG)
    add_witch_lifecycle(graph, both, adult, child, pulse, waves, bubble)
    save(graph, SHIP_LOGIC)


def add_witch_lifecycle(graph, both, adult, child, pulse, waves, bubble):
    nodes = graph['Nodes']
    bind, add, gate = fortress_visit.bind_bool, fortress_visit.add_node, fortress_visit.bool_gate
    def sensor_area(name):
        area = add(graph, nodes[68])
        area['Properties']['String'][1]['Default Value'] = name
        bind(area, 'Logic_Create', child)
        sensor = add(graph, nodes[69])
        area_id, sensor_id = area['Node Index'], sensor['Node Index']
        area['Plugs']['Generic'][0]['Node Index'] = sensor_id
        sensor['Queries'] = [area_id]
        sensor['Parameters']['Inputs']['Pointer'][0]['Node Index'] = area_id
        return sensor_id, 0

    def rising(*sources):
        edge = add(graph, pulse)
        edge['Queries'] = [index for index, _ in sources]
        edge['Parameters']['Inputs']['Bool'][0]['Sources'] = [
            {'Node Index': index, 'Output Index': port, 'Flags': []} for index, port in sources]
        edge['Plugs']['Generic'][0]['Node Index'] = sources[0][0]
        return edge['Node Index'], 1

    def event_request(name, enabled):
        request = add(graph, nodes[0])
        request['Properties']['String'][0]['Default Value'] = name
        bind(request, 'Logic_Create', enabled)
        request['Parameters']['Outputs']['Bool'][4]['Is Output'] = True  # EventFinish
        return request

    def timer(source, frames):
        timer = add(graph, nodes[65])
        timer['Parameters']['Inputs']['Float'][0]['Default Value'] = frames
        bind(timer, 'IsOn', source)
        module, = [m for m in graph['Modules'] if m['Path'] == timer['Name'] + '.ainb']
        module['Instance Count'] += 1
        return timer['Node Index'], 0

    def latch(source, reset):
        hold = add(graph, nodes[30])
        bind(hold, 'Bool', source)
        bind(hold, 'Reset', reset)
        module, = [m for m in graph['Modules'] if m['Path'] == hold['Name'] + '.ainb']
        module['Instance Count'] += 1
        return hold['Node Index'], 1

    native_reset = (31, 1)  # Stock fall/abyss reset also drives the ship's respawn latch.
    voyage_reset = gate(graph, nodes[31], (38, 1), native_reset)
    moving = gate(graph, both, (11, 0), child)
    underway = gate(graph, both, moving, (31, 0))
    # Use the ferry's native end-of-rail signal, rather than a second dock
    # sensor that may not see the stopped hull before the stock sink begins.
    reached_landing = latch(gate(graph, both, underway, (12, 1)), voyage_reset)

    def game_data(template, name):
        node = add(graph, template)
        slot, = [p for p in node['Parameters']['Inputs']['String'] if p['Name'] == 'GameDataNameBool']
        slot['Default Value'] = name
        return node

    def inverse(source):
        node = add(graph, nodes[74])  # Native single-input AND with its False output connected.
        bind(node, 'BoolMulti', source)
        return node['Node Index'], 0

    intro = game_data(nodes[11], ferry_witches.INTRO_FLAG)
    set_intro = game_data(nodes[5], ferry_witches.INTRO_FLAG)
    fall_reset = gate(graph, both, native_reset, child)
    for name in (ferry_witches.INTRO_FLAG, ferry_witches.LEAVE_FLAG):
        bind(game_data(nodes[41], name), 'IsDrive', fall_reset)
    bind(set_intro, 'IsDrive', gate(graph, both, sensor_area(INTRO_AREA), underway))
    during_intro = gate(graph, both, (intro['Node Index'], 0), underway)
    in_combat = gate(graph, both, underway, (reached_landing[0], 0))
    ferry_bubbles.bind_room(graph, both, in_combat, waves, bubble, rising)

    leaving = game_data(nodes[11], ferry_witches.LEAVE_FLAG)
    set_leaving = game_data(nodes[5], ferry_witches.LEAVE_FLAG)
    bind(set_leaving, 'IsDrive', reached_landing)
    leave_delay = timer((leaving['Node Index'], 0), ferry_witches.LEAVE_FRAMES)
    removal_started = latch(leave_delay, voyage_reset)
    respawn = rising(during_intro)
    abort = gate(graph, both, (23, 0), (reached_landing[0], 0))
    remove = gate(graph, nodes[31], removal_started, gate(graph, nodes[31], abort, fall_reset))
    keep_witches = gate(graph, both, during_intro, (removal_started[0], 0))
    visible = []
    for _, actor, *_ in ferry_witches.WITCHES:
        witch = add(graph, nodes[13])
        witch['Properties']['String'][0]['Default Value'] = actor
        bind(witch, 'Logic_Create', keep_witches)
        bind(witch, 'Logic_Delete', remove)
        bind(witch, 'RespawnTrigger', respawn)
        witch['Parameters']['Outputs']['Bool'][1]['Is Output'] = True  # Logic_Alive
        visible.append((witch['Node Index'], 1))
    revealed = timer(gate(graph, both, gate(graph, both, *visible), during_intro), ferry_witches.REVEAL_FRAMES)
    # A temporary change in actor visibility must not request the welcome again.
    welcomed = latch(revealed, voyage_reset)
    welcome = event_request(INTRO_REQUEST, child)
    bind(welcome, 'EventRequestTrigger', rising(welcomed))

    # A real crossing must have shown a witch. Wait for the exit animation
    # and both actor bindings to go away, even if they disappear on different ticks.
    either_witch = gate(graph, nodes[31], *visible)
    saw_witches = latch(either_witch, voyage_reset)
    witches_gone = gate(graph, both, removal_started, (either_witch[0], 0))
    ready = gate(graph, both, reached_landing, witches_gone)
    alternate = game_data(nodes[11], outfit_state.ACTIVE)
    child_link = gate(graph, both, child, inverse((alternate['Node Index'], 0)))
    tell_link = gate(graph, both, child_link, saw_witches)
    farewell = event_request(ARRIVAL_REQUEST, child_link)
    said_farewell = latch((farewell['Node Index'], 4), voyage_reset)
    pending = gate(graph, both, tell_link, (said_farewell[0], 0))
    # Keep the request live until acknowledged instead of losing a single
    # pulse when another action still owns the event manager.
    bind(farewell, 'EventRequestTrigger', gate(graph, both, ready, pending))

    # The stock end-of-rail latch can also go high in childhood. Keep it
    # adult-only so it cannot clear Departure underneath the farewell.
    may_sink = gate(graph, nodes[31], (tell_link[0], 0), said_farewell)
    child_sink = gate(graph, both, ready, may_sink)
    stock_sink = gate(graph, both, (19, 1), adult)
    sink = gate(graph, nodes[31], stock_sink, child_sink)
    bind(nodes[12], 'IsSinking', sink)
    bind(nodes[41], 'IsDrive', sink)
