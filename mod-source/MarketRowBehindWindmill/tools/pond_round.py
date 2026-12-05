"""Timed hammer challenge for the fishing-pond hall."""
from functools import partial
import math
from pathlib import Path
import struct

import carpenter_flags as flags
import character_talk as talk
import fortress_visit as logic
import navi_balloon
import pond_prize
import waystone_travel as travel


PREFIX = 'LakeHyliaHousing_PondRound'
START = PREFIX + 'Start'
FINISH = PREFIX + 'Finish'
ACTIVE = PREFIX + 'Active'
REQUEST = 'RoundResults'
MODULE = f'Logic/{PREFIX}.logic.module.ainb'
FIRE_ROOM = 'Banc/FireTemple/FireTemple_Static.bcett.byml.zs'
FIRE_STACK = 'Logic/Gimmick_Hammer_Destruction_03_Prefab_3dc1.logic.module.ainb'
FIRE_SWITCH = 'Logic/FireTemple_Level_Room_14_Prefab_c7b7.logic.module.ainb'
FIRE_DOORS = 'Logic/FireTemple_Level_Room_10_Prefab_c0e4.logic.module.ainb'
INT_DONOR = 'Logic/WaterTemple_Level_Room_17_Prefab_8d7f.logic.module.ainb'
SIMPLE_DONOR = 'Logic/GerudoFortress_Common_305a.logic.module.ainb'
FERRY_GRAPH = 'Logic/ShadowTemple_Level_Room_B3FB4F_J_Prefab_0d87.logic.module.ainb'
RACE = 'BGM_MiniGame'
CLOCK = 'ChallengeSystemActor'
HAMMER = 'Item_Hammer'
BRICK_BOTTOM = 'Obj_FireTemple_HammerSlipPillar_A_02'
BRICK_TOP = 'Obj_FireTemple_HammerSlipPillar_A_01'
SWITCH = 'Obj_HammerSwitch_A_01'
SLUG = 'Enemy_TorchSlug'
DOOR = 'Enemy_TrickyDoor'
FENCE = 'MarketRowWindmill_DekuDoorFence'
DONORS = {
    BRICK_BOTTOM: 8631015018825373343, BRICK_TOP: 14807980761831058563,
    SWITCH: 244062694158042550, SLUG: 5930553965653627978, DOOR: 1357454618756669151,
}
PRIVATE = {name: PREFIX + suffix for name, suffix in (
    (BRICK_BOTTOM, 'LowerBlock'), (BRICK_TOP, 'TopBlock'), (SWITCH, 'Switch'), (SLUG, 'Slug'), (DOOR, 'TrickyDoor'),
)}
STACKS = 8
BLOCKS_PER_STACK = 3
CORNERS = 4
SLUGS_PER_CORNER = 3
DOORS = ('LeftTrickyDoor', 'RightTrickyDoor', 'BackTrickyDoor')
SLUG_ACTORS = (PRIVATE[SLUG], *(PRIVATE[SLUG] + str(index) for index in range(2, CORNERS + 1)))
PACK_ACTORS = (*PRIVATE.values(), *SLUG_ACTORS[1:])
DEFEAT_KEYS = (*SLUG_ACTORS, PRIVATE[DOOR])
FENCE_FLAGS = tuple(f'{PREFIX}Corner{index}Open' for index in range(1, CORNERS + 1))
TARGETS = STACKS * BLOCKS_PER_STACK + CORNERS + len(DOORS)
RESULT_CARDS = ('Result', 'RewardResult', 'CallOutside')
START_CARDS = ('Rules', 'NeedHammer', 'AlreadyTimed')
TIMER_RESULTS = ('MiniGame_TimerMinute', 'MiniGame_TimerSecond', 'MiniGame_TimerMilliSecond')
TEXT = {
    'en': ('Smash 24 blocks and three fake doors.\nHit all four switches. Three slugs guard each.\nTarget time  {target}',
           'Time  ',
           'That rage! What a beautiful performance!\nCome get your reward!',
           'You need the Megaton Hammer to play.', 'Finish your current timed challenge first.', 'Try again', 'Leave'),
    'de': ('Zerschlage 24 Blöcke und drei falsche Türen.\nVier Schalter, je drei Schnecken. Zielzeit  {target}',
           'Zeit  ',
           'Diese Wut! Was für ein herrlicher Auftritt!\nKomm und hol dir deine Belohnung!',
           'Du brauchst den Stahlhammer.', 'Beende zuerst deine laufende Zeitprüfung.', 'Nochmal', 'Verlassen'),
    'es': ('Rompe 24 bloques y tres puertas falsas.\nCuatro interruptores, tres babosas por cada uno.\nTiempo objetivo  {target}',
           'Tiempo  ',
           '¡Qué rabia! ¡Qué actuación tan hermosa!\n¡Ven a por tu recompensa!',
           'Necesitas el martillo para jugar.', 'Termina primero tu desafío contrarreloj.', 'Reintentar', 'Salir'),
    'it': ('Rompi 24 blocchi e tre porte finte.\nQuattro interruttori, tre lumache per ciascuno.\nTempo obiettivo  {target}',
           'Tempo  ',
           'Che furia! Che spettacolo sublime!\nVieni a ritirare la tua ricompensa!',
           'Ti serve il martello per giocare.', 'Prima finisci la sfida a tempo in corso.', 'Riprova', 'Esci'),
    'fr': ('Brise 24 blocs et trois fausses portes.\nQuatre interrupteurs, trois limaces par coin.\nTemps cible  {target}',
           'Temps  ',
           'Quelle rage ! Quel beau spectacle !\nViens chercher ta récompense !',
           'Il te faut la masse des Titans pour jouer.', 'Termine d’abord ton défi chronométré.', 'Réessayer', 'Quitter'),
}


