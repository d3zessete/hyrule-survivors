"""Stage Bubble waves along the Shadow Temple ferry rail."""
from pathlib import Path

import character_talk as talk
import ferry_witches as witches
import fortress_visit as logic
import volvagia

FIRST_WAVE_SECONDS = 12.
INTERVAL_SECONDS = 7.
COLORS = ('Red', 'Blue')
SIDES = (('Port', -1.), ('Starboard', 1.))
BLUE_LANES = (('Port', -1.5), ('InnerPort', -.5), ('InnerStarboard', .5), ('Starboard', 1.5))
LOGIC_DONOR = 'Logic/FireTemple_Level_Room_16_Bubbles_00_8acf.logic.module.ainb'
SHAPE = 'Enemy_Bubble_cct_Standing'
STOCK_RED = 'Enemy_Bubble_Red'
RED = 'MarketRowWindmill_FerryBubbleRed'
LAND_BATTLE = 12
RED_BRAIN = 'AI/Enemy_BubbleBase.brain.root.ainb'
RED_SEQUENCE = f'AI/{STOCK_RED}_LandBattle.actionseq.root.ainb'
RED_CONTAINER = f'Game/BSA/ActionSeqContainer/{STOCK_RED}_LandBattle.game__bsa__ActionSeqContainer.bgyml'


def add_red_pack(files, raw, resource, tables, api, jump_speed):
    from encounters import clone_pack

    def edit(source, components, param, private):
        def asset(path, *, donor=None):
            name = Path(path.replace(source, RED)).name
            return private(path, lambda _: (talk.ASSETS / name).read_bytes(), donor=donor)

        def configure_bsa(settings):
            brain = asset(f'AI/{source}.brain.root.ainb', donor='AI/Bubble.brain.wander.module.ainb')
            settings['BrainAinPath'] = 'Work/AI/Root/Enemy/' + Path(brain).stem + '.ain'
            scheduler = settings['SchedulerParamPath'].removeprefix('Work/').replace('.gyml', '.bgyml')
            settings['SchedulerParamPath'] = api.fmt.work(param(scheduler, configure_scheduler))

        def configure_scheduler(settings):
            native = api.fmt.work(RED_CONTAINER)
            battle, = [verb for verb in settings['BrainVerbs'] if verb['ActionSeqContainer'] == native]
            battle['ActionSeqContainer'] = api.fmt.work(param(RED_CONTAINER, configure_sequence))

        def configure_sequence(settings):
            sequence, = settings['ActionSeqs']
            sequence['AinPath'] = 'Work/AI/Root/' + Path(asset(RED_SEQUENCE)).stem + '.ain'

        def movement(settings):
            settings['AttackTransSpeed'] = float(jump_speed)

        def game_parameters(settings):
            values = settings['Components']
            values['BubbleBaseParam'] = '?' + param(values['BubbleBaseParam'].lstrip('?'), movement)

        components['BSARef'] = '?' + param(components['BSARef'].lstrip('?'), configure_bsa)
        components['GameParameterTableRef'] = '?' + param(components['GameParameterTableRef'].lstrip('?'),
                                                         game_parameters)

    path, data = clone_pack(STOCK_RED, resource, tables, raw, api, edit, name=RED)
    files[path] = data


def red_graphs(load_red, load_global, rail_start, deck_offset, load_x, make_vector, add_vector):
    brain = load_global(RED_BRAIN)
    brain['Filename'] = RED + '.brain.root'
    nodes = brain['Nodes']
    enter, request_battle, update = (nodes[index] for index in (0, 13, 23))
    if request_battle['Name'] != 'OneShotBSABrainVerbSetter' or enter['Plugs']['Child'][0]['Node Index'] != 12:
        raise ValueError('Unexpected Red Bubble brain')
    request_battle['Properties']['Int'][0]['Default Value'] = LAND_BATTLE
    enter['Plugs']['Child'][0]['Node Index'] = request_battle['Node Index']
    # The native LandBattle updater expects a perceived enemy. The ferry
    # attack has its own destination and only runs once during the wave.
    update['Plugs']['Child'] = [edge for edge in update['Plugs']['Child'] if edge['Node Index'] != 27]

    native = load_red(RED_SEQUENCE)['Nodes']
    utility = load_global('AI/Enemy_BubbleBase.utility.root.ainb')
    wander = load_red('AI/Bubble.brain.wander.module.ainb')['Nodes']
    path = f'AI/{RED}_LandBattle.actionseq.root.ainb'
    seq = talk.graph(path, 'Root')
    root = talk.node(path, 0, 'Element_Sequential', props=talk.sequence(False))
    seq['Nodes'] = [root]
    add, bind = witches.add_query_node, witches.bind_query
    hull = witches.hull_position(seq, rail_start, load_x, make_vector)
    target = witches.offset_position(seq, hull, deck_offset, add_vector)
    # These are the stock Red Bubble's rise and rush, with the ferry deck
    # supplied as their destination. The stock utility supplies the flame.
    rise = add(seq, native[4], 'ExecuteBSAInvokeActionVerbWithArgs')
    rush = add(seq, native[1], 'ExecuteBSAInvokeActionVerbWithArgs')
    bind(rise, 'TargetPos', target)
    bind(rush, 'TargetPos', target)
    hide = add(seq, utility['Nodes'][5], 'EnemyCommon.OneShotAppearOrDisappear.module')
    seq['Modules'] = [module for module in utility['Modules'] if module['Path'] == hide['Name'] + '.ainb']
    done = add(seq, wander[25], 'ExecuteGenericSetResultBusy')
    volvagia.children(root, *(step['Node Index'] for step in (rise, rush, hide, done)))
    return brain, seq


