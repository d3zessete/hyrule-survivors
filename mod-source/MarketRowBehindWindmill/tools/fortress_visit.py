"""Let Child Link visit the fortress with the guards off duty."""
import copy
import math
from pathlib import Path
import re
import uuid
import zlib

import carpenter_flags as flags
import carpenter_prototype as prototype
import character_idle
import character_talk as talk
import forest_temple_warp as forest
import pedestal_quest as quest

# These groups contain the prison detectors, gate blockers, and archery start
# requests. Ordinary doors, terrain, and the archery scenery remain available.
ADULT_GROUPS = {
    'GerudoFortress_Common_178b.logic.module',
    'GerudoFortress_Common_35d7.logic.module',
    'GerudoFortress_Common_be48.logic.module',
    'GerudoFortress_Common_dbc1.logic.module',
    'GerudoFortress_Level_Room_06_ade9.logic.module',
    'GerudoFortress_Level_Exterior_01_089e.logic.module',
    'GerudoFortress_Level_Exterior_01_3bf7.logic.module',
    'MiniGame_HorsebackArchery_8380.logic.module',
    'MiniGame_HorsebackArchery_f7fc.logic.module',
}
ADULT_ACTORS = {
    'BalloonAttentionActor', 'Npc_Invisible_GerudoThief', 'Obj_DoorChainLock_A_01',
    'Obj_Gerudo_SwitchShutter_A_02',
    'Obj_Gerudo_SwitchShutter_A_03', 'Obj_Gerudo_SwitchShutter_A_05', 'Obj_Gerudo_SwitchShutter_A_07',
    'Obj_Gerudo_SwitchShutter_A_08',
}
RESCUE_ACTORS = re.compile(
    r'^(?:Area|EventRequestActor|EventRequestActorOnPlayerContact|NavMeshCutBoxArea|'
    r'CheckAttentionActor_GerudoWindow|BalloonAttentionActor_02)$'
)
GUARD_MODULES = (
    'GerudoFortress_Common_178b',
    'GerudoFortress_Common_1d80',
    'GerudoFortress_Level_Exterior_01_a401',
    'GerudoFortress_Level_Room_02_5d06',
    'GerudoFortress_Level_Room_05_ee1c',
    'GerudoFortress_Level_Room_06_ade9',
    'MiniGame_HorsebackArchery_8380',
)
RESCUE_CALL_MODULES = (
    'GerudoFortress_Level_Exterior_01_0b94',
    'GerudoFortress_Common_Level_CarpenterSet_01_6447',
    'GerudoFortress_Common_Level_CarpenterSet_04_e292',
    'GerudoFortress_Common_Level_CarpenterSet_04_219b',
    'GerudoFortress_Common_Level_CarpenterSet_01_fd1a',
    'GerudoFortress_Common_Level_CarpenterSet_02_054e',
    'GerudoFortress_Common_Level_CarpenterSet_03_b61d',
    'GerudoFortress_Common_Level_CarpenterSet_04_f55d',
)
RESCUE_CALL_NODES = {'ActorLogicAttentionActor', 'ActorLogicNpc', 'ActorLogicEventRequestActor'}
FORTRESS_CAPTAIN = 8607511372931424010
CAPTAIN_SOURCE = 'Npc_Gerudo_001'
CHILD_CAPTAIN = talk.PREFIX + 'FortressCaptainChild'
CAPTAIN_SHAPE = 'Npc_Gerudo_GEN_cct_Standing'
CAPTAIN_IDLE = 'Act_Normal_Wait'
SCHEDULE_ARCHIVE = 'Pack/AIScheduleParam.pack.zs'
RIDING_STAFF = {
    'Npc_Gerudo_003_Adult': (15666459625677028014, 'Npc_Gerudo_003_Adult_bbfb'),
    'Npc_Gerudo_008': (15755027030717238983, 'Npc_Gerudo_008_3a09'),
}
VALLEY_REQUEST = 1956733056468829422
DESERT_REQUEST = 609537137815511723
DESERT_GATE = 10122343299991921291
DESERT_BARRIER = 1998092149860938747
VALLEY_LOGIC = 'Logic/GerudoFortress_ValleyExit.logic.module.ainb'
DESERT_LOGIC = 'Logic/GerudoFortress_DesertExit.logic.module.ainb'
TRAINING_REQUEST = 16659021570705780937
TRAINING_SHUTTER = 3728783310946876715
TRAINING_LOGIC = 'Logic/GerudoFortress_TrainingEntrance.logic.module.ainb'
TRAINING_GATE = 'Logic/GerudoFortress_Common_c105.logic.module.ainb'
VALLEY_BINDING = 'FieldAndDungeonEntranceEventRequestActor_ChildValley'
RETURN_LOGIC = 'Logic/GerudoValley_ChildFortressEntrance.logic.module.ainb'
RETURN_DONOR = 4924327040460826421
RETURN_PRELOAD = 2084314733015034846
TALK_DONOR = 'Npc_Gerudo_004_C0_T'
OWL = talk.PREFIX + 'FortressOwl'
FOREST_OWL = talk.PREFIX + 'ForestCourtyardOwl'
OWL_PACK = f'Pack/Actor/{OWL}.pack.zs'


