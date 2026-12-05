"""Populate the Community Hall with guests and private conversations."""
import math
from pathlib import Path

import carpenter_flags
import character_talk as talk
import pedestal_quest


PREFIX = 'LakeHyliaHousing_HallGuest_'
PRESENCE = carpenter_flags.LOADED['D']


def pages(config):
    return {PREFIX + name: guest['speech_pages'] for group in config['groups'].values()
            for name, guest in group['guests'].items()}


def compile_assets(config, destination):
    for group in config['groups'].values():
        for name, guest in group['guests'].items():
            actor = PREFIX + name
            cards = guest['speech_pages']
            if not 1 <= len(cards) <= 2:
                raise ValueError(f'Expected one or two dialogue cards for {actor}')
            interaction = talk.interaction_graph(actor, actor, command=guest['pose'])
            talk.compile_assets(actor, destination, talk.message_file(actor), tuple(talk.pages_table(cards)),
                                interaction=interaction)


def add(config, dynamic, floors, surfaces, used, srts, maps, shared, resource, raw, scene_path, api):
    from lake_details import place
    from lake_talk import make_speaker

    byml, fmt = api.byml, api.fmt
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    donors = {}
    for kind, donor in config['donors'].items():
        path = scene_path(donor['scene'], 'Static')
        if not any(a['Hash'] == donor['hash'] and a['Gyaml'] == donor['actor']
                   for a in byml.loads(raw(path))['Actors']):
            raise ValueError(f'Unexpected hall guest donor {kind} in {path}')
        donors[kind] = dict(donor, path=path)

    placements = []
    for name, group in config['groups'].items():
        focus_x, focus_z = surfaces[name]['center_xz']
        floor = floors[group['level']]
        for role, guest in group['guests'].items():
            actor = PREFIX + role
            donor = donors[guest['donor']]
            shape = guest.get('shape', donor['shape'])
            pose = guest['pose']
            compiled = {path: (talk.ASSETS / Path(path).name).read_bytes()
                        for path in (f'AI/{actor}.root.ainb', talk.flow_path(actor))}
            maps.update(make_speaker(actor, donor['actor'], shape, pose, compiled, tables, resource, raw, api,
                                     close_talk=name == 'Table'))
            x, z = guest['center_xz']
            yaw = math.atan2(focus_x - x, focus_z - z)
            placement = place(dynamic, actor, actor, [x, floor, z], [0., yaw, 0.], [1.] * 3, used, srts, api)
            dynamic['Actors'][-1]['Presence'] = pedestal_quest.presence(PRESENCE)
            placements.append(dict(placement, actor=actor, group=name, level=group['level'],
                                   source_actor=donor['actor'], species=donor['species'],
                                   source_scene=donor['path'], source_hash=donor['hash'],
                                   collision_shape=shape, pose=pose, event=talk.event_name(actor),
                                   message_file=talk.message_file(actor) + '.msbt', speech_pages=guest['speech_pages'],
                                   presence_flag=PRESENCE))
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data
    return placements
