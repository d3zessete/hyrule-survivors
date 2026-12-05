"""Stage the adult Kakariko and Lake Hylia projects on map entry."""
import copy
from pathlib import Path
import uuid

import carpenter_flags as flags
import character_talk as talk

ON_LOAD = 'Sequence/OnLoadBancParam.module.ainb'
AUTOSAVE_BLOCKED = 'Housing_CustomMapAutoSaveBlocked'
CURRENT_BANC = 'Sequence_CurrentBanc'
LIGHT_SCENE = 'System/GameGraphics/LocationalLightScenePlacement/{}.game__gfx__LocationalLightScenePlacement.bgyml'
STOCK_LIGHTS = LIGHT_SCENE.format('KakarikoVillage_Adult')
LIGHT_SCENES = {state: LIGHT_SCENE.format(f'{talk.PREFIX}Blueprint{state}') for state in ('A', 'B', 'AB')}
LAKE_LIGHT_SCENES = {state: LIGHT_SCENE.format(f'LakeHyliaHousing_Blueprint{state}') for state in ('C', 'D', 'CD')}
UNBUILT_SCENES = {'kakariko': LIGHT_SCENE.format(f'{talk.PREFIX}Unbuilt'),
                  'lake': LIGHT_SCENE.format('HyruleField_Adult')}
BUILT_SCENES = {'kakariko': LIGHT_SCENES, 'lake': LAKE_LIGHT_SCENES}
PLACEMENT_FLAGS = {**flags.LOADED, 'A': flags.ELEVATOR_VISIBLE, 'C': flags.LAB_VISIBLE, 'Shared': flags.LANDING_VISIBLE}


def layout(parts, lift, steps, closure, experiments, torches, housing_props):
    """Keep the boarding route and houses independent on their shared decks."""
    houses = {'Doorstep', 'HouseAlleyFloor', 'BalconyLadder', 'Character'}
    shared = {'Terrace', 'PlazaFoundation', 'HouseDeckUnderside', 'UpperDeckFoundation', 'IntermediateFoundation',
              'Table'}
    names = {part['target_actor']: 'B' for part in parts if part['enabled']}
    names[lift['actor']] = 'A'
    if torches.get('enabled'):
        names[torches['actor']] = 'A'
    placements = {p['hash']: 'Shared' for p in steps['placements']}
    placements.update({p['hash']: 'B' for p in (*closure['placements'], *housing_props)})
    for p in experiments['placements']:
        role = p['role']
        placements[p['hash']] = 'B' if role in houses else 'Shared' if role in shared else 'A'
    return names, placements


def presence(project, *, negated=False):
    return {'FlagName': PLACEMENT_FLAGS[project], 'IsCheckLazy': False, 'IsNegation': negated}


def light_sets(site, stock_path, combined, project_for, resource, raw, api, *, overhead_floor=0):
    """Keep stock emitters in every scene and select only completed project emitters."""
    original = raw(stock_path)
    stock = api.byml.loads(original)
    projects = {}
    for name, group in combined['GroupSetting'].items():
        originals = stock['GroupSetting'][name].get('PlacementSetting', {})
        for emitter in group.get('PlacementSetting', {}).keys() - originals.keys():
            projects[emitter] = project_for(emitter)
    base = UNBUILT_SCENES[site]
    output, report = {base: original}, {'unbuilt': {'path': base, 'added': 0}}
    overhead = max(resource.get(stock_path) - len(original) + 65536, overhead_floor)
    resource.need(base, len(original) + overhead)
    for state, path in BUILT_SCENES[site].items():
        scene = copy.deepcopy(combined)
        for group in scene['GroupSetting'].values():
            if 'PlacementSetting' in group:
                group['PlacementSetting'] = {name: item for name, item in group['PlacementSetting'].items()
                                             if name not in projects or projects[name] in state}
        output[path] = api.byml.dumps(scene)
        resource.need(path, len(output[path]) + overhead)
        report[state] = {'path': path, 'added': sum(project in state for project in projects.values())}
    return output, report


