"""Schedule the two lakeside neighbors' walks to and from the inn."""
import math
from pathlib import Path

import carpenter_flags as flags
import character_idle
import character_patrol
import character_talk as talk
import encounters
import fortress_visit as logic
from fortress_visit import schedule_path
from pedestal_quest import presence


ACTOR = 'LakeHyliaHousing_ZoraPondNeighbor'
HALL_ZORA = 'LakeHyliaHousing_HallDancerZora'
HALL_WOMAN = 'LakeHyliaHousing_HallDancerWoman'
WOMAN_DONOR = 'Npc_Hylia_063_Child'
# This uses the same model and animation set as the adult, with the ordinary
# walking BSA. The adult donor's BSA is dedicated to the frozen/sneezing story.
MOVEMENT_DONOR = 'Npc_Zora_008_Child'
SWIM_NAVIGATION = 'Component/PathFindingParam/Npc_Zora_ZN.game__component__PathFindingParam.bgyml'
IDLE = 'Act_Normal_Wait'
ITCHY = 'Act_Itchy'
THINK = 'Act_Think_Wait'
WALK = 'Walk'
DAY = ('day', 'AnchorAction1')
HOME = ('night', 'AnchorGoBackHome')
# Native rail-following action used by the child Running Man and field Zora.
WALK_GUIDE = 1644798398
TERRACE_AI = 'LakeHyliaHousing_ItchyWoman.terrace.ainb'
EVENING = 'Evening'
MORNING = 'Morning'
FIELD_PRESENCE = 'Logic/LakeHyliaHousing_InnVisitors.logic.module.ainb'
HALL_PRESENCE = 'Logic/LakeHyliaHousing_HallVisitors.logic.module.ainb'
TIME_DONOR = 'Logic/HrlMarket_Child_RunningNPC_Prefab_ecdc.logic.module.ainb'
INVERT_DONOR = 'Logic/Enemy_Guay_NightOnly_b8e8.logic.module.ainb'


def presence_window(config, woman, *, hall=False, morning=False):
    dawn = config['woman_start_hour' if woman else 'day_start_hour'] * 60
    dusk = config['night_start_hour'] * 60
    if hall:
        # The hall is twelve hours ahead of the lake. Overlap the evening handoff.
        start = dusk + 12 * 60 - config['handoff_overlap_minutes']
        end = dawn + 12 * 60
    else:
        first = dawn + config['return_break_hours'] * 60
        # Give the return instance an hour to reach the daytime position.
        start, end = (first, first + 60) if morning else (first + 60, dusk)
    return divmod(start % (24 * 60), 60), divmod(end % (24 * 60), 60)


