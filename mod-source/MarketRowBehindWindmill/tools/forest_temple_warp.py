"""Reuse the stock step-in Forest Temple entrance at the carpenter camp."""
import copy
from pathlib import Path
import uuid
import zlib

import carpenter_flags as flags
import carpenter_mission as mission
import pedestal_quest as quest

DONOR = 'SacredForestMeadow_Adult'
DESTINATION = 'ForestTemple'
START_POSITIONS = 'Banc/BancBasedResource/StartPos.byml.zs'
REQUEST = 'FieldAndDungeonEntranceEventRequestActor'
PAD = 'Obj_WarpPoint_A_02'
DEPART_EVENT = 'MarketRowWindmill_ForestPad'
ARRIVE_EVENT = 'MarketRowWindmill_ForestPadArrive'
MAIN_START = 'MarketRowWindmill_ForestPadArrival'
CHILD_START = 'MarketRowWindmill_ForestEastCourtyardArrival'
POISON_ROOM_START = 'HousingEncounter_PoisonRoom'
POISON_ROOM = 17
STOCK_MAIN_START = 'StartPos_SageOfForest_Step06'
MAIN_ROOM = 2
MAIN_ROOM_ANCHOR = 2262537427741169620
ENTRANCE_LOGIC = 'Logic/Common_FieldDungeonEntranceSet_bad1.logic.module.ainb'
FLAG_GATE_DONOR = 'Logic/GerudoFortress_Common_305a.logic.module.ainb'
INVERT_BOOL_DONOR = 'Logic/ForestTemple_Level_Room_23_Prefab_2346.logic.module.ainb'
PULSE_DONOR = 'Logic/GerudoFortress_Common_Level_CarpenterSet_04_219b.logic.module.ainb'
MARKER_DONOR = 'Logic/ShadowTemple_Level_Room_B3FB4F_J_Prefab_8554.logic.module.ainb'
MARKER_BINDING = 'ActorLogicSimpleActor_WarpPad'
AGE_PORTS = {'adult': 0, 'child': 1}
UNGATED = 'MarketRowWindmill_TestPedestal'

# The east corridor twists when A_01 is true. The west corridor uses the
# inverse of A_02. These same stock flags select the matching walls and route.
CORRIDOR_STATES = {
    True: ('Level_Room_26_Prefab_2a87', 'Level_Room_26_Prefab_4700',
           'Level_Room_26_Prefab_bd55', 'Map_Room_15_Prefab_c7ec'),
    False: ('Level_Room_23_Prefab_da46', 'Level_Room_23_Prefab_2346',
            'Level_Room_23_Prefab_7e31', 'Level_Room_23_Prefab_ae8d',
            'Level_Room_11_Prefab_82aa', 'Map_Room_21_Prefab_ca96'),
}
CORRIDOR_LOGIC = {f'Logic/ForestTemple_{module}.logic.module.ainb': child_value
                  for child_value, modules in CORRIDOR_STATES.items() for module in modules}
SHORTCUT_LIFT_LOGIC = 'Logic/ForestTemple_Level_Room_11_Prefab_c3af.logic.module.ainb'
SHORTCUT_LIFT_FLAGS = (
    'ForestTemple_SageOfForest_ElevatorSwitch_01',
    'ForestTemple_SageOfForest_ElevatorSwitch_02',
    'HavePlayedEvent.ForestTemple_Room11_ElevatorStart',
)
BASEMENT_LIFT_LOGIC = 'Logic/ForestTemple_Level_Room_02_Prefab_7182.logic.module.ainb'
BASEMENT_LIFT_INTRO = 'Logic/ForestTemple_Level_Room_02_Prefab_a664.logic.module.ainb'
MAIN_ROOM_TORCHES = 'Logic/ForestTemple_Level_Room_02_Prefab_7043.logic.module.ainb'
CHILD_LOGIC = (*CORRIDOR_LOGIC, SHORTCUT_LIFT_LOGIC, BASEMENT_LIFT_LOGIC, BASEMENT_LIFT_INTRO, MAIN_ROOM_TORCHES)