def time_tag(flag):
    name = flag.encode('ascii')
    # GameData integer substitution, as used on Dampé's finish card.
    return struct.pack('<BHHHH', 14, 2, 10, len(name) + 5, len(name)) + name + b'\xff\xff\x00'


def time_text(label, fields):
    minute, second, fraction = map(time_tag, fields)
    return label.encode('utf-8') + minute + b':' + second + b'.' + fraction


def messages(language):
    rules, result, call, need_hammer, already_timed, retry, leave = TEXT.get(language, TEXT['en'])
    time = time_text(result, TIMER_RESULTS)
    return ({'Rules': rules.format(target=f'{pond_prize.MINUTES}:00'),
             'NeedHammer': need_hammer, 'AlreadyTimed': already_timed},
            {'Result': time, 'RewardResult': time, 'CallOutside': call, '0001': retry, '0002': leave})


def system_speaker(chart):
    from evfl.common import ActorIdentifier

    speaker, = chart.actors
    speaker.identifier = ActorIdentifier('SystemTextNPC')
    del speaker.params.data['ExceptionalBindType']


def set_active(event, value, following=None, *, name='RoundActive'):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataBool',
                        {'GameDataName': ACTIVE, 'Index': -1, 'Value': value}, following)


def stop_round(event, following):
    music = event.action('StopMusic', 'SoundSystemActor', 'EventTriggerSoundStopBGM',
                         {'BGMName': RACE, 'IsUseSuspendFade': False}, following)
    hide = event.action('HideTimer', CLOCK, 'EventTriggerUnshowTimerUI', {}, music)
    return event.action('StopTimer', CLOCK, 'EventTriggerMiniGameTimerStop', {}, hide)


def start_round(event, following):
    timer = event.action('StartClock', CLOCK, 'EventTriggerMiniGameTimerStart', {}, following)
    show = event.action('ShowClock', CLOCK, 'EventTriggerShowTimerUI', {}, timer)
    clock = event.action('SetClock', CLOCK, 'EventTriggerMiniGameTimerSetting',
                         {'IsCountDown': False, 'TimerLimit': 108000}, show)
    return event.action('StartMusic', 'SoundSystemActor', 'EventTriggerStartBgmSimple',
                        {'BGMName': RACE, 'IsReleaseDucking': True, 'CommandLife': 2}, clock)


def change_scene(event, name, banc, start, *, boot='', item_warp=False, fade_out=True):
    load = event.action(name + 'Load', 'GameSystemActor', 'EventReserveBancChange', {
        'IsWaitEnd': True, 'IsStartOnEvent': False, 'NextBanc': banc, 'NextStartPos': start,
        'FadePattern': 1, 'BootEventName': boot, 'EventStarterName': '', 'IsItemWarp': item_warp,
        'NextPosition': [0., 0., 0.], 'NextStartRot': [0., 0., 0.],
    })
    if not fade_out:
        return load
    return event.action(name + 'Fade', 'UISystemActor', 'EventEventFadeOut',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}, load)