def compile_presence(romfs, config, destination):
    from ainb import AINB
    from lake_talk import ITCHY as LAKE_WOMAN
    from pond_round import FERRY_GRAPH, SIMPLE_DONOR

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    native = read(TIME_DONOR)
    npc, clock, window = (native['Nodes'][i] for i in (0, 1, 4))
    simple = read(SIMPLE_DONOR)['Nodes'][3]
    inverse = read(INVERT_DONOR)['Nodes'][4]
    pulse = read(FERRY_GRAPH)['Nodes'][38]
    if [n['Name'] for n in (npc, clock, window, simple, inverse, pulse)] != [
            'ActorLogicNpc', 'HoldWmGetDateTime', 'OperateIsInTimeRange', 'ActorLogicSimpleActor',
            'OperateANDFixInputTrue', 'OperateANDPulse']:
        raise ValueError('Unexpected resident presence logic templates')

    field = ((LAKE_WOMAN, simple, True, False), (ACTOR, npc, False, False),
             (LAKE_WOMAN + MORNING, simple, True, True), (ACTOR + MORNING, npc, False, True))
    inside = ((HALL_WOMAN, npc, True, False), (HALL_ZORA, npc, False, False))
    for path, bindings in ((FIELD_PRESENCE, field), (HALL_PRESENCE, inside)):
        graph = dict(native, Filename=Path(path).stem, Nodes=[], Modules=[], Blackboard={'F32': []})
        time = logic.add_node(graph, clock)['Node Index']
        for name, template, woman, morning in bindings:
            start, end = presence_window(config, woman, hall=path == HALL_PRESENCE, morning=morning)
            # The native comparison includes its final minute.
            final_hour, final_minute = divmod((end[0] * 60 + end[1] - 1) % (24 * 60), 60)
            limits = {'HourA': start[0], 'MinA': start[1], 'HourC': final_hour, 'MinC': final_minute}
            hours = logic.add_node(graph, window)
            for slot in hours['Parameters']['Inputs']['Int']:
                if slot['Node Index'] >= 0:
                    slot['Node Index'] = time
                else:
                    slot['Default Value'] = limits[slot['Name']]
            hours['Queries'] = [time, time]
            for plug in hours['Plugs']['Int']:
                plug['Node Index'] = time
            active = hours['Node Index'], 0
            off, rising = (logic.add_node(graph, node) for node in (inverse, pulse))
            for node in (off, rising):
                logic.bind_bool(node, 'BoolMulti', active)
            actor = logic.add_node(graph, template)
            actor['Properties']['String'][0]['Default Value'] = name
            actor.update(Queries=[], Plugs={})
            for slot in actor['Parameters']['Inputs']['Bool']:
                slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default', 'Is Output']})
                if morning and slot['Name'] == 'CanWarpToScheduleActionPos':
                    slot['Default Value'] = False
            logic.bind_bool(actor, 'Logic_Create', active)
            logic.bind_bool(actor, 'Logic_Delete', (off['Node Index'], 0))
            logic.bind_bool(actor, 'RespawnTrigger', (rising['Node Index'], 1))

        binary = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)


def add_presence(scene, path, actors, used, maps, resource, api):
    references = [{'Id': name, 'Path': name, 'Reference': api.byml.U64(placement['hash'])}
                  for name, placement in actors]
    group = {'Hash': api.windmill_elevator.fresh_id(path, used), 'Logic': logic.work_path(path),
             'References': references}
    scene.setdefault('AiGroups', []).append(group)
    scene['AiGroups'].sort(key=lambda group: group['Hash'])
    maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
    resource.need(path, len(maps[path]) + 8192)


def compile_assets(config, destination):
    for actor, pages in config['hall_dialogue'].items():
        talk.compile_assets(actor, destination, talk.message_file(actor), tuple(talk.pages_table(pages)))


def compile_outdoor(config, woman_pages, zora_pages, destination):
    from functools import partial

    from ainb import AINB
    import lake_talk

    for actor, pages, hour in ((lake_talk.ITCHY, woman_pages, config['woman_walk_time'][0]),
                               (ACTOR, zora_pages, config['zora_walk_time'][0])):
        talk.compile_assets(actor, destination, talk.message_file(actor), (*talk.pages_table(pages), EVENING),
                            configure=partial(select_evening_dialogue, start=hour, end=config['night_start_hour']))
    # Three points come from the fitted bridge. Include the final stop.
    legs = 4 + sum(len(config[key]) for key in ('terrace_waypoints', 'bridge_exit_waypoints', 'door_waypoints'))
    graph = character_patrol.graph(terrace=(lake_talk.ITCHY, legs))
    binary = AINB.from_dict(graph).to_binary()
    assert len(AINB.from_binary(binary).nodes) == len(graph['Nodes'])
    (destination / TERRACE_AI).write_bytes(binary)


def select_evening_dialogue(chart, *, start, end):
    from evfl.util import make_index
    from waystone_travel import EventGraph
    from hall_clock import ACTOR as CLOCK

    first = chart.events[0]
    last_day, evening = chart.events[-2:]
    last_day.data.nxt = make_index(None)
    query = EventGraph(chart).switch('WalkingTime', CLOCK, 'EventQueryIsCurrentTimeInSpecifiedTimeRange',
                                     {0: evening, 1: first}, {'StartTime': start, 'EndTme': end})
    chart.entry_points[0].main_event = make_index(query)