def compile_child_routes(romfs, destination):
    from ainb import AINB
    from fortress_visit import add_node, bind_bool, bool_gate

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    native = read(FLAG_GATE_DONOR)['Nodes']
    both, age = native[2], native[4]
    west = read('Logic/ForestTemple_Level_Room_23_Prefab_da46.logic.module.ainb')['Nodes']
    either, = [node for node in west if node['Name'] == 'OperateOR']
    hint = read(INVERT_BOOL_DONOR)['Nodes']
    invert, = [node for node in hint if node['Name'] == 'OperateInvertBool']
    if (both['Name'], age['Name']) != ('OperateAND', 'HoldIsChildhoodOrAdulthood'):
        raise ValueError('Unexpected corridor age gate templates')

    def write(path, graph):
        binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
        if AINB.from_binary(binary).as_dict() != graph:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)

    route_flags = {path: {f'ForestTemple_SageOfForest_TwistedCorridor_A_{1 if value else 2:02d}': value}
                   for path, value in CORRIDOR_LOGIC.items()}
    # Use the operational lift and its pressed switch in the child era.
    # Its normal floor sensors still call and move the lift.
    route_flags[SHORTCUT_LIFT_LOGIC] = dict.fromkeys(SHORTCUT_LIFT_FLAGS, True)
    for path, flag_values in route_flags.items():
        graph = read(path)
        stock_nodes = graph['Nodes'][:]
        readers = []
        for node in stock_nodes:
            if node['Name'] == 'HoldGameDataGetBoolSimple':
                flag = node['Parameters']['Inputs']['String'][0]['Default Value']
                if flag in flag_values:
                    readers.append((flag, node))
        if {flag for flag, _ in readers} != flag_values.keys():
            raise ValueError(f'Unexpected route flags in {path}')
        saved = [(flag, reader, (add_node(graph, reader)['Node Index'], 0))
                 for flag, reader in readers]
        age_index = add_node(graph, age)['Node Index']
        adult = age_index, AGE_PORTS['adult']
        child = age_index, AGE_PORTS['child']
        for flag, reader, stock_flag in saved:
            child_value = flag_values[flag]
            gate, _ = bool_gate(graph, either if child_value else both, stock_flag, child if child_value else adult)
            # Invert the gate's False port to preserve the original single
            # Bool output and its bindings by index and GUID.
            output = copy.deepcopy(invert)
            bind_bool(output, 'Bool', (gate, 0))
            index = reader['Node Index']
            graph['Nodes'][index] = dict(output, GUID=reader['GUID'], **{'Node Index': index})
        if any(node['Name'] == 'ActorLogicTwistCorridor' for node in stock_nodes):
            # The child layout stays twisted without running the eye-switch
            # events that change the saved adult puzzle state.
            request, = [node for node in stock_nodes if node['Name'] == 'ActorLogicEventRequestActor']
            trigger = request['Parameters']['Inputs']['Bool'][0]
            source = trigger['Node Index'], trigger['Output Index']
            bind_bool(request, 'EventRequestTrigger', bool_gate(graph, both, source, adult))

        write(path, graph)

    lift = read(BASEMENT_LIFT_LOGIC)
    meg, storage, active, cutscene = (lift['Nodes'][i] for i in (4, 19, 24, 29))
    if (meg['Name'], storage['Name'], active['Name'], cutscene['Name']) != (
            'HoldGameDataGetBoolSimple', 'ActorLogicElevatorLift_A_00',
            'ActorLogicElevatorLift_A_00', 'ActorLogicEventRequestActor'):
        raise ValueError('Unexpected central Forest Temple elevator bindings')
    adult = add_node(lift, age)['Node Index'], AGE_PORTS['adult']
    unlocked = bool_gate(lift, both, (meg['Node Index'], 0), adult)
    # Keep the original lowered storage lift in place. Its stock collision
    # occupies the shaft and the two operable instances are adult-only.
    bind_bool(storage, 'Logic_Delete', unlocked)
    bind_bool(active, 'Logic_Create', unlocked)
    trigger = next(pin for pin in cutscene['Parameters']['Inputs']['Bool'] if pin['Name'] == 'EventRequestTrigger')
    bind_bool(cutscene, 'EventRequestTrigger', bool_gate(lift, both, (trigger['Node Index'], trigger['Output Index']),
                                                       adult))
    write(BASEMENT_LIFT_LOGIC, lift)

    intro = read(BASEMENT_LIFT_INTRO)
    elevator, = intro['Nodes']
    if elevator['Name'] != 'ActorLogicElevatorLift_A_00':
        raise ValueError('Unexpected Forest Temple elevator cutscene instance')
    bind_bool(elevator, 'Logic_Create', (add_node(intro, age)['Node Index'], AGE_PORTS['adult']))
    write(BASEMENT_LIFT_INTRO, intro)

    torches = read(MAIN_ROOM_TORCHES)
    child = add_node(torches, age)['Node Index'], AGE_PORTS['child']
    candles = [node for node in torches['Nodes'] if node['Name'] == 'ActorLogicForestTempleCandleStick']
    if len(candles) != 4:
        raise ValueError('Unexpected Forest Temple main room torch count')
    for candle in candles:
        burn = next(pin for pin in candle['Parameters']['Inputs']['Bool'] if pin['Name'] == 'Burn')
        bind_bool(candle, 'Burn', bool_gate(torches, either, (burn['Node Index'], burn['Output Index']), child))
    write(MAIN_ROOM_TORCHES, torches)


