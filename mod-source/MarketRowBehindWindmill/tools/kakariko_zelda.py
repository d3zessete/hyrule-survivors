"""Zelda's Light Arrow trail from Kakariko square to the mansion garden."""
import math
from pathlib import Path

import carpenter_flags as flags
import character_talk as talk
import light_temple_rauru as rauru
import mansion_garden_sages as spirits
import outfit_state
import pond_playarea as doors
import pond_prize
import pond_round
import waystone_travel as travel


ACTOR = 'MarketRowWindmill_ZeldaGuide'
SOURCE = 'Npc_Hylia_Zelda_Adult'
SOURCE_SCENE = 'Banc/GanonCastle/FinalBattleField_Static.bcett.byml.zs'
SOURCE_HASH = 13583410613592314525
IDLE = 'Act_Normal_Wait'
SHEIK = 'MarketRowWindmill_PostgameSheik'
SHEIK_SOURCE = 'Npc_Hylia_Sheik_Adult'
SHEIK_RIG = 'Npc_Hylia_WU_Sheik'
SHEIK_SCENE = 'Banc/Market/Market_Adult_Static.bcett.byml.zs'
SHEIK_HASH = 2669233513522124871
SHEIK_SHAPE = 'Npc_Hylia_WN_cct_Standing'
LINK = 'MarketRowWindmill_PostgameLink'
LINK_MODEL = 'KakarikoLink'
LINK_SHAPE = 'Player_ForArea'
LINK_NAME = {'ja': 'リンク', 'ko': '링크', 'ru': 'Линк', 'zh': '林克'}
IMPA_HOUSE = 'Land_Kakariko_House_A_01'
PLATEAU_FENCE = 'Land_Kakariko_Fence_A_02'
SHEIK_EDGE_INSET = 1.
PLATEAU_STAND_DROP = .08
LINK_TALK_RADIUS_SCALE = 1.2
WELL_VIEW_TARGET = 'Hylia007_TurnTarget_Well'
MODULE = 'Logic/MarketRowWindmill_ZeldaGuide.logic.module.ainb'
STUCK = 'MarketRowWindmill_MiddleDoorStuck'
LIGHT_ARROWS = 'IsGet.Item_Arrow_Light'
GAME_CLEAR = 'IsGameClear'
# Preserve the saved slot from builds that tracked the selected item.
RETIRED_LIGHT_ARROW_ACCESS = 'MarketRowWindmill_LightArrowAccess'
SQUARE = 'MarketRowWindmill_ZeldaSquareSeen'
WELL = 'MarketRowWindmill_ZeldaWellSeen'
GARDEN_OPEN = 'MarketRowWindmill_ZeldaGardenOpen'
SAVED_FLAGS = (SQUARE, WELL, GARDEN_OPEN)
STOPS = ('Square', 'Well', 'Plateau')
FADE_FRAMES = 24

LINES = {
    'en': (
        "Link, come to the well.\nThere is something I need\nto show you.",
        "Look to the terrace beside the\nwindmill, Link. I'll meet you at\nthe corner above the village.",
        "The way ahead is still blocked.\nA skilled carpenter might help\nyou reach the door, Link.",
        "Take the middle door, Link.\nIt will open onto the garden.\nThe others are waiting there.",
    ),
    'de': (
        "Link, komm zum Brunnen.\nIch muss dir etwas zeigen.",
        "Sieh zur Terrasse an der Mühle,\nLink. An der Ecke über dem Dorf\nwarte ich auf dich.",
        "Der Weg ist noch versperrt.\nEin geschickter Zimmermann könnte\ndir helfen, die Tür zu erreichen.",
        "Nimm die mittlere Tür, Link.\nSie führt in den Garten.\nDie anderen warten dort auf dich.",
    ),
}
STUCK_TEXT = {
    'en': "Behind this house are the gardens and the Graveyard Mansion.\nBut it's stuck!",
    'de': 'Hinter dem Haus liegen die Gärten und die Villa am Friedhof.\nAber die Tür klemmt!',
    'fr': 'Derrière cette maison se trouvent les jardins et le manoir du cimetière.\nMais la porte est coincée !',
    'es': 'Detrás de esta casa están los jardines y la mansión del cementerio.\n¡Pero la puerta está atascada!',
    'it': 'Dietro la casa ci sono i giardini e la villa del cimitero.\nMa la porta è bloccata!',
}
CARDS = ('Square', 'Well', 'Blocked', 'Open')