def schedule_path(guard):
    return f'Component/AIScheduleParam/{guard}.game__component__AIScheduleParam.bgyml'


def speaker(guard):
    return f'{talk.PREFIX}Child{guard.removeprefix("Npc_")}'


def talk_hook(guard):
    return {
        '$parent': 'Work/AISchedule/OnPlayerTalk/OnPlayerTalkBase.game__aischedule__OnPlayerTalk.gyml',
        '$type': 'game__aischedule__OnPlayerTalk',
        'EventName': f'Work/Event/EventSetting/{talk.event_name(speaker(guard))}.engine__event__EventSettingParam.gyml',
    }


def inherited_schedule(stock, raw, api):
    if '$parent' not in stock:
        return {}
    path = stock['$parent'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    archive = api.zstool.Sarc(raw(SCHEDULE_ARCHIVE))
    return api.byml.loads(archive.read(path))


def child_schedule(stock, guard, parent, expressions, stock_expressions, *, actions=None):
    default = dict(parent.get('DefaultSchedule', {}), **stock['DefaultSchedule'])
    child = dict(default, EventEntry=[talk_hook(guard)])
    if actions is not None:
        child['ActionSchedule'] = actions
    # BoolExp uses 0 for a Boolean flag, 10 for a nested expression,
    # 5 for NOT, and 3 for AND.
    adult = [(0, flags.name_hash(quest.CHILD)), (5,)]
    fallback = list(adult)
    adult_schedules = []
    stock_schedules = stock.get('ConditionalSchedule', parent.get('ConditionalSchedule', ()))
    for index, schedule in enumerate(stock_schedules):
        flag = flags.name_hash(schedule['ConditionFlag'])
        condition = [(10 if flag in stock_expressions else 0, flag)]
        if schedule.get('IsReverseCondition'):
            condition.append((5,))
        name = f'{speaker(guard)}_AdultSchedule{index}_Exp'
        expressions[name] = [*adult, *condition, (3,)]
        adult_schedules.append(dict(schedule, ConditionFlag=name, IsReverseCondition=False))
        fallback.extend((*condition, (5,), (3,)))

    name = f'{speaker(guard)}_AdultDefault_Exp'
    expressions[name] = fallback
    adult_schedules.append(dict(default, ConditionFlag=name, IsReverseCondition=False))
    # All native hooks, including approach balloons and pass-dependent talk,
    # live in adult-only schedules. The child default just offers manual talk.
    return dict(stock, DefaultSchedule=child, ConditionalSchedule=adult_schedules)


def guard_paths(module):
    return f'Logic/{module}_ChildVisit.logic.module.ainb', f'Logic/{module}.logic.module.ainb'


def work_path(path):
    stem = Path(path).stem
    return f'Logic/Module/{stem.removesuffix(".logic.module")}/{stem}.ain'


def clone_placement(actor, label, used, srts, api):
    actor_id = api.windmill_elevator.fresh_id(label, used)
    srt = zlib.crc32(label.encode())
    if srt in srts:
        raise ValueError(f'Gerudo transform ID collision for {label}')
    srts.add(srt)
    return dict(actor, Hash=actor_id, Phive={'Placement': {'ID': actor_id}}, SRTHash=api.byml.U32(srt))


def compile_captain(destination, pages):
    # The Temple memory and the courtyard captain read from the same table.
    talk.compile_assets(CHILD_CAPTAIN, destination, talk.message_file(speaker(CAPTAIN_SOURCE)),
                        tuple(talk.pages_table(pages)),
                        interaction=talk.interaction_graph(CHILD_CAPTAIN, CHILD_CAPTAIN, command=CAPTAIN_IDLE))


def add_captain(config, static, used, srts, maps, tables, resource, raw, api, *, source_scene):
    from lake_details import place
    from lake_talk import make_speaker

    paths = (talk.flow_path(CHILD_CAPTAIN), f'AI/{CHILD_CAPTAIN}.root.ainb')
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in paths}
    maps.update(make_speaker(CHILD_CAPTAIN, CAPTAIN_SOURCE, CAPTAIN_SHAPE, CAPTAIN_IDLE, compiled,
                             tables, resource, raw, api))
    rotation = [0., math.radians(config['yaw_degrees']), 0.]
    placement = place(static, CHILD_CAPTAIN, f'{quest.GERUDO}/{CHILD_CAPTAIN}', config['position'],
                      rotation, [1.] * 3, used, srts, api)
    static['Actors'][-1]['Presence'] = quest.presence(quest.CHILD)
    return dict(placement, actor=CHILD_CAPTAIN, source_actor=CAPTAIN_SOURCE, source_scene=source_scene,
                source_hash=FORTRESS_CAPTAIN, collision_shape=CAPTAIN_SHAPE, event=talk.event_name(CHILD_CAPTAIN))


