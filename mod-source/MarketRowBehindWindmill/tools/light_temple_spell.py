"""Offer the sage summon, age change, and protection inside the temple."""
import json
from pathlib import Path

import character_talk as talk
import light_temple_echo as echo
import light_temple_upgrades as upgrades
import pond_round
import waystone_travel as travel


REQUEST = 'NayruLoveChoice'
REQUESTED = 'LightTemple_NayruChoiceRequested'
PROTECT = 'LightTemple_NayruProtectionRequested'
AGE_REQUESTED = 'LightTemple_NayruAgeRequested'
SUMMON_REQUESTED = 'LightTemple_NayruSummonRequested'
FLAGS = (REQUESTED, PROTECT, AGE_REQUESTED)
ACTION = 'AI/Player.action.usenayrulove.module.ainb'
FALL_ACTION = 'AI/Player.action.fall.module.ainb'
SCHEDULERS = tuple(f'AI/Player.scheduler.{state}.module.ainb'
                   for state in ('wait', 'walk', 'lockonwait', 'lockonmove', 'crouchguard'))
PLAYERS = tuple(f'Pack/Actor/Player_{kind}.pack.zs' for kind in ('Adult', 'Child', 'Base'))
GLOBAL_AI = 'Pack/AI.Global.Product.111.pack.zs'
CURRENT_SCENE = 'Sequence_CurrentBanc'
MENU = {
    'en': ("Use Nayru's Love?", 'Change Age.', "Sage's Help.", 'Protect me.', 'Cancel.'),
    'de': ('Nayrus Umarmung einsetzen?', 'Alter wechseln.', 'Ruf der Weisen.', 'Beschütze mich.', 'Abbrechen.'),
    'fr': ('Utiliser l’amour de Nayru ?', 'Changer d’âge.', 'Appeler le sage.', 'Protège-moi.', 'Annuler.'),
    'es': ('¿Usar el amor de Nayru?', 'Cambiar de edad.', 'Llamar al sabio.', 'Protégeme.', 'Cancelar.'),
    'it': ('Usare l’amore di Nayru?', 'Cambia età.', 'Chiama il saggio.', 'Proteggimi.', 'Annulla.'),
}
PROMPTS = ('Prompt', 'PromptAge', 'PromptSage', 'PromptBoth')


def flow_names(areas):
    return tuple(f'{area}_NayruLove' for area in areas)


def messages(actors, language):
    prompt, *options = MENU.get(language, MENU['en'])
    pages = dict.fromkeys(PROMPTS, prompt)
    pages.update({f'{index:04d}': option for index, option in enumerate(options, 1)})
    return {actor: pages for actor in actors}


def configure(chart):
    from evfl.util import make_index
    from light_temple import set_flag

    pond_round.system_speaker(chart)
    base, age, sage, both = chart.events
    event = travel.EventGraph(chart)
    clear = set_flag(event, 'CloseMenu', REQUESTED, False)
    cast = set_flag(event, 'ResumeProtection', PROTECT, True, clear)
    change = set_flag(event, 'QueueAgeChange', AGE_REQUESTED, True, clear)
    summon = set_flag(event, 'QueueSageSummon', SUMMON_REQUESTED, True, clear)
    actions = {1: change, 2: summon, 3: cast, 4: clear}
    for card, labels in zip((base, age, sage, both), ((3, 4), (1, 3, 4), (2, 3, 4), (1, 2, 3, 4)), strict=True):
        pond_round.choice(card, event, {index: actions[label] for index, label in enumerate(labels)},
                          labels=labels, name=card.name + 'Answer')
    sage_only = event.switch('HasSagesHelp', 'GameDataActor', 'EventQueryIsGameDataBool', {0: sage, 1: base},
                             {'GameDataName': upgrades.SAGES_HELP, 'Index': -1})
    with_age = event.switch('HasBothUpgrades', 'GameDataActor', 'EventQueryIsGameDataBool', {0: both, 1: age},
                            {'GameDataName': upgrades.SAGES_HELP, 'Index': -1})
    unlocked = event.switch('HasChangeAge', 'GameDataActor', 'EventQueryIsGameDataBool', {0: with_age, 1: sage_only},
                            {'GameDataName': upgrades.CHANGE_AGE, 'Index': -1})
    chart.entry_points[0].main_event = make_index(unlocked)


def compile_assets(areas, destination):
    for actor in flow_names(areas):
        talk.compile_assets(actor, destination, talk.message_file(actor), PROMPTS,
                            configure=configure)


def in_temple(graph, inside, outside, *, areas=None):
    from light_temple import AREAS

    # The stock Banc loader writes this name on entry, including save reloads.
    current = graph.native('NpcCommon.event.root', 'QueryGetNonStructGameDataString64',
                           GameDataFullName=CURRENT_SCENE)
    return graph.select_text(current, [(area, inside) for area in (areas or AREAS)], outside)