def add_pack(config, flow, tables, resource, raw, api, *, actor=ACTOR, donor=MOVEMENT_DONOR, hall=False):
    byml = api.byml
    woman = donor == WOMAN_DONOR
    animation = 'Npc_Hylia_WN_003' if woman else 'Npc_Zora_ZN_001'
    as_path = f'AS/{animation}.root.asb'
    as_data = raw(as_path + '.zs')
    idle = ITCHY if woman else IDLE
    if hall and not woman:
        idle = THINK
    if not {idle, IDLE, WALK} <= character_idle.command_roots(as_data).keys():
        raise ValueError(f'Missing schedule animation for {actor}')

    arrival_time, home_time = presence_window(config, woman, hall=hall)
    walk_time = config['hall_walk_time'] if hall else config['woman_walk_time' if woman else 'zora_walk_time']

    def action(kind, hour, minute, arrival):
        return {
            'ActionTimeDivision': byml.U32(flags.name_hash('Free')),
            'ActionType': byml.U32(kind), 'StartTime': hour, 'StartTime_Minutes': minute,
            'UnableReachWhenNearPlayer': False,
            'Setting': {'ArrivalAS': arrival, 'WaitArrivalAS': IDLE, 'MovingAS': WALK,
                        'MovingUpperAS': '', 'IsAlignmentWaitPosition': kind != WALK_GUIDE,
                        'WaitMovePostTalkTime': 0, 'WaitBehaviorPostTalkTime': 0},
        }

    stay = action(flags.name_hash('Action1'), *arrival_time, idle)
    stay['UnableGoOutHomeWhenNearPlayer'] = False
    walking = action(WALK_GUIDE, *walk_time, IDLE)
    actions = [stay, walking, action(flags.name_hash('GoBackHome'), *home_time, IDLE)]
    if not hall:
        return_time, _ = presence_window(config, woman, morning=True)
        actions.append(action(WALK_GUIDE, *return_time, IDLE))
    actions.sort(key=lambda step: (step['StartTime'], step['StartTime_Minutes']))
    schedule = byml.dumps({'DefaultSchedule': {'ActionSchedule': actions, 'EventEntry': [{
        '$parent': 'Work/AISchedule/OnPlayerTalk/OnPlayerTalkBase.game__aischedule__OnPlayerTalk.gyml',
        '$type': 'game__aischedule__OnPlayerTalk',
        'EventName': f'Work/Event/EventSetting/{talk.event_name(actor)}.engine__event__EventSettingParam.gyml',
    }]}})
    schedule_resource = schedule_path(actor)
    output = {}
    if woman or hall:
        # The guide selects the woman's regular walk loop. The hall Zora uses
        # the same standing body clip as the animated Zora by the lake fire.
        command, clip_node, clip_name = ((WALK, 134, 'Def_Move_Walk') if woman
                                         else (THINK, 1260, 'Def_Think_Talk_Wait'))
        private_as = f'AS/{actor}.root.asb'
        output[private_as + '.zs'] = character_idle.direct_clip(as_data, command, clip_node, clip_name)
        resource.need(private_as, max(resource.get(as_path), len(as_data)) + 8192)
    else:
        private_as = as_path

    def edit(source, components, param, private):
        def use_land_navigation(settings):
            if settings['CharacterType'] != 'NPCSwimmer':
                raise ValueError('Unexpected pier Zora navigation profile')
            # Match the standard land NPC's route tolerance and corner handling.
            settings.update(CharacterType='NPC', HorizontalTolerance=-1., PredictedCornerBufferNum=1,
                            SensorHeight=2.2)

        native_schedule = schedule_path(source)
        # Put the private schedule beside the native NPC components in the pack.
        private(native_schedule, lambda _: schedule, donor=api.fmt.actor_path(source))
        components['AIScheduleRef'] = '?' + schedule_resource
        components['ActorLogicNodeRef'] = 'Work/Logic/NodeDefinition/Node/ActorLogicNpc.aidefn'
        if private_as != as_path:
            components['ASRef'] = '?' + private_as
        if donor == MOVEMENT_DONOR:
            land_navigation = SWIM_NAVIGATION.replace('Npc_Zora_ZN', source)
            components['PathFindingRef'] = '?' + param(land_navigation, use_land_navigation, donor=SWIM_NAVIGATION)
            components.pop('EquipmentUserRef')

    path, pack = encounters.clone_pack(donor, resource, tables, raw, api, edit, name=actor)
    resource.need(talk.flow_path(actor), len(flow) + 8192)
    output.update({path: pack, talk.flow_path(actor): flow})
    return output