SHEIK_LINES = {
    'en': (
        "Ganondorf knows my secret now, Link.\nTo the people of Kakariko,\nI am still Sheik.",
        "I've watched over them for years.\nI would like to tell them the truth,\nbut they have much ahead of them.",
        "They'll need to trust one another.\nIf I shake that trust now, I only\nmake the road ahead harder for them.",
        "And as for our own plans, Link...\nWhat on earth are we supposed\nto do now?",
    ),
    'de': (
        "Ganondorf kennt mein Geheimnis, Link.\nFür die Menschen in Kakariko\nbin ich noch immer Shiek.",
        "Seit Jahren wache ich über sie.\nIch würde ihnen gern die Wahrheit\nsagen. Doch sie haben viel vor sich.",
        "Sie müssen einander vertrauen.\nWenn ich das jetzt erschüttere,\nmache ich ihnen den Weg nur schwerer.",
        "Und was unsere Pläne angeht, Link …\nWas um alles in der Welt sollen\nwir jetzt tun?",
    ),
    'es': (
        "Ganondorf ya conoce mi secreto, Link.\nPara la gente de Kakariko\nsigo siendo Sheik.",
        "Llevo años velando por ellos.\nQuisiera contarles la verdad, pero\naún les queda mucho por delante.",
        "Necesitarán confiar unos en otros.\nSi ahora siembro la duda, solo\nles haré más difícil el camino.",
        "Y en cuanto a nuestros planes, Link...\nPor todos los cielos, ¿qué se supone\nque vamos a hacer ahora?",
    ),
    'fr': (
        "Ganondorf connaît mon secret, Link.\nAux yeux des gens de Cocorico,\nje suis toujours Sheik.",
        "Je veille sur eux depuis des années.\nJe voudrais leur dire la vérité,\nmais ils ont fort à faire.",
        "Ils devront se faire confiance.\nSi j’ébranle cette confiance, je ne\nferai que leur compliquer la tâche.",
        "Quant à nos propres projets, Link...\nBon sang, qu’est-ce qu’on est\ncensés faire, maintenant ?",
    ),
    'it': (
        "Ganondorf conosce il mio segreto, Link.\nPer la gente di Calbarico\nsono ancora Sheik.",
        "Veglio su di loro da anni.\nVorrei dire loro la verità, ma\nhanno ancora molto da affrontare.",
        "Dovranno fidarsi gli uni degli altri.\nSe incrino quella fiducia adesso,\nrendo solo più arduo il loro cammino.",
        "Quanto ai nostri piani, Link...\nPer tutti i cieli, cosa dovremmo\nfare adesso?",
    ),
}


LINK_LINES = {
    'en': ('Will you take over again?', 'Yes.', 'Not yet.'),
    'de': ('Übernimmst du wieder?', 'Ja.', 'Noch nicht.'),
    'es': ('¿Volverás a hacerte cargo?', 'Sí.', 'Todavía no.'),
    'fr': ('Veux-tu reprendre le relais ?', 'Oui.', 'Pas encore.'),
    'it': ('Vuoi riprendere il mio posto?', 'Sì.', 'Non ancora.'),
}


def link_cards(language):
    return dict(zip(('Restore', '0001', '0002'), LINK_LINES.get(language, LINK_LINES['en']), strict=True))


def messages(language):
    return {ACTOR: dict(zip(CARDS, LINES.get(language, LINES['en']), strict=True)),
            SHEIK: talk.pages_table(SHEIK_LINES.get(language, SHEIK_LINES['en'])),
            LINK: link_cards(language),
            STUCK: {'Prompt': STUCK_TEXT.get(language, STUCK_TEXT['en'])}}