def choice(card, event, cases, *, labels=(1, 2), default=0, name='Answer'):
    from evfl.util import make_index

    count = len(labels)
    card.data.params.data.update(ChoiceNumber=count, ChoiceDefaultNo=default,
                                 ChoiceCancelNo=count - 1 if count > 1 else -1,
                                 EndDialogOption=2)
    for position, label in enumerate(labels, 1):
        card.data.params.data[f'ChoiceLabel{position}'] = label
    card.data.nxt = make_index(event.switch(name, 'GameSystemActor', f'EventQueryTalkChoice{max(2, count)}', cases))


def configure_start(chart, *, field, porch):
    from evfl.util import make_index

    system_speaker(chart)
    rules, need_hammer, already_timed = chart.events
    event = travel.EventGraph(chart)
    cheer = event.action('ResetHammerCheer', 'GameDataActor', 'EventTriggerSetGameDataBool',
                         {'GameDataName': navi_balloon.read_flag('HammerStart'), 'Index': -1, 'Value': False},
                         set_active(event, True))
    rules.data.nxt = make_index(start_round(event, cheer))
    leave = change_scene(event, 'ReturnToPorch', field, porch)
    for warning in (need_hammer, already_timed):
        warning.data.nxt = make_index(leave)
    hammer = event.switch('HasHammer', 'GameDataActor', 'EventQueryCheckIsGet',
                          {0: rules, 1: need_hammer}, {'ActorName': HAMMER})
    ready = event.switch('TimerIsCounting', CLOCK, 'EventQueryMiniGameTimerIsCounting',
                         {0: already_timed, 1: hammer})
    fade = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}, ready)
    reset = fade
    for index, key in reversed(tuple(enumerate(DEFEAT_KEYS))):
        reset = event.action(f'ResetDefeats{index}', 'GameDataActor', 'EventTriggerSetGameDataInt',
                             {'GameDataName': defeat_flag(key), 'Index': -1, 'Value': 0}, reset)
    for index, flag in reversed(tuple(enumerate((*FENCE_FLAGS, *OBJECTIVE_FLAGS.values())))):
        reset = event.action(f'ResetRoundFlag{index}', 'GameDataActor', 'EventTriggerSetGameDataBool',
                             {'GameDataName': flag, 'Index': -1, 'Value': False}, reset)
    chart.entry_points[0].main_event = make_index(set_active(event, False, reset, name='InitializeRound'))


def configure_finish(chart, *, area, arrival, field, porch, reward_porch, payout, host):
    from evfl.util import make_index

    system_speaker(chart)
    result, reward_result, call = chart.events
    event = travel.EventGraph(chart)
    replay = change_scene(event, 'Retry', area, arrival, boot=talk.event_name(START))
    leave = change_scene(event, 'Leave', field, porch)
    choice(result, event, {0: replay, 1: leave})
    return_to_host = change_scene(event, 'ReturnForReward', field, reward_porch, boot=talk.event_name(payout))
    call.data.nxt = make_index(return_to_host)
    reward_result.data.nxt = make_index(call)
    after = pond_prize.queue(event, TIMER_RESULTS, result, reward_result)
    finish = event.action('FinishSignal', 'UISystemActor', 'EventShowFinish',
                          {'IsWaitEnd': True, 'IsNewRecords': False, 'Type': 0, 'MiniGameType': 0}, after)
    chart.entry_points[0].main_event = make_index(set_active(event, False, stop_round(event, finish), name='EndRound'))
    talk.name_dialogue(chart, host)


def stack_names(stack):
    return tuple(f'Stack_{stack + 1}_Block_{level + 1}' for level in range(BLOCKS_PER_STACK))


def corner_names(corner):
    name = f'Corner_{corner + 1}'
    return (tuple(f'{name}_Slug_{i + 1}' for i in range(SLUGS_PER_CORNER)),
            tuple(f'{name}_Fence_{i + 1}' for i in range(2)), name + '_Switch')


OBJECTIVE_FLAGS = {name: f'{PREFIX}Cleared_{name}' for name in (
    *(block for stack in range(STACKS) for block in stack_names(stack)),
    *(corner_names(corner)[2] for corner in range(CORNERS)), *DOORS)}


def defeat_flag(key):
    return 'DefeatedEnemyNum.' + key