def add_owl(config, static, dynamic, used, srts, arrival, tables, resource, raw, scene_path, api,
            *, scene, actor, room_id=None):
    """Place Kaepora and his perch with a private, manual Talk interaction."""
    byml = api.byml
    source_scene = config['source_scene']
    perch_config = config['perch']
    pack_path = f'Pack/Actor/{actor}.pack.zs'
    ai_path = f'AI/{actor}.root.ainb'
    donor, rock = (
        next(a for a in byml.loads(raw(scene_path(source_scene, layer)))['Actors']
             if a['Hash'] == source['source_hash'] and a['Gyaml'] == source['source_actor'])
        for layer, source in (('Static', config), ('Dynamic', perch_config)))
    perch = clone_placement(rock, f'{scene}/{actor}/Perch', used, srts, api)
    perch.update(Bakeable=False, Presence=quest.presence(quest.CHILD),
                 Translate=perch_config['position'], Scale=perch_config['scale'])
    dynamic['Actors'].append(perch)
    # Preserve the summit owl's foot offset above the center of its perch.
    position = [base + (a - b) * scale for base, a, b, scale in
                zip(perch['Translate'], donor['Translate'], rock['Translate'], perch['Scale'], strict=True)]
    yaw = math.atan2(arrival[0] - position[0], arrival[2] - position[2])
    owl = clone_placement(donor, f'{scene}/{actor}', used, srts, api)
    del owl['Links']
    if room_id is not None:
        perch.setdefault('Dynamic', {})['DefaultDungeonRoomIndex'] = room_id
        owl.setdefault('Dynamic', {})['DefaultDungeonRoomIndex'] = room_id
    owl.update(Gyaml=actor, Presence=quest.presence(quest.CHILD), Translate=position, Rotate=[0., yaw, 0.])
    static['Actors'].append(owl)

    native = donor['Gyaml']
    donor_path = f'Pack/Actor/{native}.pack.zs'
    original = raw(donor_path)
    pack = api.zstool.Sarc(original)
    variant = byml.loads(pack.read(api.fmt.actor_path(native)))
    base = variant['$parent'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
    root = byml.loads(pack.read(base))
    components = root['Components']
    # Retain the native model, rig, and perched physics. The summit schedule,
    # approach triggers and flight state are never bound to this actor.
    for key in ('AIScheduleRef', 'AnimeDrivenMoveRef', 'GameParameterTableRef', 'PerceptionReceiverRef'):
        del components[key]
    native_as = components['ASRef'].removeprefix('?') + '.zs'
    if character_idle.COMMAND not in character_idle.command_roots(raw(native_as)):
        raise ValueError(f'Missing owl idle in {native_as}')
    contents = {path: pack.read(path) for path in pack.names()
                if not path.startswith(('Actor/', 'AI/', 'GameParameter/', 'Component/AnimeDrivenMoveParam/'))}
    talk.bind_actor(actor, contents, root, resource, raw, api)
    ai_info = f'AI/AIInfo/{actor}.engine__actor__AIInfo.bgyml'
    components['AIInfoRef'] = '?' + ai_info
    contents[ai_info] = byml.dumps({'RootAIRef': f'Work/AI/Root/{actor}.root.ain'})
    contents[ai_path] = (talk.ASSETS / Path(ai_path).name).read_bytes()
    root_path = api.fmt.actor_path(actor)
    contents[root_path] = byml.dumps(root)
    event = talk.flow_path(actor)
    files = {pack_path: api.zsmod.sarc_pack(contents, like=original),
             event: (talk.ASSETS / Path(event).name).read_bytes()}
    prototype.reserve(files, resource, raw, pack_path, donor_path)
    resource.need(event, max(len(files[event]) + 8192, resource.get(talk.STOCK_TALK_FLOW)))
    for path in (root_path, ai_info, ai_path):
        resource.need(path, len(contents[path]) + 8192)
    for rows in tables.values():
        row, = [row for row in rows if row['__RowId'] == native]
        rows.append(dict(row, __RowId=actor))
    rock_pack = api.zstool.Sarc(raw(f'Pack/Actor/{rock["Gyaml"]}.pack.zs'))
    rock_shapes = [path for path in rock_pack.names() if path.startswith('Phive/ShapeParam/')]
    return files, {'actor': actor, 'hash': int(owl['Hash']), 'position': position, 'rotation': owl['Rotate'],
                   'source_actor': native, 'source_scene': source_scene, 'source_hash': int(donor['Hash']),
                   'event': talk.event_name(actor), 'animation_command': character_idle.COMMAND,
                   'perch': {'actor': rock['Gyaml'], 'hash': int(perch['Hash']), 'source_hash': int(rock['Hash']),
                             'position': perch['Translate'], 'scale': perch['Scale'], 'collision_shapes': rock_shapes}}


def gate(static, dynamic, used, srts, api):
    actors = {a['Hash']: a for scene in (static, dynamic) for a in scene['Actors']}
    captain = actors[FORTRESS_CAPTAIN]
    if (captain['Gyaml'], captain.get('Name')) != (CAPTAIN_SOURCE, 'FortressCleared'):
        raise ValueError('Expected the post-rescue captain in the fortress courtyard')
    selected = {FORTRESS_CAPTAIN}
    patrols = {}
    rescue_calls = {}
    for group in static['AiGroups']:
        module = group['Logic'].rsplit('/', 1)[-1].removesuffix('.ain')
        base = module.removesuffix('.logic.module')
        if base in (*GUARD_MODULES, *RESCUE_CALL_MODULES):
            path, donor = guard_paths(base)
            group['Logic'] = work_path(path)
            (patrols if base in GUARD_MODULES else rescue_calls)[path] = donor
        if module not in ADULT_GROUPS and not module.startswith('GerudoFortress_Common_Level_CarpenterSet_'):
            continue
        selected.update(ref['Reference'] for ref in group['References'] if ref['Reference'] in actors
                        and RESCUE_ACTORS.fullmatch(actors[ref['Reference']]['Gyaml']))
    for actor_id, actor in actors.items():
        kind = actor['Gyaml']
        if actor_id == TRAINING_SHUTTER:
            continue
        if (kind in ADULT_ACTORS or kind.startswith(('Enemy_MiddleBoss_GerudoThief',
                                                     'Obj_Dungeon_SmallKey_GerudoFortress'))
                or re.fullmatch(r'Npc_Hylia_01[3-6]_Adult', kind)
                or 'GotoPrison' in actor.get('Dynamic', {}).get('RequestEventName', '')):
            selected.add(actor_id)
    for actor_id in selected:
        actor = actors[actor_id]
        # The shutters and restricted door load their moving collision through
        # the stock actor physics controllers, including models marked bakeable.
        # Story-gated key props also keep their normal flags. They are
        # addressed by the child-absent encounter actors and triggers.
        actor.setdefault('Presence', quest.presence(quest.CHILD, negated=True))
    hidden = sorted(int(actor_id) for actor_id in selected if actors[actor_id]['Presence']['FlagName'] == quest.CHILD)

    # Check age at both adult-only doors and their scene transitions.
    # The valley road still offers its dedicated Child Link exit.
    valley, desert, training = [next(group for group in static['AiGroups']
                          if any(r['Reference'] == key for r in group['References']))
                      for key in (VALLEY_REQUEST, DESERT_REQUEST, TRAINING_REQUEST)]
    valley['Logic'] = work_path(VALLEY_LOGIC)
    desert['Logic'] = work_path(DESERT_LOGIC)
    training['Logic'] = work_path(TRAINING_LOGIC)

    original = actors[VALLEY_REQUEST]
    transition = clone_placement(original, quest.CHILD_VALLEY_GO, used, srts, api)
    actor_id = transition['Hash']
    transition.update(Name=quest.CHILD_VALLEY_GO, Links=[dict(link, Src=actor_id) for link in original['Links']],
                      Dynamic=dict(original['Dynamic'], FirstEventName=quest.CHILD_VALLEY_GO,
                                   NextEventName=quest.CHILD_VALLEY_ARRIVE, NextBancParamNameAdult=quest.CHILD_VALLEY,
                                   IsNoDisplayMapIcon=True))
    static['Actors'].append(transition)
    valley['References'].append({'Id': VALLEY_BINDING, 'Path': VALLEY_BINDING, 'Reference': actor_id})
    for key in ('FarDeleteGroups', 'SimultaneousGroups'):
        members, = [group for group in static[key] if VALLEY_REQUEST in group]
        members.append(actor_id)
        members.sort()
    return hidden, patrols, rescue_calls, {'valley': {'child_request': int(actor_id), 'logic': VALLEY_LOGIC},
                                          'desert': {'gate': DESERT_GATE, 'barrier': DESERT_BARRIER,
                                                     'logic': DESERT_LOGIC},
                                          'training': {'request': TRAINING_REQUEST, 'gate': TRAINING_SHUTTER,
                                                       'logic': TRAINING_LOGIC}}


def valley_return(static, dynamic, params, adult_static, adult_dynamic, adult_params, used, srts, api):
    donors = {a['Hash']: a for a in adult_static['Actors']}
    request = donors[RETURN_DONOR]
    group, = [g for g in adult_static['AiGroups'] if any(
        ref['Reference'] == RETURN_DONOR for ref in g['References'])]
    ids = {ref['Reference'] for ref in group['References']} | {link['Dst'] for link in request['Links']}
    label = quest.CHILD_FORTRESS_GO
    clones = {key: clone_placement(donors[key], f'{label}/{key}', used, srts, api) for key in sorted(ids)}
    transition = clones[RETURN_DONOR]
    transition.update(Name=label,
                      Links=[dict(link, Src=transition['Hash'], Dst=clones[link['Dst']]['Hash'])
                             for link in request['Links']],
                      Dynamic={'FirstEventName': label, 'IsNoDisplayMapIcon': True,
                               'NextBancParamNameAdult': quest.GERUDO, 'NextBancParamNameChild': quest.GERUDO,
                               'NextEventName': quest.CHILD_FORTRESS_ARRIVE,
                               'NextStartPosName': quest.CHILD_FORTRESS_START})
    static['Actors'].extend(clones.values())
    group_id = api.windmill_elevator.fresh_id(f'{label}/group', used)
    static['AiGroups'].append(dict(group, Hash=group_id, Logic=work_path(RETURN_LOGIC), References=[
        dict(ref, Reference=clones[ref['Reference']]['Hash']) for ref in group['References']]))
    static['AiGroups'].sort(key=lambda item: item['Hash'])
    members = sorted(clones[ref['Reference']]['Hash'] for ref in group['References'])
    for key in ('FarDeleteGroups', 'SimultaneousGroups'):
        static[key].append(members)

    preloader, = [a for a in adult_dynamic['Actors'] if a['Hash'] == RETURN_PRELOAD]
    preloader = clone_placement(preloader, f'{label}/preload', used, srts, api)
    preloader['Dynamic'] = {key: value for key, value in preloader['Dynamic'].items() if key != 'EnableGameData'}
    dynamic['Actors'].append(preloader)
    preload, = [unit for unit in adult_params['OptimizeChangeBancUnits']
                if unit['BancParamName'] == quest.GERUDO and not unit.get('IsReverse')]
    params['OptimizeChangeBancUnits'].append({key: value for key, value in preload.items()
                                               if key != 'EnableGameDataHash'})
    return {'child_request': int(transition['Hash']), 'group': int(group_id),
            'trigger': int(next(a['Hash'] for a in clones.values() if a['Gyaml'] == 'Area')),
            'logic': RETURN_LOGIC, 'source_request': RETURN_DONOR,
            'source_area': int(next(key for key, a in clones.items() if a['Gyaml'] == 'Area'))}


def bind_bool(node, name, source):
    slot, = [i for i in node['Parameters']['Inputs']['Bool'] if i['Name'] == name]
    plugs = node['Plugs'].setdefault('Generic', [])
    if slot['Node Index'] >= 0:
        plug, = [p for p in plugs if p['Name'] == name]
        node['Queries'].remove(slot['Node Index'])
        plug['Node Index'] = source[0]
    else:
        plugs.append({'Node Index': source[0], 'Name': name})
        slot['Flags'] = []
    node['Queries'].append(source[0])
    slot.update({'Node Index': source[0], 'Output Index': source[1]})


def add_node(graph, template):
    node = copy.deepcopy(template)
    index = len(graph['Nodes'])
    node.update({'Node Index': index, 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, f'{graph["Filename"]}/{index}'))})
    graph['Nodes'].append(node)
    return node