def patch_modules(native, common, optics, fallback, plates):
    from ainb import AINB
    from light_temple import AREAS
    import light_temple_finale as finale
    import light_temple_realm as realm
    import light_temple_rauru as rauru
    import mansion_garden_epilogue as epilogue

    def patch(path):
        data = AINB.from_binary(native.read(path)).as_dict()
        if not data['Blackboard']:
            data['Blackboard'] = {'F32': []}
        graph = echo.Graph(data, common)
        command, = data['Commands']
        original = graph.nodes[command['Root Node Index']]
        if path == FALL_ACTION:
            if not any(node['Name'] == 'ExecutePlayerFall' for node in graph.nodes):
                raise ValueError('Unexpected native player fall action')
            idle = graph.dummy()
            pos = graph.native('AISchedule.action.ReflectFlyMove.module', 'QueryActorGetPosition')
            height = graph.xyz(pos)
            latch = graph.write(finale.ESCAPE_FALLING, True)
            request = graph.native('SimpleRequestEvent.module', talk.REQUEST_ACTION,
                                   EventName=talk.event_name(finale.ESCAPE), NoStarter=True)
            request['Properties']['Bool'][0]['Default Value'] = False
            below_deck = graph.less_equal((height, 1), realm.FLOOR_Y - 1.25)
            detect = graph.select(below_deck, graph.sequence(latch, request), idle)
            active = graph.select(graph.read(finale.ESCAPING), detect, idle)
            monitor = graph.sequence(active, graph.wait_frames(6), loop=True)
            root = graph.parallel(original, monitor, result_policy=1)
            original['Flags'].remove('Is Root Node')
            root['Flags'].append('Is Root Node')
            command['Root Node Index'] = root['Node Index']
            return graph.binary()
        if path == ACTION:
            if command['Name'] != 'UseNayruLove' or original['Node Type'] != 'Element_SplitTiming':
                raise ValueError('Unexpected native Nayru’s Love action')
            # Consume protection once on entry. Update and Leave belong to
            # the native action, so the menu cannot reopen in mid-cast.
            enter, = [plug for plug in original['Plugs']['Child'] if plug['Name'] == 'Enter']
            start = graph.nodes[enter['Node Index']]
            enter['Node Index'] = graph.sequence(graph.write(PROTECT, False), start)['Node Index']
            return graph.binary()

        input_route, = [plug for plug in original['Plugs']['Child'] if plug['Name'] == 'UseNayruLove']
        use_spell = graph.nodes[input_route['Node Index']]
        # Intercept the item input before the stock casting action starts.
        position = echo.grounded_position(graph)
        departure = echo.capture_departure(graph, position, fallback)
        menu = graph.write(REQUESTED, True)
        garden_menu = graph.select(graph.read(epilogue.COMPLETE), menu, use_spell)
        outside = in_temple(graph, garden_menu, use_spell, areas=(epilogue.AREA,))
        input_route['Node Index'] = in_temple(graph, menu, outside)['Node Index']
        optical = in_temple(graph, rauru.track_lanes(graph, optics), graph.dummy(), areas=AREAS[-1:])
        normal = graph.parallel(original, optical, result_policy=1)
        resume = in_temple(graph, use_spell, normal, areas=(*AREAS, epilogue.AREA))
        casting = graph.select(graph.read(PROTECT), resume, normal)
        capture = graph.sequence(graph.write(AGE_REQUESTED, False), departure, graph.write(echo.TRANSFER_READY, True))
        departure_route = graph.select(graph.read(AGE_REQUESTED), in_temple(graph, capture, casting), casting)
        complete = graph.write(SUMMON_REQUESTED, False)
        summon = echo.summon(graph, position, optics, plates, complete)
        spell_route = graph.select(graph.read(SUMMON_REQUESTED),
                                   in_temple(graph, summon, graph.sequence(complete, departure_route)),
                                   departure_route)
        original['Flags'].remove('Is Root Node')
        spell_route['Flags'].append('Is Root Node')
        command['Root Node Index'] = spell_route['Node Index']
        return graph.binary()

    return {path: patch(path) for path in (ACTION, FALL_ACTION, *SCHEDULERS)}


def compile_player(romfs, destination):
    import build_row as api
    from light_temple import PIVOT_HASH, SAGES
    from light_temple_encounters import FOREST, GALLERY_CENTER
    from light_temple_puzzle import plate_centers

    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')

    def pack(path):
        return api.zstool.Sarc(api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0])

    common = echo.Templates(pack(GLOBAL_AI), pack(echo.POSITION_PACK))

    def raw(path):
        return api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0]

    config_path = Path(__file__).resolve().parents[2] / 'LakeHyliaHousing' / 'housing.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))['light_temple']
    forest = {a['Hash']: a for a in api.byml.loads(raw(FOREST))['Actors']}
    fallback = echo.entrance_position(forest[GALLERY_CENTER]['Translate'])
    x, y, z = forest[PIVOT_HASH]['Translate']
    center = [x, y + config['floor_surface_offset_m'], z]
    positions = plate_centers(center, config['mirrors']['plate_run_m'])
    plates = [([x - .66, y - .6, z - .66], [x + .66, y + .45, z + .66]) for x, y, z in positions]
    for path, data in patch_modules(pack(PLAYERS[0]), common, config['mirrors']['rauru'], fallback, plates).items():
        (destination / Path(path).name).write_bytes(data)
    for sage, _, _, _, idle in SAGES:
        echo.compile_spirit(destination, common, sage, idle)


def add_player_packs(maps, resource, raw, api):
    modules = (ACTION, FALL_ACTION, *SCHEDULERS)
    replacements = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in modules}
    native = None
    for path in PLAYERS:
        original = raw(path)
        pack = api.zstool.Sarc(original)
        sources = {name: pack.read(name) for name in modules}
        if native is not None and sources != native:
            raise ValueError(f'Mismatched native Nayru AI modules in {path}')
        native = sources
        contents = {name: pack.read(name) for name in pack.names()}
        maps[path] = api.zsmod.sarc_pack(contents | replacements, like=original)
        resource.need(path, resource.get(path) + max(0, len(maps[path]) - len(original)))
    for path, binary in replacements.items():
        resource.need(path, max(resource.get(path) + len(binary) - len(native[path]), len(binary) + 8192))
