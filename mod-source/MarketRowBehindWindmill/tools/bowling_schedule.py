"""Publish the adult bowling host's daily presence in both village maps."""
from math import pi
from pathlib import Path

import character_patrol as patrol
import character_talk as talk
import fortress_visit as logic


MODULE = 'Logic/MarketRowWindmill_BowlingSchedule.logic.module.ainb'
OPERATOR = talk.PREFIX + patrol.ADULT_OPERATOR
RETURNING = OPERATOR + 'Morning'


def compile_asset(romfs, destination):
    from ainb import AINB
    from pond_round import FERRY_GRAPH, SIMPLE_DONOR
    from pond_zora import INVERT_DONOR, TIME_DONOR

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(TIME_DONOR)
    clock, time_window = (graph['Nodes'][i] for i in (1, 4))
    _, reader, both, simple, _ = read(SIMPLE_DONOR)['Nodes']
    gates = read(INVERT_DONOR)['Nodes']
    either, inverse = gates[2], gates[4]
    pulse = read(FERRY_GRAPH)['Nodes'][38]
    reset = read('Logic/AFKProtectionArea_Prefab_9e14.logic.module.ainb')['Nodes'][9]
    templates = clock, time_window, reader, both, simple, either, inverse, pulse, reset
    if [n['Name'] for n in templates] != ['HoldWmGetDateTime', 'OperateIsInTimeRange', 'HoldGameDataGetBoolSimple',
                                         'OperateAND', 'ActorLogicSimpleActor', 'OperateOR', 'OperateANDFixInputTrue',
                                         'OperateANDPulse', 'TriggerGameDataSetBoolFalse']:
        raise ValueError('Unexpected bowling schedule logic templates')
    graph.update(Filename=Path(MODULE).stem, Nodes=[], Modules=[], Blackboard={'F32': []})
    time = logic.add_node(graph, clock)['Node Index']

    def hours(start, end):
        node = logic.add_node(graph, time_window)
        limits = {'HourA': start, 'MinA': 0, 'HourC': end - 1, 'MinC': 59}
        for p in node['Parameters']['Inputs']['Int']:
            if p['Node Index'] >= 0:
                p['Node Index'] = time
            else:
                p['Default Value'] = limits[p['Name']]
        node['Queries'] = [time, time]
        for plug in node['Plugs']['Int']:
            plug['Node Index'] = time
        return node['Node Index'], 0

    def unary(template, value):
        node = logic.add_node(graph, template)
        logic.bind_bool(node, 'BoolMulti', value)
        return node['Node Index']

    def combine(template, a, b):
        source = logic.bool_gate(graph, template, a, b)
        graph['Nodes'][source[0]]['Parameters']['Outputs']['Bool'][source[1]]['Is Output'] = True
        return source

    opened = hours(10, 20)
    clear = logic.add_node(graph, reset)
    clear['Parameters']['Inputs']['String'][0]['Default Value'] = patrol.OPERATOR_HOME_FLAG
    logic.bind_bool(clear, 'IsDrive', opened)
    home = logic.add_node(graph, reader)
    home['Parameters']['Inputs']['String'][0]['Default Value'] = patrol.OPERATOR_HOME_FLAG
    finishing = combine(both, hours(20, 21), (unary(inverse, (home['Node Index'], 0)), 0))
    visible = combine(either, hours(11, 20), finishing)
    for name, active in ((OPERATOR, visible), (RETURNING, hours(10, 11))):
        off, reappear = (unary(n, active) for n in (inverse, pulse))
        node = logic.add_node(graph, simple)
        node['Properties']['String'][0]['Default Value'] = name
        node.update(Queries=[], Plugs={})
        for slot in node['Parameters']['Inputs']['Bool']:
            slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default', 'Is Output']})
        logic.bind_bool(node, 'Logic_Create', active)
        logic.bind_bool(node, 'Logic_Delete', (off, 0))
        logic.bind_bool(node, 'RespawnTrigger', (reappear, 1))

    packed = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(packed).as_dict()['Nodes'] != graph['Nodes']:
        raise ValueError('The bowling schedule failed its round-trip check')
    (destination / Path(MODULE).name).write_bytes(packed)


def place(static, dynamic, variant, route, used, srts, api):
    from lake_details import place as place_actor

    day, = [a for a in dynamic['Actors'] if a['Gyaml'] == OPERATOR]
    dynamic['Actors'].remove(day)
    static['Actors'].append(day)
    morning = place_actor(static, OPERATOR, f'{variant}/{RETURNING}', route['home_route'][-1],
                          [0., pi, 0.], [1.] * 3, used, srts, api)
    group = {'Hash': api.windmill_elevator.fresh_id(f'{variant}/{MODULE}', used),
             'Logic': logic.work_path(MODULE), 'References': [
                 {'Id': name, 'Path': name, 'Reference': actor['Hash']}
                 for name, actor in ((OPERATOR, day), (RETURNING, static['Actors'][-1]))]}
    static['AiGroups'].append(group)
    static['AiGroups'].sort(key=lambda a: a['Hash'])
    return {'day_hash': int(day['Hash']), 'morning': morning, 'group_hash': int(group['Hash'])}