def gate_path(flag, age=None):
    suffix = '' if age is None else '_' + age.capitalize()
    return f'Logic/{flag or UNGATED}{suffix}.logic.module.ainb'


def compile_gate(romfs, destination, flag, age=None):
    import ainb

    graph = ainb.AINB.from_binary((romfs / ENTRANCE_LOGIC).read_bytes()).as_dict()
    native = ainb.AINB.from_binary((romfs / FLAG_GATE_DONOR).read_bytes()).as_dict()['Nodes']
    _, sensor, request, output = graph['Nodes']
    read = native[1]
    both = ainb.AINB.from_binary((romfs / PULSE_DONOR).read_bytes()).as_dict()['Nodes'][3]
    if (sensor['Name'], request['Name'], read['Name'], both['Name']) != (
            'HoldActorObserverBySensorHitInfo', 'ActorLogicEventRequestActor',
            'HoldGameDataGetBoolSimple', 'OperateANDPulse'):
        raise ValueError('Unexpected stock pedestal logic templates')

    path = Path(gate_path(flag, age))
    graph['Filename'] = path.stem
    for index, node in enumerate((both,) if flag is None else (read, both), start=4):
        node.update({'Node Index': index, 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{path}/{index}'))})
        graph['Nodes'].append(node)
    if flag is not None:
        inputs = read['Parameters']['Inputs']
        inputs['Int'][0]['Default Value'] = -1
        inputs['String'][0]['Default Value'] = flag
    # The positive pulse requests one event on entry. Keep observing the same
    # contact throughout the dialog so it can only rearm when that contact ends.
    sensor['Properties']['Bool'][0]['Default Value'] = True
    enabled = read['Node Index'], 0
    if age is not None:
        from fortress_visit import add_node, bool_gate, bind_bool

        age_query = add_node(graph, native[4])
        if age_query['Name'] != 'HoldIsChildhoodOrAdulthood':
            raise ValueError('Unexpected stock pedestal age query')
        enabled = bool_gate(graph, native[2], enabled, (age_query['Node Index'], AGE_PORTS[age]))
        template = ainb.AINB.from_binary((romfs / MARKER_DONOR).read_bytes()).as_dict()['Nodes'][0]
        marker = add_node(graph, template)
        if marker['Name'] != 'ActorLogicSimpleActor':
            raise ValueError('Unexpected stock pedestal model binding')
        marker['Properties']['String'][0]['Default Value'] = MARKER_BINDING
        bind_bool(marker, 'Logic_Create', enabled)
    inputs = [(sensor['Node Index'], 0)]
    if flag is not None:
        inputs.append(enabled)
    both['Queries'] = [index for index, _ in inputs]
    both['Parameters']['Inputs']['Bool'][0]['Sources'] = [
        {'Node Index': index, 'Output Index': port, 'Flags': []}
        for index, port in inputs]
    both['Plugs']['Generic'][0]['Node Index'] = sensor['Node Index']
    for node in (request, output):
        node['Queries'] = [both['Node Index']]
        node['Parameters']['Inputs']['Bool'][0].update({'Node Index': both['Node Index'], 'Output Index': 1})
        node['Plugs']['Generic'][0]['Node Index'] = both['Node Index']
    for site, secret in quest.SECRETS.items():
        if flag == secret:
            mission.add_progress_logic(graph, romfs, site)
    binary = ainb.AINB.from_dict(dict(graph, Blackboard={'F32': []})).to_binary()
    if ainb.AINB.from_binary(binary).as_dict() != graph:
        raise ValueError(f'{path} failed its round-trip check')
    (destination / path.name).write_bytes(binary)


def templates(config, load, scene_path, banc_path):
    stock = load(scene_path(DONOR, 'Static'))
    request_hash = config['source_entrance_hash']
    actors = {a['Hash']: a for a in stock['Actors']}
    request = actors[request_hash]
    group, = [group for group in stock['AiGroups'] if any(
        ref['Reference'] == request_hash for ref in group['References'])]
    area, = [actors[ref['Reference']] for ref in group['References'] if ref['Reference'] != request_hash]
    anchors = {actors[link['Dst']]['Name']: actors[link['Dst']] for link in request['Links']}
    loader, = [a for a in actors.values() if a['Gyaml'] == 'ChangeBancBeforehandAnchor'
               and any(link['Dst'] == request_hash for link in a['Links'])]
    pad, = [a for a in load(scene_path(DONOR, 'Dynamic'))['Actors']
            if a['Hash'] == config['source_pad_hash'] and a['Gyaml'] == PAD]
    preload, = [unit for unit in load(banc_path(DONOR))['OptimizeChangeBancUnits']
                if unit['BancParamName'] == DESTINATION]
    start_pos = request['Dynamic']['NextStartPosName']
    arrival = load(START_POSITIONS)[DESTINATION][STOCK_MAIN_START]
    destination, = [a for a in load(scene_path(DESTINATION, 'Dynamic'))['Actors']
                    if a['Gyaml'] == 'StartPos' and a.get('Name') == STOCK_MAIN_START]
    reciprocal, = [a for a in load(scene_path(DESTINATION, 'Static'))['Actors']
                   if a['Gyaml'] == REQUEST and a['Name'] == start_pos]
    if (request['Gyaml'] != REQUEST or area['Gyaml'] != 'Area'
            or request['Dynamic']['NextBancParamNameAdult'] != DESTINATION
            or reciprocal['Dynamic']['NextBancParamNameAdult'] != DONOR
            or reciprocal['Dynamic']['NextStartPosName'] != request['Name']
            or destination['Translate'] != arrival['Trans'] or destination['Rotate'] != arrival['Rot']):
        raise ValueError('Unexpected stock Forest Temple warp template')
    return request, group, area, anchors, loader, pad, preload, arrival


def place(config, donor, variant, static, dynamic, params, used, srts, api, *, flag,
          route=(DESTINATION, MAIN_START, DEPART_EVENT, ARRIVE_EVENT), child_destination=None,
          hidden_until_known=False, age=None, placement_name='ForestTempleWarp'):
    request, group, area, anchors, loader, pad, preload, arrival = donor
    x, y, z = config['position']
    destination, start, go, arrive = route
    clones = {}
    label_base = f'{variant}/{placement_name}'
    if age == 'child':
        label_base += '/Child'

    def add(template, role, scene, position):
        label = f'{label_base}/{role}'
        actor_id = api.windmill_elevator.fresh_id(label, used)
        srt = zlib.crc32(label.encode())
        if srt in srts:
            raise ValueError(f'Warp transform ID collision for {label}')
        srts.add(srt)
        actor = copy.deepcopy(template)
        actor.pop('Rotate', None)
        actor.pop('Presence', None)
        actor.update(Hash=actor_id, Phive={'Placement': {'ID': actor_id}}, SRTHash=api.byml.U32(srt),
                     Translate=position)
        scene['Actors'].append(actor)
        clones[template['Hash']] = actor
        return actor

    marker_layer = 'Dynamic' if age is None else 'Static'
    marker = add(pad, 'Pad', dynamic if age is None else static, [x, y, z])
    marker.update(Bakeable=False, Scale=[config['pad_scale']] * 3)
    if 'pad_rotation' in config:
        marker['Rotate'] = config['pad_rotation']
    if age is not None:
        marker['Presence'] = quest.presence(quest.CHILD, negated=age == 'adult')
    elif hidden_until_known:
        marker['Presence'] = quest.presence(flag)
    if 'room_id' in config:
        marker.setdefault('Dynamic', {})['DefaultDungeonRoomIndex'] = config['room_id']
    trigger = add(area, 'Trigger', static, [x, y + .6, z])
    trigger['Scale'] = config['trigger_scale']
    departure = add(anchors['FieldDungeonEntranceGo'], 'Departure', static, [x, y, z])
    add(anchors['HorsePos'], 'Horse', static, [x, y, z + 2.])
    transition = add(request, 'Transition', static, [x, y, z])
    transition['Name'] = go
    for key in ('InitEventFlag', 'InitEventName'):
        del transition['Dynamic'][key]
    transition['Dynamic'].update(FirstEventName=go, NextEventName=arrive, NextStartPosName=start,
                                 NextBancParamNameAdult=destination, NextBancParamNameChild=child_destination or destination,
                                 IsNoDisplayMapIcon=True)
    sources = [request]
    if params is not None:
        preloader = add(loader, 'Preload', static, [x, y, z])
        preloader['Dynamic']['LoadRadius'] = config['load_radius']
        sources.append(loader)
        units = params['OptimizeChangeBancUnits']
        if any(unit['BancParamName'] == destination for unit in units):
            raise ValueError(f'{variant} already preloads {destination}')
        units.append(dict(preload, BancParamName=destination,
                          BasePos=[api.fmt.f3(preloader['Translate']) for _ in preload['BasePos']],
                          LoadRadius=config['load_radius'], EnableGameDataHash=api.byml.U32(flags.name_hash(flag))))

    for template in sources:
        actor = clones[template['Hash']]
        actor['Links'] = [dict(link, Src=actor['Hash'], Dst=clones[link['Dst']]['Hash'])
                          for link in template['Links']]
    group_id = api.windmill_elevator.fresh_id(f'{label_base}/Logic', used)
    refs = [dict(ref, Reference=clones[ref['Reference']]['Hash']) for ref in group['References']]
    if age is not None:
        refs.append({'Id': MARKER_BINDING, 'Path': MARKER_BINDING, 'Reference': marker['Hash']})
    logic = gate_path(flag, age)
    module = Path(logic).stem
    work_logic = f'Logic/Module/{module.removesuffix(".logic.module")}/{module}.ain'
    static['AiGroups'].append(dict(group, Hash=group_id, References=refs, Logic=work_logic))
    static['AiGroups'].sort(key=lambda item: item['Hash'])
    members = sorted(ref['Reference'] for ref in refs)
    for key in ('FarDeleteGroups', 'SimultaneousGroups'):
        static[key].append(members)

    return {'position': config['position'], 'pad': int(marker['Hash']), 'pad_layer': marker_layer, 'departure': int(departure['Hash']),
            'trigger': int(trigger['Hash']), 'transition': int(transition['Hash']),
            'static_actors': [int(actor['Hash']) for actor in clones.values() if actor is not marker],
            'group_hash': int(group_id), 'group_members': [int(actor_id) for actor_id in members],
            'destination': destination, 'start_pos': start, 'arrival': arrival, 'unlock_flag': flag, 'logic': logic,
            'donor_scene': DONOR, 'source_entrance_hash': int(request['Hash']),
            'source_pad_hash': int(pad['Hash'])}
