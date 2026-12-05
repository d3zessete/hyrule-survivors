"""The floor medallions for moving between Temple of Light floors."""
from functools import partial
import math

import character_talk as talk
import fairy_waystone
import light_temple_echo as echo
import light_temple_puzzle as puzzle
import light_temple_realm as realm
import light_temple_sheik as sheik_intro
import light_temple_upgrades as upgrades
import pond_playarea as hall
import pond_round
import waystone_travel as travel


ARRIVE = 'LightTemple_TravelPotArrival'
SAVE_VERIFY = 'LightTemple_SaveVerify'
TEXT = {
    'en': ('Where would you like to go?', 'Leave the Temple', 'Previous Floor', 'Next Floor', 'Cancel',
           'Open both chests and speak to Sheik first.'),
    'de': ('Wohin möchtest du gehen?', 'Tempel verlassen', 'Vorherige Ebene', 'Nächste Ebene', 'Abbrechen',
           'Öffne zuerst beide Truhen und sprich mit Shiek.'),
    'fr': ('Où veux-tu aller ?', 'Quitter le temple', 'Étage précédent', 'Étage suivant', 'Annuler',
           'Ouvre les deux coffres et parle à Sheik.'),
    'es': ('¿Adónde quieres ir?', 'Salir del templo', 'Piso anterior', 'Piso siguiente', 'Cancelar',
           'Abre los dos cofres y habla primero con Sheik.'),
    'it': ('Dove vuoi andare?', 'Lascia il tempio', 'Piano precedente', 'Piano successivo', 'Annulla',
           'Apri entrambi i forzieri e parla prima con Sheik.'),
}


def messages(pots, language):
    prompt, leave, previous, next_floor, cancel, locked = TEXT.get(language, TEXT['en'])
    return {actor: {'Prompt': prompt, '0001': leave, '0003': next_floor, '0004': cancel,
                    **({'0002': previous} if index else {'WelcomePending': locked})}
            for index, actor in enumerate(pots)}


def route(event, name, area, start, *, boot='', restore_adult=False):
    from light_temple import set_flag

    arrival = pond_round.change_scene(event, name, area, start, boot=boot)
    if restore_adult:
        arrival = echo.clear(event, name, set_flag(event, name + 'RestoreAdultLink', travel.ERA, False, arrival))
    return arrival


def save_check(area):
    return area + '_SaveCheck'


def append_save_checks(graph, root, romfs, areas):
    from ainb import AINB
    from fortress_visit import add_node

    native = AINB.from_binary((romfs / 'Sequence/ChangeBancOnEvent.module.ainb').read_bytes()).as_dict()['Nodes']
    loader = AINB.from_binary((romfs / 'Sequence/OnLoadBancParam.module.ainb').read_bytes()).as_dict()['Nodes']
    if (native[1]['Name'], native[15]['Name'], loader[34]['Node Type']) != (
            'SeqQueryGetNonStructGameDataString64', 'SeqOneShotSetNonStructGameDataString64', 'Element_StringSelector'):
        raise ValueError('Unexpected native boot event templates')
    current = add_node(graph, native[1])
    current['Parameters']['Inputs']['String'][0]['Default Value'] = 'Sequence_CurrentBanc'
    current_id = current['Node Index']
    routes = {}
    # Clear any previous event starter or native dungeon room before the custom floor loads.
    clear = tuple(add_node(graph, native[i])['Node Index'] for i in (13, 16, 18))
    from light_temple_finale import AREA as finale_garden, RECOVER as finale_recovery
    import organ_room_explore
    import mansion_garden as garden

    checks = {area: save_check(area) for area in areas}
    checks[finale_garden] = finale_recovery
    checks[garden.AREA] = garden.SAVE_RETURN
    checks[organ_room_explore.AREA] = organ_room_explore.ARRIVE
    for area, flow in checks.items():
        reserve = add_node(graph, native[15])
        reserve['Parameters']['Inputs']['String'][1]['Default Value'] = talk.event_name(flow)
        index = len(graph['Nodes'])
        graph['Nodes'].append(talk.node('Sequence/AfterLoadSaveData.module.ainb', index, 'Element_Sequential',
                                       children=(*clear, reserve['Node Index']), props=talk.sequence(False)))
        routes[area] = index
    done = add_node(graph, loader[82])['Node Index']
    check = add_node(graph, loader[34])
    check['Queries'] = [current_id]
    check['Parameters']['Inputs']['String'][0]['Node Index'] = current_id
    check['Plugs']['String'][0]['Node Index'] = current_id
    check['Plugs']['Child'] = [*({'Node Index': index, 'Name': '', 'Condition': area}
                                 for area, index in routes.items()),
                              {'Node Index': done, 'Name': '', 'Is Default': True}]
    graph['Nodes'][root]['Plugs']['Child'].append({'Node Index': check['Node Index'], 'Name': ''})


