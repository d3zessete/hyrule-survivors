"""Shift Lake Hylia Hall's clock without losing the current minute."""
import copy
from pathlib import Path
import uuid

import character_talk as talk


ACTOR = 'EventWorldManagerController'
COMMAND = 'EventTrigger_LakeHyliaHallShiftTime'
PACK = f'Pack/Actor/{ACTOR}.pack.zs'
GRAPH = f'AI/{ACTOR}.event.root.ainb'
TEMPLATE = f'{ACTOR}_Hall.event.root.ainb'


def append_shift(append, nodes, select):
    def bind_ints(index, **sources):
        node = nodes[index]
        node['Plugs']['Int'] = [{'Node Index': source, 'Name': name} for name, source in sources.items()]
        node['Queries'] = list(dict.fromkeys(sources.values()))
        return index

    query_props = {'Bool': [talk.prop('OutputOnlyOnEnter', False)]}
    clock = append('UserDefined', 'QueryWorldGetCurrentTime', props=query_props,
                   outputs={'Int': [{'Name': name, 'Is Output': True} for name in ('Hour', 'Minute')]})
    before_noon = bind_ints(append(
        'UserDefined', 'QueryMathLessS32', props=query_props,
        inputs={'Int': [talk.input_value('S32', 0, clock), talk.input_value('S32Base', 12)]},
        outputs={'Bool': [{'Name': 'Bool', 'Is Output': True}]}), S32=clock)
    changes = []
    for offset in (-12, 12):
        hours = bind_ints(append(
            'UserDefined', 'QueryMathSubS32', props=query_props,
            inputs={'Int': [talk.input_value('InputA', 0, clock), talk.input_value('InputB', offset)]},
            outputs={'Int': [{'Name': 'Result', 'Is Output': True}]}), InputA=clock)
        changes.append(bind_ints(append(
            'UserDefined', 'ExecuteWmSetTime',
            inputs={'Int': [talk.input_value('TimeHour', 0, hours), talk.input_value('TimeMin', 0, clock, 1)]}),
            TimeHour=hours, TimeMin=clock))
    return select(before_noon, *changes)


def compile_asset(romfs, destination):
    from ainb import AINB
    from build_row import zsmod, zstool

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    pack = zstool.Sarc(zsmod.unzs((romfs / PACK).read_bytes(), dictionaries)[0])
    graph = AINB.from_binary(pack.read(GRAPH)).as_dict()
    nodes = graph['Nodes']
    division, = [command for command in graph['Commands'] if command['Name'] == 'EventQueryTimeDivision']
    execution, = nodes[division['Root Node Index']]['Plugs']['Child']
    selector = nodes[execution['Node Index']]
    if selector['Node Type'] != 'Element_BoolSelector':
        raise ValueError('Unexpected world clock branch')

    def append(kind, name='', **kwargs):
        index = len(nodes)
        nodes.append(talk.node(GRAPH, index, kind, name, **kwargs))
        return index

    def select(query, yes, no):
        index = len(nodes)
        node = copy.deepcopy(selector)
        node.update({'Node Index': index, 'Queries': [query],
                     'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, COMMAND + '/HourBranch'))})
        node['Parameters']['Inputs']['Bool'][0]['Node Index'] = query
        node['Plugs']['Generic'][0]['Node Index'] = query
        for child, target in zip(node['Plugs']['Child'], (yes, no), strict=True):
            child['Node Index'] = target
        nodes.append(node)
        return index

    shift = append_shift(append, nodes, select)
    setter, = [command for command in graph['Commands'] if command['Name'] == 'EventTrigger_SetTime']
    root = len(nodes)
    node = copy.deepcopy(nodes[setter['Root Node Index']])
    node.update({'Node Index': root, 'GUID': str(uuid.uuid5(uuid.NAMESPACE_URL, COMMAND + '/Execute'))})
    node['Plugs']['Child'][0]['Node Index'] = shift
    nodes.append(node)
    graph['Commands'].append(dict(Name=COMMAND, GUID=str(uuid.uuid5(uuid.NAMESPACE_URL, COMMAND)),
                                  **{'Root Node Index': root}))
    binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
    if AINB.from_binary(binary).as_dict() != graph:
        raise ValueError('The hall clock event failed its round-trip check')
    (destination / TEMPLATE).write_bytes(binary)


def add_pack(maps, resource, raw, api):
    original = raw(PACK)
    pack = api.zstool.Sarc(original)
    files = {name: pack.read(name) for name in pack.names()}
    compiled = (talk.ASSETS / TEMPLATE).read_bytes()
    resource.need(GRAPH, max(resource.get(GRAPH), len(files[GRAPH])) + len(compiled) - len(files[GRAPH]) + 8192)
    files[GRAPH] = compiled
    maps[PACK] = api.zsmod.sarc_pack(files, like=original)
    resource.need(PACK, max(resource.get(PACK), len(original)) + len(maps[PACK]) - len(original) + 8192)
