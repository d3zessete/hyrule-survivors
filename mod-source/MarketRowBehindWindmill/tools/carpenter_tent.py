"""Relocate two rescued carpenters and add a preface to the chief's Talk."""
from pathlib import Path

import carpenter_flags as flags
import character_talk as talk

TENT_LOGIC = 'Logic/GerudoValley_Adult_Prefab_98dc.logic.module.ainb'
RELOCATED = {
    'Npc_Hylia_014_Adult_86d8': 'GerudoFortress_Saved_Npc_Hylia_014_Adult',
    'Npc_Hylia_015_Adult_a091': 'GerudoFortress_Saved_Npc_Hylia_015_Adult',
}
CHIEF = 'Npc_Hylia_012_Adult'
CHIEF_TALK = CHIEF + '_C2_T'
INTRO = 'MarketRowWindmill_CarpenterChief'
LINE = ("One of my boys went to Kakariko.\n"
        "The other chose Lake Hylia.\n"
        "They're both waiting for you.")


def redirect_talk(rows, path):
    row = rows[CHIEF_TALK]
    if path == talk.SETTINGS:
        if (row['EntryPointName'], row['FlowchartFileName']) != ('Talk', f'Work/Event/EventFlow/{CHIEF}.evfc'):
            raise ValueError('Unexpected stock carpenter chief Talk entry')
        rows[CHIEF_TALK] = dict(row, FlowchartFileName=f'Work/Event/EventFlow/{INTRO}.evfc')
    else:
        rows[CHIEF_TALK] = dict(row, SubFlowList=sorted({*row['SubFlowList'], CHIEF}))


def configure_intro(chart):
    from evfl.event import Event, SubFlowEvent
    from evfl.util import make_index

    card, = chart.events
    original = Event()
    original.name = 'OriginalTalk'
    original.data = SubFlowEvent()
    original.data.res_flowchart_name = CHIEF
    original.data.entry_point_name = 'Talk'
    card.data.nxt = make_index(original)
    chart.events.append(original)
    talk.select_talk_by_flag(chart, flags.GERUDO_PASS, card, original)


def compile_assets(romfs, destination):
    from ainb import AINB
    from forest_temple_warp import FLAG_GATE_DONOR, INVERT_BOOL_DONOR
    from fortress_visit import add_node, bind_bool, bool_gate

    graph = AINB.from_binary((romfs / TENT_LOGIC).read_bytes()).as_dict()
    stock_nodes = graph['Nodes'][:]
    nodes = AINB.from_binary((romfs / FLAG_GATE_DONOR).read_bytes()).as_dict()['Nodes']
    reader, both = nodes[1], nodes[2]
    if (reader['Name'], both['Name']) != ('HoldGameDataGetBoolSimple', 'OperateAND'):
        raise ValueError('Unexpected Gerudo Pass logic donor')
    pass_flag = add_node(graph, reader)
    params = pass_flag['Parameters']['Inputs']
    params['String'][0]['Default Value'] = flags.GERUDO_PASS
    params['Int'][0]['Default Value'] = -1
    has_pass = pass_flag['Node Index'], 0

    hint = AINB.from_binary((romfs / INVERT_BOOL_DONOR).read_bytes()).as_dict()['Nodes']
    invert, = [node for node in hint if node['Name'] == 'OperateInvertBool']
    negated = add_node(graph, invert)
    bind_bool(negated, 'Bool', has_pass)
    no_pass = negated['Node Index'], 0
    affected = set()
    for node in stock_nodes:
        if node['Name'] != 'ActorLogicNpc':
            continue
        binding, = [p['Default Value'] for p in node['Properties']['String'] if p['Name'] == 'InstanceName']
        if binding not in RELOCATED:
            continue
        slots = {slot['Name']: slot for slot in node['Parameters']['Inputs']['Bool']}
        source = slots['Logic_Create']['Node Index']
        reader = graph['Nodes'][source]
        if (reader['Name'], reader['Parameters']['Inputs']['String'][0]['Default Value']) != (
                'HoldGameDataGetBoolSimple', RELOCATED[binding]):
            raise ValueError(f'Unexpected stock rescue logic for {binding}')
        bind_bool(node, 'Logic_Create', bool_gate(graph, both, (source, 0), no_pass))
        bind_bool(node, 'Logic_Delete', has_pass)
        affected.add(binding)
    if affected != RELOCATED.keys():
        raise ValueError('The tent must relocate both rescued carpenters')
    binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
    if AINB.from_binary(binary).as_dict() != graph:
        raise ValueError('Carpenter tent logic failed its round-trip check')
    (destination / Path(TENT_LOGIC).name).write_bytes(binary)
    intro = talk.flowchart(INTRO, talk.message_file(INTRO), ('Relocated',), configure=configure_intro)
    (destination / Path(talk.flow_path(INTRO)).name).write_bytes(intro)