def check_garden_access(event, unlocked):
    cleared = event.switch('HasBeatenGame', 'GameDataActor', 'EventQueryIsGameDataBool', {0: unlocked},
                           {'GameDataName': GAME_CLEAR, 'Index': -1})
    return pond_prize.check_flag(event, 'HasLightArrows', LIGHT_ARROWS, unlocked, cleared)


def configure_talk(chart):
    from evfl.util import make_index
    from light_temple import wait

    square, well, blocked, opened = chart.events
    talk.name_dialogue(chart, SOURCE)
    event = travel.EventGraph(chart)
    blocked.data.nxt = make_index(None)
    for card, flag in ((square, SQUARE), (well, WELL), (opened, GARDEN_OPEN)):
        advance = pond_prize.flag_event(event, 'Finish' + card.name, flag, True, None)
        fade = event.action('Fade' + card.name, talk.STARTER, 'EventTriggerStartFadeOut', {'FadeFrame': FADE_FRAMES},
                            wait(event, 'WaitFor' + card.name + 'Fade', FADE_FRAMES + 2, advance))
        card.data.nxt = make_index(fade)
    plateau = pond_prize.check_flag(event, 'HousesBuilt', flags.LOADED['B'], opened, blocked)
    left_well = pond_prize.check_flag(event, 'SpokeAtWell', WELL, plateau, well)
    left_square = pond_prize.check_flag(event, 'SpokeInSquare', SQUARE, left_well, square)
    available = check_garden_access(event, left_square)
    unfinished = event.switch('HasOpenedGarden', 'GameDataActor', 'EventQueryIsGameDataBool', {1: available},
                              {'GameDataName': GARDEN_OPEN, 'Index': -1})
    chart.entry_points[0].main_event = make_index(unfinished)