def route_waves(start_x, end_x, speed):
    if end_x >= start_x or speed <= 0.:
        raise ValueError('Expected the Shadow Temple ferry to sail toward decreasing X')
    distance = FIRST_WAVE_SECONDS * speed
    stride = INTERVAL_SECONDS * speed
    waves = []
    while distance < start_x - end_x:
        index = len(waves)
        waves.append({'index': index, 'color': COLORS[index % len(COLORS)],
                      'flag': f'HousingEncounter_FerryBubbleWave{index + 1:02d}',
                      'start_x': start_x - distance, 'end_x': start_x - distance - stride})
        distance += stride
    return waves


def launches(wave):
    if wave['color'] == 'Red':
        lanes, rows = SIDES, ('', '_Aft')
    else:
        lanes, rows = BLUE_LANES, ('',)
    for row, suffix in enumerate(rows):
        for lane, direction in lanes:
            yield f'{wave["flag"]}_{lane}{suffix}', row, direction


def compile_cadence(graph, sailing, x_position, waves, selector, compare, less, conjunction, store):
    """Publish the current wave from the ship's actual position."""
    add = witches.add_query_node
    nodes = graph['Nodes']

    def group(kind, children, props):
        node = talk.node(graph['Filename'], len(nodes), kind, props=props,
                         children=tuple(child['Node Index'] for child in children))
        nodes.append(node)
        return node

    def write(flag, state=None):
        node = add(graph, store, 'OneShotSetNonStructGameDataBool')
        volvagia.replace_input(node, 'GameDataFullName', value=flag)
        volvagia.replace_input(node, 'Value', value=False)
        if state is not None:
            node['Properties']['Bool'][0]['Default Value'] = True
            witches.bind_query(node, 'Value', state)
        return node

    active, inactive = [], []
    for wave in waves:
        passed = add(graph, compare, 'QueryMathLessOrEqualF32')
        witches.bind_query(passed, 'F32', x_position)
        volvagia.replace_input(passed, 'F32Base', value=witches.f32(wave['start_x']))
        before_next = add(graph, less, 'QueryMathLessF32')
        volvagia.replace_input(before_next, 'F32', value=witches.f32(wave['end_x']))
        witches.bind_query(before_next, 'F32Base', x_position)
        window = add(graph, conjunction, 'QueryLogicalConjunction')
        witches.bind_query(window, 'ValueA', passed)
        witches.bind_query(window, 'ValueB', before_next)
        active.append(write(wave['flag'], window))
        inactive.append(write(wave['flag']))

    run = group('Element_Simultaneous', active,
                {'Int': [talk.prop('EndPolicy', 0), talk.prop('ResultPolicy', 0)]})
    reset = group('Element_Sequential', inactive, talk.sequence(False))
    gate = add(graph, selector, '')
    witches.bind_query(gate, 'Input', sailing)
    gate['Plugs']['Child'] = [{'Name': name, 'Node Index': child['Node Index']}
                             for name, child in (('True', run), ('False', reset))]
    nodes[0]['Plugs']['Child'].append({'Name': '', 'Node Index': gate['Node Index']})


def bind_room(graph, both, sailing, waves, bubble, rising):
    nodes = graph['Nodes']
    for wave in waves:
        state = logic.add_node(graph, nodes[11])
        state['Parameters']['Inputs']['String'][0]['Default Value'] = wave['flag']
        window = logic.bool_gate(graph, both, sailing, (state['Node Index'], 0))
        nodes[window[0]]['Parameters']['Outputs']['Bool'][0]['Is Output'] = True
        respawn = rising(window)
        for name, _, _ in launches(wave):
            actor = logic.add_node(graph, bubble)
            actor['Properties']['String'][0]['Default Value'] = name
            actor.update(Queries=[], Plugs={})
            volvagia.replace_input(actor, 'IsDisableBattleEntry', value=False)
            logic.bind_bool(actor, 'Logic_Create', window)
            logic.bind_bool(actor, 'Logic_Delete', (window[0], 0))
            logic.bind_bool(actor, 'RespawnTrigger', respawn)
