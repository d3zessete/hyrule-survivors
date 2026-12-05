"""Route gameplay exits from the Temple through the adult mansion garden."""
from pathlib import Path

import carpenter_construction as construction
import character_talk as talk
import community_hall as hall
import mansion_garden as garden
import waystone_travel as travel


ON_MAIN = 'Sequence/ChangeBancOnMain.module.ainb'
ON_EVENT = 'Sequence/ChangeBancOnEvent.module.ainb'


def compile_assets(romfs, destination):
    from ainb import AINB
    from fortress_visit import add_node
    import light_temple

    def stock(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    native = stock(ON_EVENT)['Nodes']
    loader = stock(construction.ON_LOAD)['Nodes']
    areas = (*light_temple.AREAS, light_temple.realm.AREA)
    finale = garden.finale
    for path, owner_index, change_index in ((ON_MAIN, 6, 1), (ON_EVENT, 0, 2)):
        graph = stock(path)
        nodes = graph['Nodes']
        owner = nodes[owner_index]
        children = owner['Plugs']['Child']
        if children[0]['Node Index'] != change_index or nodes[change_index]['Name'] != 'ChangeBanc.module':
            raise ValueError(f'Unexpected scene change sequence in {path}')

        def string(template, name, value=None):
            node = add_node(graph, native[template])
            inputs = {p['Name']: p for p in node['Parameters']['Inputs']['String']}
            inputs['GameDataFullName']['Default Value'] = name
            if value is not None:
                inputs['Value']['Default Value'] = value
            return node['Node Index']

        def select(source, cases, default):
            node = add_node(graph, loader[34])
            if node['Node Type'] != 'Element_StringSelector':
                raise ValueError('Unexpected stock scene string selector')
            node['Queries'] = [source]
            node['Parameters']['Inputs']['String'][0]['Node Index'] = source
            node['Plugs']['String'][0]['Node Index'] = source
            node['Plugs']['Child'] = [
                *({'Node Index': branch, 'Name': '', 'Condition': key} for key, branch in cases.items()),
                {'Node Index': default, 'Name': '', 'Is Default': True},
            ]
            return node['Node Index']

        stop = add_node(graph, loader[82])['Node Index']
        writes = [
            string(8, 'Sequence_ReservedNextBanc', garden.AREA),
            string(17, 'Sequence_ReservedNextStartPosName', garden.ARRIVAL),
            string(15, 'Sequence_ReservedBootEventName', talk.event_name(garden.WARP_RETURN)),
            add_node(graph, native[13])['Node Index'],  # clear the old event starter
            add_node(graph, native[16])['Node Index'],  # clear the old dungeon room
            add_node(graph, native[18])['Node Index'],  # clear same-scene warp state
            add_node(graph, native[9])['Node Index'],   # clear the old destination coordinates
        ]
        rotation = add_node(graph, native[9])
        rotation['Parameters']['Inputs']['String'][0]['Default Value'] = 'Sequence_ReservedNextCancelSleepRot'
        adult = add_node(graph, native[18])
        adult['Parameters']['Inputs']['String'][0]['Default Value'] = travel.ERA
        redirect = talk.node(path, len(nodes), 'Element_Sequential',
                             children=(*writes, rotation['Node Index'], adult['Node Index']),
                             props=talk.sequence(False))
        nodes.append(redirect)
        boot = select(string(1, 'Sequence_ReservedBootEventName'),
                      dict.fromkeys(map(talk.event_name, (garden.RETURN_EVENT, hall.ARRIVE_EVENT)), stop),
                      redirect['Node Index'])
        escape_boot = select(string(1, 'Sequence_ReservedBootEventName'),
                             {talk.event_name(finale.ARRIVE): stop}, redirect['Node Index'])
        destination_id = string(1, 'Sequence_ReservedNextBanc')
        destination_gate = select(destination_id, dict.fromkeys((*areas, ''), stop) |
                                  {garden.AREA: boot, garden.epilogue.AREA: boot, finale.AREA: escape_boot},
                                  redirect['Node Index'])
        kakariko_boot = select(string(1, 'Sequence_ReservedBootEventName'),
                               {talk.event_name(garden.RETURN_EVENT): stop}, redirect['Node Index'])
        garden_exit = select(destination_id, {'': stop, garden.AREA: boot, garden.epilogue.AREA: boot} |
                             dict.fromkeys(garden.RETURN_AREAS, kakariko_boot), redirect['Node Index'])
        source_gate = select(string(1, construction.CURRENT_BANC),
                             dict.fromkeys(areas, destination_gate) | {finale.AREA: garden_exit}, stop)
        # Replace only the pending destination of an ordinary gameplay exit.
        # The native transition still owns loading, fade, and resident actors.
        children.insert(0, {'Node Index': source_gate, 'Name': ''})
        binary = AINB.from_dict(dict(graph, Blackboard=graph['Blackboard'] or {'F32': []})).to_binary()
        if AINB.from_binary(binary).as_dict() != graph:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)


def add_sequences(maps, resource, raw):
    for path in (ON_MAIN, ON_EVENT):
        binary = (talk.ASSETS / Path(path).name).read_bytes()
        maps[path] = binary
        resource.need(path, resource.get(path) + len(binary) - len(raw(path)))