def bool_gate(graph, template, source, condition):
    node = add_node(graph, template)
    node['Queries'] = [source[0], condition[0]]
    node['Parameters']['Inputs']['Bool'][0]['Sources'] = [
        {'Node Index': index, 'Output Index': port, 'Flags': []} for index, port in (source, condition)]
    node['Plugs']['Generic'][0]['Node Index'] = source[0]
    return node['Node Index'], 1


def compile_assets(romfs, destination):
    from ainb import AINB

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    def write(path, graph):
        binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
        if AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)

    native = read(forest.FLAG_GATE_DONOR)['Nodes']
    both, age = native[2], native[4]
    if (both['Name'], age['Name']) != ('OperateAND', 'HoldIsChildhoodOrAdulthood'):
        raise ValueError('Unexpected stock age gate templates')
    riding_bindings = {binding for _, binding in RIDING_STAFF.values()}

    for module in GUARD_MODULES:
        path, donor = guard_paths(module)
        graph = read(donor)
        graph['Filename'] = Path(path).stem
        adult = add_node(graph, age)['Node Index'], 0
        gates = {}
        for node in graph['Nodes'][:adult[0]]:
            if node['Name'] != 'ActorLogicNpcSecurityGuard':
                continue
            binding, = [p['Default Value'] for p in node['Properties']['String'] if p['Name'] == 'InstanceName']
            enable, = [i for i in node['Parameters']['Inputs']['Bool'] if i['Name'] == 'EnableSecurityGuard']
            source = enable['Node Index'], enable['Output Index']
            if source[0] == -1 and not enable['Default Value']:
                continue
            if source[0] not in range(adult[0]):
                raise ValueError(f'Unexpected security guard input in {donor}')
            if source not in gates:
                gates[source] = bool_gate(graph, both, source, adult)
            bind_bool(node, 'EnableSecurityGuard', gates[source])
            if binding in riding_bindings:
                delete, = [i for i in node['Parameters']['Inputs']['Bool'] if i['Name'] == 'Logic_Delete']
                source = delete['Node Index'], delete['Output Index']
                if source[0] != -1:
                    if source not in gates:
                        gates[source] = bool_gate(graph, both, source, adult)
                    bind_bool(node, 'Logic_Delete', gates[source])
        if not gates:
            raise ValueError(f'No active guard security inputs in {donor}')
        write(path, graph)

    for module in RESCUE_CALL_MODULES:
        path, donor = guard_paths(module)
        graph = read(donor)
        graph['Filename'] = Path(path).stem
        adult = add_node(graph, age)['Node Index'], 0
        for node in graph['Nodes'][:adult[0]]:
            if node['Name'] not in RESCUE_CALL_NODES:
                continue
            create, = [i for i in node['Parameters']['Inputs']['Bool'] if i['Name'] == 'Logic_Create']
            if create['Node Index'] != -1 or not create['Default Value']:
                raise ValueError(f'Unexpected rescue call actor lifetime in {donor}')
            bind_bool(node, 'Logic_Create', adult)
            if node['Name'] == 'ActorLogicEventRequestActor':
                request, = [i for i in node['Parameters']['Inputs']['Bool'] if i['Name'] == 'EventRequestTrigger']
                source = request['Node Index'], request['Output Index']
                if source[0] >= 0:
                    bind_bool(node, 'EventRequestTrigger', bool_gate(graph, both, source, adult))
        write(path, graph)

    graph = read(TRAINING_GATE)
    door, = [node for node in graph['Nodes'] if node['Name'] == 'ActorLogicGateDoor']
    opening, = [i for i in door['Parameters']['Inputs']['Bool'] if i['Name'] == 'isOpen']
    adult = add_node(graph, age)['Node Index'], 0
    bind_bool(door, 'isOpen', bool_gate(graph, both, (opening['Node Index'], opening['Output Index']), adult))
    write(TRAINING_GATE, graph)

    for path in (VALLEY_LOGIC, DESERT_LOGIC, TRAINING_LOGIC, RETURN_LOGIC):
        graph = read(forest.ENTRANCE_LOGIC)
        graph['Filename'] = Path(path).stem
        _, sensor, request, output = graph['Nodes']
        if path == VALLEY_LOGIC:
            child = add_node(graph, request)
            child['Properties']['String'][0]['Default Value'] = VALLEY_BINDING
        age_index = add_node(graph, age)['Node Index']
        hit = sensor['Node Index'], 0
        if path == VALLEY_LOGIC:
            bind_bool(request, 'EventRequestTrigger', bool_gate(graph, both, hit, (age_index, 0)))
            bind_bool(child, 'EventRequestTrigger', bool_gate(graph, both, hit, (age_index, 1)))
        else:
            route = bool_gate(graph, both, hit, (age_index, int(path == RETURN_LOGIC)))
            bind_bool(request, 'EventRequestTrigger', route)
            bind_bool(output, 'IsHit', route)
        write(path, graph)