def compile_logic(romfs, destination):
    from ainb import AINB
    import fortress_visit as logic
    from light_temple_puzzle import FOREST_SWITCH, SPIRIT_RELAY, SPIRIT_WALL
    from mansion_garden_epilogue import COMPLETE, REPLAY_PENDING

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(SPIRIT_RELAY)
    _, actor, and_template, *_ = graph['Nodes']
    reader = next(node for node in read(FOREST_SWITCH)['Nodes'] if node['Name'] == 'HoldGameDataGetBoolSimple')
    delay = next(node for node in read(SPIRIT_WALL)['Nodes'] if node['Name'] == 'HoldGeneralDelayBool')
    graph.update(Filename=Path(MODULE).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def add(template):
        node = logic.add_node(graph, template)
        node['Queries'].clear()
        node['Plugs'].clear()
        for slot in node['Parameters']['Inputs'].get('Bool', ()):
            slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        return node

    def flag(name):
        node = add(reader)
        node['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        node['Parameters']['Inputs']['String'][0]['Default Value'] = name
        return node['Node Index'], 0

    def both(first, second):
        index, _ = logic.bool_gate(graph, and_template, first, second)
        node = graph['Nodes'][index]
        node['Queries'] = list(dict.fromkeys(node['Queries']))
        outputs = node['Parameters']['Outputs']['Bool']
        for port in outputs:
            port['Is Output'] = True
        return tuple((index, next(i for i, port in enumerate(outputs) if port['Name'] == value))
                     for value in ('True', 'False'))

    def flag_states(name):
        read_flag = flag(name)
        return both(read_flag, read_flag)

    def control(binding, state, *, wait_for_talk=False):
        create, delete = state
        if wait_for_talk:
            # Keep the faded event starter alive until the conversation exits.
            settle = add(delay)
            settle['Parameters']['Inputs']['Float'][0]['Default Value'] = 12.
            settle['Parameters']['Outputs']['Bool'][0]['Is Output'] = True
            logic.bind_bool(settle, 'Bool', delete)
            delete = settle['Node Index'], 0
        node = add(actor)
        next(p for p in node['Properties']['String'] if p['Name'] == 'InstanceName')['Default Value'] = binding
        logic.bind_bool(node, 'Logic_Create', create)
        logic.bind_bool(node, 'Logic_Delete', delete)

    _, no_arrows = flag_states(LIGHT_ARROWS)
    _, not_cleared = flag_states(GAME_CLEAR)
    no_access, access = both(no_arrows, not_cleared)
    square, before_square = flag_states(SQUARE)
    well, before_well = flag_states(WELL)
    _, unfinished = flag_states(GARDEN_OPEN)
    houses = flag(flags.LOADED['B'])
    sealed = flag(COMPLETE)
    _, replay_closed = flag_states(REPLAY_PENDING)
    postgame, guide_available = both(sealed, replay_closed)
    _, link_player = flag_states(outfit_state.ACTIVE)
    _, outfit_ready = flag_states(outfit_state.SWAPPING)
    _, hide_sheik = both(postgame, link_player)
    for binding, hide in ((SHEIK, hide_sheik), (LINK, link_player)):
        # Both actors must exist during the covered handoff so the event can
        # move the incoming speaker before releasing the player.
        remove, keep = both(hide, outfit_ready)
        control(binding, (keep, remove))
    trail, _ = both(access, unfinished)
    trail, _ = both(trail, guide_available)
    past_square, _ = both(trail, square)
    for stop, state in zip(STOPS, (both(trail, before_square), both(past_square, before_well),
                                  both(past_square, well)), strict=True):
        control(stop, state, wait_for_talk=True)
    control(doors.KAKARIKO_DOOR_CHECK, both(houses, access))
    control(STUCK, both(houses, no_access))
    binary = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Kakariko Zelda guide logic failed its round trip')
    (destination / Path(MODULE).name).write_bytes(binary)


def plateau_graph(actor, command, common):
    from light_temple_echo import Graph
    from mansion_garden_epilogue import COMPLETE, REPLAY_PENDING

    data = talk.interaction_graph(actor, actor, command=command)
    graph = Graph(data, common)
    fade = {'Bool': [talk.prop('ExecuteEveryFrame', False)]}

    def alpha(value):
        return graph.add('UserDefined', 'OneShotSetGameModelAlpha', props=fade,
                         inputs={'Float': [talk.input_value('Alpha', value)]})

    show, hide = alpha(1.), alpha(0.)
    if actor == LINK:
        visibility = graph.select(graph.read(outfit_state.ACTIVE), show, hide)
    else:
        postgame = graph.select(graph.read(COMPLETE), graph.select(graph.read(REPLAY_PENDING), hide, show), hide)
        visibility = graph.select(graph.read(outfit_state.ACTIVE), hide, postgame)
    timing = graph.add('UserDefined', 'OneShotChangeModelAlphaDrawTiming', props=fade, inputs={
        'Bool': [talk.input_value('IsPostEffet', True),
                 dict(talk.input_value('IsPreEffect', False), Flags=['Uses Default', 'Is Output'])],
    })
    hold = graph.sequence(timing, graph.sequence(visibility, graph.wait_frames(4), loop=True))
    data['Nodes'][0]['Plugs']['Child'].insert(0, {'Node Index': hold['Node Index'], 'Name': ''})
    return data


def compile_assets(romfs, destination):
    from functools import partial
    from build_row import zsmod, zstool
    from light_temple_echo import IDLES
    from playable_sheik import configure_link

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    common = zstool.Sarc(zsmod.unzs((romfs / 'Pack/AI.Global.Product.111.pack.zs').read_bytes(), dictionaries)[0])
    compile_logic(romfs, destination)
    talk.compile_assets(ACTOR, destination, talk.message_file(ACTOR), CARDS, configure=configure_talk,
                        interaction=spirits.spirit_graph(ACTOR, IDLE))
    talk.compile_assets(SHEIK, destination, talk.message_file(SHEIK), tuple(messages('en')[SHEIK]),
                        configure=partial(talk.name_dialogue, speaker=SHEIK_SOURCE),
                        interaction=plateau_graph(SHEIK, IDLE, common))
    talk.compile_assets(LINK, destination, talk.message_file(LINK), ('Restore',), configure=configure_link,
                        interaction=plateau_graph(LINK, IDLES[0], common))
    doors.compile_door(STUCK, destination, ('Prompt',), pond_round.system_speaker, check=True)


def standing_link_cloth(actor, packed, tables, resource, raw, api):
    byml, fmt = api.byml, api.fmt
    paths = api.paths(actor)
    row = next(row for row in tables[fmt.ACTORINFO] if row['__RowId'] == actor)
    row.update(FmdbName=LINK_MODEL, ModelProjectName=LINK_MODEL)
    # Share Link's animations and cap physics, with a different mesh project
    # so the player's equipment changes cannot alter the standing model.
    model = byml.loads(packed[paths['model']])
    model.update(FmdbName=LINK_MODEL, ModelProjectName=LINK_MODEL)
    packed[paths['model']] = byml.dumps(model)
    player = api.zstool.Sarc(raw('Pack/Actor/Player_Adult.pack.zs'))
    player_controller = byml.loads(player.read('Phive/ControllerSetParam/Player.phive__ControllerSetParam.bgyml'))
    hood = 'SimulationMesh_Hood'
    controller = byml.loads(packed[paths['controller']])
    controller['ClothList'] = player_controller['ClothList']
    controller.update({key: [entry for entry in player_controller[key] if entry['Name'] == hood]
                       for key in ('ClothAdvandecOption', 'ClothReaction')})
    params = byml.loads(player.read('Phive/ClothParam/Player_Adult.phive__ClothParam.bgyml'))
    private_cloth = f'Phive/ClothParam/{actor}.phive__ClothParam.bgyml'
    controller['Cloth'] = [{'Name': 'Default', 'FilePath': fmt.work(private_cloth)}]
    params['MeshList'] = [mesh for mesh in params['MeshList'] if mesh['Name'] == hood]
    cap_reaction = 'Phive/ClothReaction/Linl_Hat.phive__ClothReaction.bgyml'
    packed[private_cloth] = byml.dumps(params)
    packed[cap_reaction] = player.read(cap_reaction)
    packed[paths['controller']] = byml.dumps(controller)
    for path in (private_cloth, cap_reaction, paths['controller']):
        resource.need(path, max(resource.get(path), len(packed[path]) + 8192))


def add_plateau_packs(tables, resource, raw, api):
    from lake_talk import make_speaker
    from light_temple import EVENT_NPC, SAGES

    byml, fmt = api.byml, api.fmt
    native_path = f'Pack/Actor/{SHEIK_SOURCE}.pack.zs'
    native = raw(native_path)
    stock = api.zstool.Sarc(native)
    files = {path: stock.read(path) for path in stock.names()}
    controller_path = api.paths(SHEIK_RIG)['controller']
    controller = byml.loads(files[controller_path])
    cloth_path = f'Phive/ClothParam/{SHEIK_RIG}.phive__ClothParam.bgyml'
    cloth = byml.loads(files[cloth_path])

    # Give the hair room to settle below its rest pose and reduce the wind lift.
    for mesh in cloth['MeshList']:
        if 'Hair' in mesh['Name']:
            coefficients = mesh['ParamCoefDict']
            coefficients['localRange_maximumDistance'] *= 1.5
            coefficients['localRange_stiffness'] *= .8
    files[cloth_path] = byml.dumps(cloth)
    reactions = {}
    for entry in controller['ClothReaction']:
        old = entry['FilePath'].removeprefix('Work/').removesuffix('.gyml') + '.bgyml'
        if old not in reactions:
            new = Path(old).with_name(SHEIK_RIG + '_' + Path(old).name).as_posix()
            reaction = byml.loads(files[old])
            for setting in reaction['WindReactionParam']['ReactionParam']:
                setting['ResponseFactor'] *= .25
                setting['SubWind']['Y'] = 0.
            files[new] = byml.dumps(reaction)
            reactions[old] = new
            resource.need(new, max(resource.get(old), len(files[new])) + 8192)
        entry['FilePath'] = fmt.work(reactions[old])
    files[controller_path] = byml.dumps(controller)
    for path in (cloth_path, controller_path):
        resource.need(path, max(resource.get(path), len(files[path])) + 8192)
    native_pack = api.zsmod.sarc_pack(files, like=native)
    resource.need(native_path, max(resource.get(native_path), len(native_pack)) + 65536)

    assets = (f'AI/{SHEIK}.root.ainb', talk.flow_path(SHEIK))
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in assets}
    output = make_speaker(SHEIK, SHEIK_SOURCE, SHEIK_SHAPE, IDLE, compiled, tables, resource, raw, api,
                          close_talk=True, talk_radius_scale=.8)
    output.update(rauru.prepare_link(LINK, tables, resource, raw, api, age_index=0,
                                     talk_radius_scale=LINK_TALK_RADIUS_SCALE, shape=LINK_SHAPE))
    cloth_keys = ('Cloth', 'ClothAdvandecOption', 'ClothList', 'ClothReaction')
    event_npc = api.zstool.Sarc(raw(f'Pack/Actor/{SAGES[0][1]}.pack.zs')).read(EVENT_NPC)
    for actor in (SHEIK, LINK):
        pack_path = f'Pack/Actor/{actor}.pack.zs'
        pack = api.zstool.Sarc(output[pack_path])
        packed = {path: pack.read(path) for path in pack.names()}
        paths = api.paths(actor)
        root = byml.loads(packed[paths['actor']])
        performer = root['Components']['EventPerformerRef'][1:]
        packed[performer] = event_npc
        if actor == SHEIK:
            fixed_controller = byml.loads(packed[paths['controller']])
            fixed_controller.update({key: controller[key] for key in cloth_keys})
            packed.update({path: files[path] for path in (cloth_path, *reactions.values())})
            packed[paths['controller']] = byml.dumps(fixed_controller)
            resource.need(paths['controller'], len(packed[paths['controller']]) + 8192)
        else:
            standing_link_cloth(actor, packed, tables, resource, raw, api)
        packed[paths['actor']] = byml.dumps(root)
        resource.need(performer, max(resource.get(EVENT_NPC), len(packed[performer])) + 8192)
        output[pack_path] = api.zsmod.sarc_pack(packed)
        resource.need(pack_path, len(output[pack_path]) + 65536)
    output[native_path] = native_pack
    return output


def add(village, config, tables, resource, raw, scene_path, api):
    from farore_well import identity
    from fortress_visit import work_path
    from lake_details import place
    from lake_talk import make_speaker
    from light_temple_echo import MODELS

    maps, report = village['maps'], village['report']
    entry = doors.KAKARIKO_DOOR_CHECK
    radii = {'calc': 22., 'display': 22., 'load': 35.}
    maps.update(doors.door_pack(entry, tables, resource, raw, api, radii, open_box=True))
    maps.update(doors.door_pack(STUCK, tables, resource, raw, api, radii, check=True, invisible=True))
    for path in (MODULE, talk.flow_path(entry), talk.flow_path(STUCK)):
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + (65536 if path == MODULE else 8192))
    root = f'AI/{ACTOR}.root.ainb'
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes() for path in (root, talk.flow_path(ACTOR))}
    maps.update(make_speaker(ACTOR, SOURCE, None, IDLE, compiled, tables, resource, raw, api, close_talk=True))
    maps.update(add_plateau_packs(tables, resource, raw, api))
    sheik_donor, = [actor for actor in api.byml.loads(raw(SHEIK_SCENE))['Actors'] if actor['Hash'] == SHEIK_HASH]
    if sheik_donor['Gyaml'] != SHEIK_SOURCE:
        raise ValueError('Unexpected donor for postgame Sheik')
    donor, = [actor for actor in api.byml.loads(raw(SOURCE_SCENE))['Actors'] if actor['Hash'] == SOURCE_HASH]
    if donor['Gyaml'] != SOURCE:
        raise ValueError('Unexpected model donor for Kakariko Zelda')

    door_name = api.PREFIX + 'MiddleDoor'
    model, = [row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == door_name]
    checks, trail, plateau_sheik, plateau_link = {}, {}, {}, {}
    for scene, layers in report['scenes'].items():
        path = scene_path(scene, 'Static')
        static, dynamic = (api.byml.loads(maps[scene_path(scene, layer)]) for layer in ('Static', 'Dynamic'))
        used, srts = identity((static, dynamic))
        door, = [actor for actor in dynamic['Actors'] if actor['Gyaml'] == door_name]
        row, = [actor for actor in dynamic['Actors'] if actor['Gyaml'] == api.PREFIX + 'Row']
        prompts = {actor: doors.place_door_check(static, actor, f'{scene}/{actor}', door, model, used, srts, api,
                                                facing=row['Rotate'])
                   for actor in (entry, STUCK)}
        checks[scene] = prompts[entry]
        report['construction']['placements'][scene]['B'].extend(prompt['hash'] for prompt in prompts.values())
        stops = {}
        for stop in STOPS:
            point, yaw = config[stop]
            stops[stop] = place(static, ACTOR, f'{scene}/{ACTOR}/{stop}', point, [0., math.radians(yaw), 0.],
                                [1.] * 3, used, srts, api)
        house, = [actor for actor in static['Actors'] if actor['Gyaml'] == IMPA_HOUSE]
        well, = [actor for actor in static['Actors']
                 if actor['Gyaml'] == 'DestinationAnchor' and actor.get('Name') == WELL_VIEW_TARGET]
        plateau = config['sheik_plateau']
        fence, = [actor for actor in static['Actors'] if actor['Hash'] == plateau['fences'][scene]]
        if fence['Gyaml'] != PLATEAU_FENCE:
            raise ValueError(f'Unexpected Sheik plateau fence in {scene}')
        x, y, z = plateau['edge_local']
        # The fence's +Z side is the grass at the front curve overlooking the well.
        position = api.local_offset(fence['Translate'], fence['Rotate'], [x, y, z + SHEIK_EDGE_INSET])
        position[1] -= PLATEAU_STAND_DROP
        well_x, _, well_z = well['Translate']
        yaw = math.atan2(well_x - position[0], well_z - position[2])
        sheik = place(static, SHEIK, f'{scene}/{SHEIK}', position, [0., yaw, 0.], [1.] * 3, used, srts, api)
        static['Actors'][-1]['Name'] = SHEIK
        link = place(static, LINK, f'{scene}/{LINK}', position, [0., yaw, 0.], [1.] * 3, used, srts, api)
        static['Actors'][-1]['Name'] = LINK
        plateau_link[scene] = link
        plateau_sheik[scene] = dict(sheik, house_hash=int(house['Hash']), well_hash=int(well['Hash']),
                                    fence_hash=int(fence['Hash']))
        group_id = api.windmill_elevator.fresh_id(f'{scene}/{ACTOR}/Logic', used)
        groups = static.setdefault('AiGroups', [])
        groups.append({'Hash': group_id, 'Logic': work_path(MODULE), 'References': [
            {'Id': name, 'Path': name, 'Reference': api.byml.U64(placement['hash'])}
            for name, placement in (stops | prompts | {SHEIK: sheik, LINK: link}).items()
        ]})
        groups.sort(key=lambda group: group['Hash'])
        maps[path] = api.byml.dumps(static)
        next(layer for layer in layers if layer['path'] == path)['added'] += len(stops) + len(prompts) + 2
        trail[scene] = dict(stops=stops, stuck=prompts[STUCK], group=group_id)
    report['middle_door_checks'] = checks
    report['zelda_guide'] = dict(actor=ACTOR, source_actor=SOURCE, source_scene=SOURCE_SCENE, source_hash=SOURCE_HASH,
                                 collision_shape=None, opacity=spirits.OPACITY, light_arrows=LIGHT_ARROWS,
                                 saved_flags=SAVED_FLAGS, logic=MODULE, variants=trail)
    report['postgame_sheik'] = dict(actor=SHEIK, source_actor=SHEIK_SOURCE, source_scene=SHEIK_SCENE,
                                    source_hash=SHEIK_HASH, collision_shape=SHEIK_SHAPE, variants=plateau_sheik)
    report['postgame_link'] = dict(actor=LINK, source_actor=MODELS[0], model=LINK_MODEL, collision_shape=LINK_SHAPE,
                                  variants=plateau_link)