def compile_logic(romfs, destination):
    from ainb import AINB

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(SIMPLE_DONOR)
    _, reader, both, simple, _ = graph['Nodes']
    ferry = read(FERRY_GRAPH)
    request, pulse = (ferry['Nodes'][i] for i in (0, 38))
    switch, set_bool = (read(FIRE_SWITCH)['Nodes'][i] for i in (6, 22))
    read_int, compare = (read(INT_DONOR)['Nodes'][i] for i in (7, 8))
    door_graph = read(FIRE_DOORS)['Nodes']
    door, area, observe = (door_graph[i] for i in (2, 4, 8))
    either = next(n for n in read(FIRE_STACK)['Nodes'] if n['Name'] == 'OperateOR')
    templates = (reader, both, either, simple, request, pulse, switch, set_bool, read_int, compare, door, area, observe)
    expected = ('HoldGameDataGetBoolSimple', 'OperateAND', 'OperateOR', 'ActorLogicSimpleActor',
                'ActorLogicEventRequestActor',
                'OperateANDPulse', 'ActorLogicBootUpForceControlIsFirstOn', 'TriggerGameDataSetBoolTrue',
                'HoldGameDataGetIntSimple', 'OperateCompareInt', 'ActorLogicEnemyTrickyDoor',
                'ActorLogicAreaActor', 'HoldActorObserverBySensorHitInfo')
    if tuple(n['Name'] for n in templates) != expected:
        raise ValueError('Unexpected stock hammer challenge logic templates')
    graph.update(Filename=Path(MODULE).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def node(template, *, instance=None):
        result = logic.add_node(graph, template)
        if instance is not None:
            field, = [field for field in result['Properties']['String'] if field['Name'] == 'InstanceName']
            field['Default Value'] = instance
            result.update(Queries=[], Plugs={})
            for slot in result['Parameters']['Inputs']['Bool']:
                slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        return result

    def output(source, name):
        outputs = source['Parameters']['Outputs']['Bool']
        (port, slot), = [(i, slot) for i, slot in enumerate(outputs) if slot['Name'] == name]
        slot['Is Output'] = True
        return source['Node Index'], port

    def all_true(sources):
        result, *rest = sources
        for condition in rest:
            result = logic.bool_gate(graph, both, result, condition)
            output(graph['Nodes'][result[0]], 'True')
        return result

    def rising(source):
        edge = node(pulse)
        slot = edge['Parameters']['Inputs']['Bool'][0]
        slot.pop('Sources', None)
        slot.update({'Node Index': source[0], 'Output Index': source[1]})
        edge['Queries'] = [source[0]]
        edge['Plugs']['Generic'][0]['Node Index'] = source[0]
        return output(edge, 'True')

    def read_flag(name):
        flag = node(reader)
        flag['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        flag['Parameters']['Inputs']['String'][0]['Default Value'] = name
        return output(flag, 'Bool')

    def set_flag(name, condition):
        writer = node(set_bool)
        writer['Parameters']['Inputs']['String'][0]['Default Value'] = name
        logic.bind_bool(writer, 'IsDrive', condition)

    active = read_flag(ACTIVE)
    respawn = rising(active)
    navi_balloon.logic_request(graph, romfs, 'HammerStart', respawn)

    def remember(name, source):
        # Actor signals can disappear with their actor or between frames.
        # Retain each objective in the round's GameData until the next start.
        flag = OBJECTIVE_FLAGS[name]
        set_flag(flag, source)
        return read_flag(flag)

    def objective(template, binding):
        actor = node(template, instance=binding)
        logic.bind_bool(actor, 'Logic_Create', active)
        logic.bind_bool(actor, 'RespawnTrigger', respawn)
        return actor

    def defeated(key, needed):
        count = node(read_int)
        count['Parameters']['Inputs']['String'][0]['Default Value'] = defeat_flag(key)
        condition = node(compare)
        a, b = condition['Parameters']['Inputs']['Int']
        a['Node Index'] = count['Node Index']
        b['Default Value'] = needed - 1
        condition['Queries'] = [a['Node Index']]
        condition['Plugs']['Int'][0]['Node Index'] = a['Node Index']
        return output(condition, 'A_Bigger')

    targets = []
    for stack in range(STACKS):
        blocks = []
        for name in stack_names(stack):
            dead = output(objective(simple, name), 'Dead')
            blocks.append(remember(name, all_true((active, dead))))
        targets.append(all_true(blocks))
    for corner in range(CORNERS):
        slugs, fences, button = corner_names(corner)
        for slug in slugs:
            objective(simple, slug)
        unlocked = all_true((active, defeated(DEFEAT_KEYS[corner], SLUGS_PER_CORNER)))
        for fence in fences:
            logic.bind_bool(objective(simple, fence), 'Logic_Delete', unlocked)
        set_flag(FENCE_FLAGS[corner], rising(unlocked))
        switch_actor = objective(switch, button)
        logic.bind_bool(switch_actor, 'Active', unlocked)
        pressed = logic.bool_gate(graph, either, output(switch_actor, 'IsFirstOn'), output(switch_actor, 'OnState'))
        targets.append(remember(button, all_true((unlocked, pressed))))

    doors = []
    for name in DOORS:
        sensor = objective(area, name + 'Area')
        watcher = node(observe)
        watcher['Parameters']['Inputs']['Pointer'][0]['Node Index'] = sensor['Node Index']
        watcher['Queries'] = [sensor['Node Index']]
        door_actor = objective(door, name)
        logic.bind_bool(door_actor, 'IsAppearPerformance', output(watcher, 'IsHit'))
        doors.append(remember(name, all_true((active, output(door_actor, 'Dead')))))
    # Accept the native kill tally as well as the three separate actor signals.
    targets.append(logic.bool_gate(graph, either, all_true(doors), defeated(DEFEAT_KEYS[-1], len(DOORS))))

    signal = node(request, instance=REQUEST)
    # Hold the request until the results event starts and turns Active off.
    logic.bind_bool(signal, 'EventRequestTrigger', all_true((active, *targets)))
    binary = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Hammer challenge logic failed its round-trip check')
    (destination / Path(MODULE).name).write_bytes(binary)


def actor_packs(tables, resource, raw, api):
    from encounters import clone_pack

    safe_respawn = '?Component/ActorGameDataSetting/BancResetNoItemWarp.game__component__ActorGameDataSetting.bgyml'

    def edit(source, components, param, private, *, actor, key):
        components['ActorGameDataSetting'] = safe_respawn
        if source == SLUG:
            def confine(data):
                data['DefaultTerritory'].update(Radius=3.8, RadiusZ=3.8)

            nest = f'Component/NestParam/{source}.game__enemy__NestParam.bgyml'
            components['NestRef'] = '?' + param(nest, confine, donor=components['NestRef'][1:])

        if key:
            def count_defeat(data):
                name = defeat_flag(key)
                data.update(DefeatedNumActorName=api.fmt.work(api.fmt.actor_path(actor)),
                            DefeatedNumGameDataName='Work/GameData/Entity/DefeatedEnemyNum.gmdentity.json?' + name,
                            DefeatedNumGameDataHash=api.byml.U32(flags.name_hash(name)),
                            IsIncrementDefeatedNumOnDeath=True)

            def game_params(data):
                settings = data['Components']
                path = settings['EnemyCommonParam'][1:]
                settings['EnemyCommonParam'] = '?' + param(path, count_defeat)

            components['GameParameterTableRef'] = '?' + param(components['GameParameterTableRef'][1:], game_params)

    actors = [(source, PRIVATE[source], None) for source in (BRICK_BOTTOM, BRICK_TOP, SWITCH)]
    actors.extend((SLUG, actor, key) for actor, key in zip(SLUG_ACTORS, DEFEAT_KEYS[:-1], strict=True))
    actors.append((DOOR, PRIVATE[DOOR], DEFEAT_KEYS[-1]))
    return dict(clone_pack(source, resource, tables, raw, api, partial(edit, actor=actor, key=key), name=actor)
                for source, actor, key in actors)


def place_objectives(static, dynamic, config, width, front, back, fence_shape, door_model, raw, api):
    from farore_well import identity
    from lake_details import place

    stock = {a['Hash']: a for a in api.byml.loads(raw(FIRE_ROOM))['Actors']}
    for name, source in DONORS.items():
        if stock[source]['Gyaml'] != name:
            raise ValueError(f'Unexpected Fire Temple reference for {name}')
    used, srts = identity((static, dynamic))
    refs = []

    def actor(gyaml, binding, position, yaw=0., scale=(1., 1., 1.), **extra):
        place(static, gyaml, f'{PREFIX}/{binding}', position, [0., yaw, 0.], list(scale), used, srts, api)
        placement = static['Actors'][-1]
        placement.update(extra)
        refs.append({'Id': binding, 'Path': binding, 'Reference': placement['Hash']})
        return placement

    half = width / 2
    stacks = [(side * (half - config['stack_inset_m']), z, -side * math.pi / 2)
              for side in (-1, 1) for z in config['side_stacks_z']]
    stacks.extend((x, back - config['back_stack_inset_m'], math.pi) for x in config['back_stacks_x'])
    if len(stacks) != STACKS:
        raise ValueError('The hammer challenge needs eight stacks')
    placed_stacks = []
    for index, (x, z, yaw) in enumerate(stacks):
        placed_blocks = []
        for level, binding in enumerate(stack_names(index)):
            name = BRICK_TOP if level == BLOCKS_PER_STACK - 1 else BRICK_BOTTOM
            params = dict(stock[DONORS[name]]['Dynamic'])
            del params['DefaultDungeonRoomIndex']
            brick = actor(PRIVATE[name], binding, [x, 100.02 + 1.5 * level, z], yaw, Dynamic=params)
            if placed_blocks:
                brick['Links'] = [{'Dst': placed_blocks[-1], 'Gyaml': 'Reference',
                                   'Name': 'Reference', 'Src': brick['Hash']}]
            placed_blocks.append(brick['Hash'])
        placed_stacks.append([int(value) for value in placed_blocks])

    lo, hi = (fence_shape[key] for key in ('Min', 'Max'))
    size = config['corner_size_m']
    scale = [(size + .20) / (hi['X'] - lo['X']), config['fence_height_m'] / (hi['Y'] - lo['Y']), 1.]
    wall_y = 100. - lo['Y'] * scale[1] - .015
    mid_x = (lo['X'] + hi['X']) * scale[0] / 2
    placed_corners = []
    for index, (side, z, inward) in enumerate((side, z, inward) for z, inward in ((front, 1), (back, -1))
                                             for side in (-1, 1)):
        slugs, fences, button = corner_names(index)
        switch = actor(PRIVATE[SWITCH], button, [side * (half - size / 2), 100.02, z + inward * size / 2])
        walls = []
        for name, center, yaw in zip(fences, ([side * (half - size), wall_y, z + inward * size / 2],
                                               [side * (half - size / 2), wall_y, z + inward * size]),
                                     (math.pi / 2, 0.), strict=True):
            pos = api.local_offset(center, [0., yaw, 0.], [-mid_x, 0., 0.])
            presence = {'FlagName': FENCE_FLAGS[index], 'IsCheckLazy': False, 'IsNegation': True}
            walls.append(int(actor(FENCE, name, pos, yaw, scale, Presence=presence)['Hash']))
        enemies = []
        for name, (x, shift) in zip(slugs, config['slug_offsets'], strict=True):
            snail = actor(SLUG_ACTORS[index], name, [side * x, 100.03, z + inward * (size + shift)],
                          inward * .35, Dynamic={'Drop__DropTable': 'None'})
            enemies.append(int(snail['Hash']))
        placed_corners.append(dict(switch=int(switch['Hash']), fences=walls, slugs=enemies,
                                   defeats=defeat_flag(DEFEAT_KEYS[index]), fence_flag=FENCE_FLAGS[index]))

    mid_z = (front + back) / 2
    inset = config['tricky_door_inset_m']
    hinge = (door_model['ModelAabbMin']['X'] + door_model['ModelAabbMax']['X']) / 2
    doors = []
    for name, (x, z, yaw) in zip(DOORS, ((-half + inset, mid_z, math.pi / 2),
                                        (half - inset, mid_z, -math.pi / 2),
                                        (0., back - inset, math.pi)), strict=True):
        center = [x, 100.02, z]
        position = api.local_offset(center, [0., yaw, 0.], [-hinge, 0., 0.])
        fake = actor(PRIVATE[DOOR], name, position, yaw, Dynamic={'Drop__DropTable': 'None'})
        approach = api.local_offset(center, [0., yaw, 0.], [0., .55, 1.6])
        sensor = actor('Area', name + 'Area', approach, yaw, [2., 1.5, 1.55])
        doors.append(dict(door=int(fake['Hash']), sensor=int(sensor['Hash'])))

    signal = actor('EventRequestActor', REQUEST, [0., 100., (front + back) / 2],
                   Dynamic={'RequestEventName': talk.event_name(FINISH)})
    static['AiGroups'] = [{'Hash': api.windmill_elevator.fresh_id(PREFIX + '/Logic', used),
                           'Logic': logic.work_path(MODULE), 'References': refs}]
    return dict(objective_count=TARGETS, stacks=placed_stacks, corners=placed_corners, doors=doors,
                door_defeats=defeat_flag(DEFEAT_KEYS[-1]),
                door_collision='TwnObj_DoorWood_A_01__Collision',
                finish_request=int(signal['Hash']), logic=MODULE,
                donors={name: {'scene': FIRE_ROOM, 'hash': value} for name, value in DONORS.items()},
                fence_actor=FENCE, fence_shape=fence_shape)