def add_route(scene, area, day, home, gate, used, srts, api, *, actor, donor, waypoints, guide_end, guide_idle,
              guide_start=None, suffix=''):
    from lake_details import place

    label = f'{area}/{actor}{suffix}'
    resident = place(scene, actor, label, *day, [1.] * 3, used, srts, api)
    placement = scene['Actors'][-1]
    placement.update(Presence=presence(gate), Links=[])
    anchors = {}
    for (period, anchor_type), (position, rotation) in ((DAY, day), (HOME, home)):
        anchor = place(scene, anchor_type, f'{label}/{period}', position, rotation, [1.] * 3, used, srts, api)
        target = scene['Actors'][-1]
        target['Presence'] = presence(gate)
        placement['Links'].append({'Name': 'Reference', 'Gyaml': 'Reference',
                                   'Src': placement['Hash'], 'Dst': target['Hash']})
        anchors[period] = dict(anchor, actor=anchor_type)
    positions = [day[0] if guide_start is None else guide_start, *waypoints, guide_end[0]]
    distance = max(math.dist(day[0], position) for position in [home[0], *positions])
    placement['MoveRadius'] = distance + 1.
    rail = add_guide(scene, label, positions, guide_end[1], guide_idle, used)
    placement['Rails'] = [{'Name': 'Reference', 'Gyaml': 'Reference', 'Dst': rail}]
    return dict(resident, actor=actor, movement_donor=donor,
                navigation='NPC', presence_flag=gate, schedule=schedule_path(actor), anchors=anchors,
                move_radius=placement['MoveRadius'], guide=int(rail), waypoints=positions)


def add_guide(scene, label, positions, end_rotation, wait, used):
    from windmill_elevator import fresh_id

    rail_id = fresh_id(label + '/Guide', used)
    points = []
    for index, position in enumerate(positions):
        point = {'Gyaml': 'Guide', 'Hash': fresh_id(f'{label}/Guide/{index}', used), 'Translate': position}
        if index:
            point['PrevDistance'] = math.dist(positions[index - 1], position)
        if index + 1 < len(positions):
            point['NextDistance'] = math.dist(position, positions[index + 1])
        else:
            point.update(Rotate=end_rotation, Dynamic={'IsAdjustPosAndDirToPoint': True,
                                                        'WaitASKeyName': wait, 'WaitFrame': 3600.})
        points.append(point)
    scene['Rails'].append({'Gyaml': 'Guide', 'Hash': rail_id, 'Name': 'Guide', 'IsClosed': False, 'Points': points})
    return rail_id


def add_lake_route(config, scene, area, day, gate, frame, used, srts, api, *, actor=ACTOR, bridge=None):
    from lake_details import place

    origin, rotation = frame
    woman = bridge is not None
    waypoints = [api.local_offset(origin, rotation, point) for point in config['door_waypoints']]
    if woman:
        terrace = [api.local_offset(origin, rotation, point) for point in config['terrace_waypoints']]
        first, middle, landing = bridge['placements']
        low, high = first['start'], first['end']
        fraction = config['bridge_exit_distance'] / math.dist(low, high)
        exit_bridge = [a + fraction * (b - a) for a, b in zip(low, high, strict=True)]
        shore = [api.local_offset(origin, rotation, point) for point in config['bridge_exit_waypoints']]
        # Join the bridge from the open edge of the terrace, clear of the house corner.
        waypoints = [*terrace, landing['start'], middle['start'], exit_bridge, *shore, *waypoints]
    else:
        waypoints = [*(api.local_offset(origin, rotation, point) for point in config['zora_waypoints']), *waypoints]
    stop = api.local_offset(origin, rotation, config['woman_side_stop' if woman else 'zora_side_stop'])
    face = [0., rotation[1], 0.]
    last = waypoints[-1]
    return_yaw = [0., math.atan2(last[0] - stop[0], last[2] - stop[2]), 0.]
    if woman:
        resident = place(scene, actor, f'{area}/{actor}', *day, [1.] * 3, used, srts, api)
        scene['Actors'][-1]['Presence'] = presence(gate)
        morning = place(scene, actor, f'{area}/{actor}{MORNING}', stop, return_yaw, [1.] * 3, used, srts, api)
        scene['Actors'][-1]['Presence'] = presence(gate)
        return dict(resident, actor=actor, movement_donor=WOMAN_DONOR, presence_flag=gate,
                    waypoints=[day[0], *waypoints, stop], morning_return=morning)
    resident = add_route(scene, area, day, (stop, face), gate, used, srts, api, actor=actor,
                         donor=MOVEMENT_DONOR, waypoints=waypoints, guide_end=(stop, face), guide_idle=IDLE)
    resident['morning_return'] = add_route(scene, area, (stop, return_yaw), day, gate, used, srts, api, actor=actor,
                                          donor=MOVEMENT_DONOR, waypoints=list(reversed(waypoints)),
                                          guide_end=day, guide_idle=IDLE, suffix=MORNING)
    return resident