def configure_save_check(chart, *, required, medallions, area=None, arrival=None, sheik_position=None):
    from evfl.util import make_index
    from light_temple import AREAS, DARK_WITNESS, set_flag, wait
    import mansion_garden as garden

    chart.events.clear()
    event = travel.EventGraph(chart)
    if area is not None:
        missing = route(event, 'ReloadTempleFloor', area, arrival, boot=talk.event_name(SAVE_VERIFY))
    else:
        missing = garden.enter_garden(event, 'RecoverAtGarden')
        missing = echo.clear(event, 'RecoverAtGarden',
                             set_flag(event, 'RecoverAtGardenRestoreAdultLink', travel.ERA, False, missing))

    def actor_exists(actor, yes, no):
        return event.switch('Check' + actor, 'GameSystemActor', 'EventQueryExistActor', {0: yes, 1: no},
                            {'ActorName': actor, 'IsCheckEquippedEnemy': False,
                             'IsCheckEquippedNPC': False, 'IsCheckLife': False})

    done = wait(event, 'ResumePlay', 1, None)
    if area == AREAS[0]:
        shadow = actor_exists(DARK_WITNESS, done, missing)
        done = event.switch('HasAlreadyDropped', 'GameDataActor', 'EventQueryIsGameDataBool',
                            {0: done, 1: shadow}, {'GameDataName': puzzle.DROP_FLAGS[0], 'Index': -1})
    check = missing
    for actor in reversed(medallions):
        check = actor_exists(actor, done, check)
    for actor in reversed(required):
        check = actor_exists(actor, check, missing)
    if area == AREAS[0]:
        check = sheik_intro.ensure_loaded(event, sheik_position, check)
    check = upgrades.restore_opened_chests(event, check)
    chart.entry_points[0].main_event = make_index(wait(event, 'WaitForTempleActors', 30, check))
    chart.actors.pop(0)


def configure_menu(chart, *, floor, areas, arrival):
    from evfl.util import make_index
    from light_temple import FINISHED_ONCE
    import mansion_garden as garden

    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)

    leave = garden.clear_visit(event, garden.enter_garden(event, 'LeaveTemple', boot=talk.event_name(garden.RETURN_EVENT)))
    menu, replay = chart.events[:2]
    replay.data.params.data['MessageId'] = menu.data.params.data['MessageId']
    if floor == len(areas) - 1:
        next_floor = route(event, 'VisitSacredRealm', realm.AREA, realm.START,
                           boot=talk.event_name(realm.ARRIVAL), restore_adult=True)
    else:
        warp = route(event, 'NextFloor', areas[floor + 1], arrival, boot=talk.event_name(ARRIVE))
        next_floor = puzzle.reset_floor_entry(event, 'NextFloorResetFloor', floor + 1, warp)
    if floor:
        warp = route(event, 'PreviousFloor', areas[floor - 1], arrival, boot=talk.event_name(ARRIVE))
        previous = puzzle.reset_floor_entry(event, 'PreviousFloorResetFloor', floor - 1, warp)
        pond_round.choice(menu, event, {0: leave, 1: previous}, labels=(1, 2, 4), default=2)
        pond_round.choice(replay, event, {0: leave, 1: previous, 2: next_floor}, labels=(1, 2, 3, 4), default=3,
                          name='AnswerReplay')
    else:
        hint = chart.events[2]
        hint.data.nxt = make_index(None)
        leave = event.switch('CanLeaveFirstFloor', 'GameDataActor', 'EventQueryIsGameDataBool',
                             {0: leave, 1: hint}, {'GameDataName': upgrades.WELCOME_COMPLETE, 'Index': -1})
        pond_round.choice(menu, event, {0: leave}, labels=(1, 4), default=1)
        pond_round.choice(replay, event, {0: leave, 1: next_floor}, labels=(1, 3, 4), default=2, name='AnswerReplay')
    unlocked = event.switch('HasFinishedTempleBefore', 'GameDataActor', 'EventQueryIsGameDataBool',
                            {0: replay, 1: menu}, {'GameDataName': FINISHED_ONCE, 'Index': -1})
    chart.entry_points[0].main_event = make_index(unlocked)