def on_load_graph(source, *, arrival_rooms=(), drain_repair=False, hall_light=None, no_autosave=(),
                  reset_flags=()):
    """Select project lighting and initialize the private dungeon arrivals."""
    import ainb

    graph = ainb.AINB.from_binary(source).as_dict()
    nodes = graph['Nodes']
    before_presence, query, apply = (nodes[i] for i in (7, 78, 79))
    if (graph['Category'] != 'Sequence'
            or nodes[before_presence['Plugs']['Child'][0]['Node Index']]['Name'] != 'SeqExecuteInitializeActorPresenceJudge'
            or query['Parameters']['Inputs']['String'][0]['Default Value'] != 'LocationalLightScenePlacement'
            or apply['Name'] != 'SeqExecuteApplyLocationalLightScenePlacement'
            or nodes[57]['Plugs']['Child'][2]['Node Index'] != apply['Node Index']):
        raise ValueError('Unexpected sequence for carpenter construction staging')

    def append(kind, name='', **kwargs):
        index = len(nodes)
        nodes.append(talk.node(ON_LOAD, index, kind, name, **kwargs))
        return index

    def sequence(*children):
        return append('Element_Sequential', children=children, props=talk.sequence(False))

    def clone(template):
        node = copy.deepcopy(nodes[template])
        index = len(nodes)
        node['Node Index'] = index
        node['GUID'] = str(uuid.uuid5(uuid.NAMESPACE_URL, f'{ON_LOAD}/Blueprint/{index}'))
        nodes.append(node)
        return node

    def read_flag(name):
        node = clone(101)
        node['Parameters']['Inputs']['String'][0]['Default Value'] = name
        return node['Node Index']

    def write_flag(name, value):
        node = clone(62)
        node['Parameters']['Inputs']['String'][0]['Default Value'] = name
        node['Parameters']['Inputs']['Bool'][0]['Default Value'] = value
        return node['Node Index']

    def by_bool(source, on, off):
        node = clone(81)
        node['Queries'] = [source]
        node['Parameters']['Inputs']['Bool'][0]['Node Index'] = source
        node['Plugs']['Generic'][0]['Node Index'] = source
        node['Plugs']['Child'][0]['Node Index'] = on
        node['Plugs']['Child'][1]['Node Index'] = off
        return node['Node Index']

    def by_flag(flag, on, off):
        return by_bool(read_flag(flag), on, off)

    for flag in reset_flags:
        before_presence['Plugs']['Child'].insert(0, {'Node Index': write_flag(flag, False), 'Name': ''})

    def by_string(source, routes, otherwise):
        node = clone(34)
        node['Queries'] = [source]
        node['Parameters']['Inputs']['String'][0]['Node Index'] = source
        node['Plugs']['String'][0]['Node Index'] = source
        node['Plugs']['Child'] = [{'Node Index': target, 'Name': '', 'Condition': key}
                                  for key, target in routes.items()]
        node['Plugs']['Child'].append({'Node Index': otherwise, 'Name': '', 'Is Default': True})
        return node['Node Index']

    # This runs after the destination BancParam is loaded and before its
    # actor Presence judge initializes. It also runs when loading a save here.
    no_change = append('UserDefined', 'SeqOneShotEnd', props=nodes[82]['Properties'])
    activation, lights = {}, {}
    for site, (first, second) in flags.SITES.items():
        ready = []
        for letter in (first, second):
            pending = flags.AWAIT_RELOAD[letter]
            commit = [write_flag(flags.LOADED[letter], True)]
            if site == 'kakariko':
                commit.append(write_flag(flags.SHARED_LANDING, True))
            commit.append(write_flag(pending, False))
            ready.append(by_flag(pending, sequence(*commit), no_change))
        if drain_repair and site == 'kakariko':
            restore = sequence(write_flag(flags.DRAIN_FLOWING, True), write_flag(flags.DRAIN_PENDING, False))
            ready.append(by_flag(flags.DRAIN_PENDING, restore, no_change))
        activation[site] = sequence(*ready)

        # Before any project loads, the unbuilt base still uses the native
        # loader and the destination-param binding, just like unaffected maps.
        a, b, both = [append('UserDefined', apply['Name'], inputs={
            'String': [talk.input_value('LocationalLightScenePlacement', work(path))]
        }) for path in BUILT_SCENES[site].values()]
        after_first = by_flag(flags.LOADED[second], both, a)
        without_first = by_flag(flags.LOADED[second], b, apply['Node Index'])
        toggle = 'Elevator' if site == 'kakariko' else 'Lab'
        after_first = by_flag(flags.HIDE_PROJECT[toggle], without_first, after_first)
        lights[site] = by_flag(flags.LOADED[first], after_first, without_first)
    selector = by_string(query['Node Index'], {work(UNBUILT_SCENES[site]): target
                                              for site, target in activation.items()}, no_change)
    before_presence['Plugs']['Child'].insert(0, {'Node Index': selector, 'Name': ''})
    nodes[57]['Plugs']['Child'][2]['Node Index'] = by_string(
        query['Node Index'], {work(UNBUILT_SCENES[site]): target for site, target in lights.items()}, apply['Node Index'])

    if no_autosave:
        current = append('UserDefined', 'SeqQueryGetNonStructGameDataString64', inputs={
            'Bool': [dict(talk.input_value('IsDirect', False), Flags=['Uses Default', 'Is Output'])],
            'Int': [talk.input_value('GameDataIndex', -1)],
            'String': [talk.input_value('GameDataFullName', CURRENT_BANC)],
        }, outputs={'String': [{'Name': 'Value', 'Is Output': True}]},
                         props={'Bool': [talk.prop('OutputOnlyOnEnter', False)]})
        nodes[current]['Flags'].append('Is Query')

        def set_autosave(valid):
            return append('UserDefined', 'SeqOneShotSetValidAutoSave',
                          inputs={'Bool': [talk.input_value('IsValid', valid)]},
                          props={'Bool': [talk.prop('ExecuteEveryFrame', False)]})

        block = sequence(set_autosave(False), write_flag(AUTOSAVE_BLOCKED, True))
        restore = by_flag(AUTOSAVE_BLOCKED,
                          sequence(set_autosave(True), write_flag(AUTOSAVE_BLOCKED, False)), no_change)
        save_policy = by_string(current, dict.fromkeys(no_autosave, block), restore)
        # LoadBancParam has recorded the destination. Set the policy before
        # the actors appear and before AfterChangeBanc can request a save.
        before_presence['Plugs']['Child'].insert(0, {'Node Index': save_policy, 'Name': ''})

    if hall_light:
        import hall_clock

        shift = hall_clock.append_shift(append, nodes, by_bool)
        flag = flags.HALL_CLOCK_SHIFTED
        entering = by_flag(flag, no_change, sequence(shift, write_flag(flag, True)))
        leaving = by_flag(flag, sequence(shift, write_flag(flag, False)), no_change)
        switch = by_string(query['Node Index'], {work(hall_light): entering}, leaving)
        # Run once after WorldMgr has adopted the destination's palette and saved clock.
        world_init = nodes[68]['Plugs']['Child']
        if nodes[world_init[1]['Node Index']]['Name'] != 'SeqOneShotInitializeWorldMgr':
            raise ValueError('Unexpected world initialization for the hall clock')
        world_init.insert(2, {'Node Index': switch, 'Name': ''})

    if not arrival_rooms:
        return graph
    room_setup, start_name = nodes[70], nodes[129]
    if (room_setup['Name'] != 'SeqOneShotSetFieldID'
            or start_name['Properties']['String'][0]['Default Value'] != 'OverrideTraverseStartPosName'):
        raise ValueError('Unexpected dungeon arrival setup')
    room_routes = {}
    for name, room_id in arrival_rooms:
        node = clone(room_setup['Node Index'])
        parameter = node['Parameters']['Inputs']['Int'][0]
        node['Queries'].remove(parameter['Node Index'])
        del node['Plugs']['Int']
        parameter.update({'Node Index': -1, 'Default Value': room_id, 'Flags': ['Uses Default']})
        room_routes[name] = node['Node Index']
    room_selector = by_string(start_name['Node Index'], room_routes, room_setup['Node Index'])
    step, = [step for step in before_presence['Plugs']['Child'] if step['Node Index'] == room_setup['Node Index']]
    step['Node Index'] = room_selector
    return graph


def work(path):
    return 'Work/' + path.removesuffix('.bgyml') + '.gyml'


def compile_asset(romfs, destination, *, asset_name=Path(ON_LOAD).name, arrival_rooms=(), drain_repair=False,
                  hall_light=None, no_autosave=(), reset_flags=()):
    import ainb

    graph = on_load_graph((romfs / ON_LOAD).read_bytes(), arrival_rooms=arrival_rooms, drain_repair=drain_repair,
                          hall_light=hall_light, no_autosave=no_autosave, reset_flags=reset_flags)
    # AINB 0x408 reserves a 0x38-byte blackboard header even when empty.
    # An explicit empty F32 group makes the writer emit that full header.
    serializable = dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})
    binary = ainb.AINB.from_dict(serializable).to_binary()
    decoded = ainb.AINB.from_binary(binary).as_dict()
    if decoded != graph:
        raise ValueError('The construction map entry sequence failed its round-trip check')
    (destination / asset_name).write_bytes(binary)