def add_terrace_walker(config, resident, tables, resource, raw, api):
    from lake_talk import make_speaker

    actor = resident['actor']
    flow = talk.flow_path(actor)
    ai = f'AI/{actor}.root.ainb'
    template = (talk.ASSETS / TERRACE_AI).read_bytes()
    dawn, _ = presence_window(config, True, morning=True)
    graph = character_patrol.render_terrace(template, resident['waypoints'], config['woman_walk_time'],
                                           config['night_start_hour'], dawn[0], config['woman_evening_speed_mps'])
    output = make_speaker(actor, WOMAN_DONOR, 'Npc_Hylia_WN_cct_Standing', ITCHY,
                          {ai: graph, flow: (talk.ASSETS / Path(flow).name).read_bytes()},
                          tables, resource, raw, api, close_talk=True)
    path = f'Pack/Actor/{actor}.pack.zs'
    pack = api.zstool.Sarc(output[path])
    files = {key: pack.read(key) for key in pack.names()}
    paths = api.paths(actor)
    shape = api.byml.loads(files[paths['shape']])
    prism, = shape.pop('Prism')
    radius, height = prism['Radius'], prism['HeightHead']
    shape['Capsule'] = [{'CenterA': api.fmt.f3([0., radius, 0.]),
                         'CenterB': api.fmt.f3([0., height - radius, 0.]),
                         'Radius': radius, 'MaterialPresets': ['Material_Character']}]
    files[paths['shape']] = api.byml.dumps(shape)
    controller = api.byml.loads(files[paths['body_controller']])
    for unit in controller['RigidBodyControllerUnitAry']:
        unit['IsSkipTrackingWhenNoHit'] = False
    files[paths['body_controller']] = api.byml.dumps(controller)
    native_as = 'AS/Npc_Hylia_WN_003.root.asb'
    private_as = f'AS/{actor}.root.asb'
    as_data = raw(native_as + '.zs')
    as_data = character_idle.direct_clip(as_data, WALK, 134, 'Def_Move_Walk')
    output[private_as + '.zs'] = character_idle.direct_clip(as_data, character_patrol.RUN, 23, 'Def_Move_Run')
    resource.need(private_as, max(resource.get(native_as), len(as_data)) + 8192)
    root = api.byml.loads(files[paths['actor']])
    indices = range(2 * (len(resident['waypoints']) - 1))
    for key in character_patrol.bind_checkpoints(actor, indices, files, root['Components'], api):
        resource.need(key, len(files[key]) + 8192)
    root['Components']['ASRef'] = '?' + private_as
    files[paths['actor']] = api.byml.dumps(root)
    output[path] = api.zsmod.sarc_pack(files)
    resource.need(path, len(output[path]) + 65536)
    return output


def hall_stops(config, static, arch, api):
    patrol, = [rail for rail in static['Rails'] if rail['Hash'] == config['hall_approach_rail']
               and rail['Gyaml'] == 'Guide']
    approach = patrol['Points'][-1]
    doorway, rotation = arch['threshold'], arch['rotation']
    door_position = api.local_offset(doorway, rotation, config['hall_door_offset'])
    # The hall runs 12 hours ahead, so its daytime coincides with nighttime at the lake.
    return door_position, (approach['Translate'], approach['Rotate'])