def compile_assets(pots, areas, arrival, destination, sheik_position):
    from light_temple import SHEIK, SHELL, configure_arrival

    for floor, actor in enumerate(pots):
        cards = ('Prompt', 'ReplayPrompt') + (() if floor else ('WelcomePending',))
        hall.compile_door(actor, destination, cards, partial(configure_menu, floor=floor, areas=areas, arrival=arrival),
                          check=True)
    talk.compile_assets(ARRIVE, destination, talk.message_file(ARRIVE), ('Unused',),
                        configure=partial(configure_arrival, floor=None))
    for area, actor in zip(areas, pots, strict=True):
        flow = save_check(area)
        required = (*SHELL, SHEIK) if area == areas[0] else SHELL
        talk.compile_assets(flow, destination, talk.message_file(flow), ('Unused',),
                            configure=partial(configure_save_check, required=required, medallions=(actor,),
                                              area=area, arrival=arrival, sheik_position=sheik_position))
    talk.compile_assets(SAVE_VERIFY, destination, talk.message_file(SAVE_VERIFY), ('Unused',),
                        configure=partial(configure_save_check, required=SHELL, medallions=pots))


def bind_check(actor, files, root, resource, raw, api, *, radius, over_hearth=False, on_floor=False):
    talk.bind_actor(actor, files, root, resource, raw, api, check=True)
    client_path = f'Attention/ClientParam/{actor}_Check.game__attention__ClientParam.bgyml'
    client = api.byml.loads(files[client_path])
    for probe in client['CheckList']:
        fan = probe['CheckTypeAreaFan']
        if fan['AttentionFanRadius']:
            fan.update(AttentionFanRadius=radius, AttentionFanAngle=155.)
        if over_hearth:
            probe['CheckLine'].update(IsIgnoreObject=True, Offset={'X': 0., 'Y': .55, 'Z': 0.})
        elif on_floor:
            probe['CheckLine'].update(IsIgnoreObject=True, Offset={'X': 0., 'Y': .15, 'Z': 0.})
    files[client_path] = api.byml.dumps(client)
    fairy_waystone.bind_root(actor, files, root['Components'], resource, api)


def prepare(pots, config, maps, tables, resource, raw, api):
    byml, fmt = api.byml, api.fmt
    source = config['source_actor']
    shape = config.get('shape')
    if 'source_scene' in config:
        donor, = [item for item in byml.loads(raw(config['source_scene']))['Actors']
                  if item['Hash'] == config['source_hash']]
        if donor['Gyaml'] != source:
            raise ValueError(f'Unexpected travel prop donor {source}')
    for actor in pots:
        output, _ = api.static_props.make(actor, source, shape, tables, resource, raw, api)
        path, = output
        pack = api.zstool.Sarc(output[path])
        files = {member: pack.read(member) for member in pack.names()}
        root_path = fmt.actor_path(actor)
        root = byml.loads(files[root_path])
        bind_check(actor, files, root, resource, raw, api, radius=config['check_radius_m'], on_floor=shape is None)
        files[root_path] = byml.dumps(root)
        resource.need(root_path, len(files[root_path]) + 8192)
        maps[path] = api.zsmod.sarc_pack(files)
        resource.need(path, len(maps[path]) + 65536)


def place_medallion(scene, area, actor, config, spot, center_xz, donor_model, used, srts, api):
    from lake_details import place

    source_edge, (x, y, z) = spot
    cx, cz = center_xz
    layout = config['floor_placement']
    rotation = [-math.pi / 2., math.atan2(cx - x, cz - z), 0.]
    scale = [layout['scale'], layout['scale'], layout['thickness_scale']]
    position = api.static_props.fit(donor_model, [x, z], y, rotation, scale, api)
    medallion = place(scene, actor, f'{area}/{actor}', position, rotation, scale, used, srts, api)
    return dict(medallion, actor=actor, event=talk.event_name(actor), source_edge=source_edge,
                source_actor=config['source_actor'], collision_shape=None,
                bounds=api.market_groups.bounds(donor_model, rotation, scale, position, api))
