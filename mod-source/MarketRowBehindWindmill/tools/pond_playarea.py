"""An independent, walkable obstacle hall behind the pond house door."""
import math
from pathlib import Path
import zlib

import carpenter_flags as flags
import character_talk as talk
import community_hall
import elevator_ai
import fairy_waystone
import forest_temple_warp as forest
import fortress_visit as logic
import pond_prize
import pond_round
import waystone_travel as travel


AREA = 'LakeHyliaHousing_PlayArea'
FIELD = 'HyruleField_Adult'
ARRIVAL = 'PondPlayAreaEntrance'
RETURN = 'PondPlayAreaReturn'
HOST = AREA + 'Host'
PAYOUT = AREA + 'Reward'
PAYOUT_START = 'PondPlayAreaReward'
HOST_SOURCE = 'Npc_Hylia_055_Child'
HOST_HASH = 8159478394555765698
HOST_SHAPE = 'Npc_Hylia_WF_cct_Standing'
HOST_IDLE = 'Act_Normal_Wait'
EXIT = AREA + 'ExitDoor'
FLOOR = AREA + 'StoneTile'
BLOCKER = AREA + 'WoodenBlocker'
BLOCKER_AI = BLOCKER + '.root.ainb'
PAUSE = 707070.
DOOR_MODEL = 'Obj_Door_NPCHouseB'
DOOR_PREVIEW = 'LakeHyliaHousing_LabDoorPreview'
DOOR_CHECK = 'LakeHyliaHousing_DoorCheck'
KAKARIKO_DOOR_CHECK = 'MarketRowWindmill_MiddleDoorCheck'
LAKE_DOOR_CHECKS = {
    'LabHouseGThirdLeaf': DOOR_CHECK,
    'LabHouseGFacade': DOOR_CHECK + 'LabMiddle',
    'LabHouseGFacadeRearOuterLeaf': DOOR_CHECK + 'LabRight',
    'PondLeftDoor': DOOR_CHECK + 'HammerHall',
    community_hall.DOOR: community_hall.ENTRY,
}
DOOR_CHECKS = tuple(actor for actor in LAKE_DOOR_CHECKS.values() if actor != community_hall.ENTRY)
CHECK_DISTANCE = 1.1
DOOR_LABEL = DOOR_PREVIEW + '_PondLeftDoor'
BLOCKER_SOURCE = 'Obj_HrlCity_Shop_MovingObstacle_A_01'
BLOCKER_HASH = 11562894301166631704
FLOOR_SOURCE = 'Land_ShadowTemple_Floor_C_02'
FLOOR_HASH = 15559234777379318068
BANC_DONOR = 'SageRoom'
BANC_INFO = 'RSDB/GameBancInfo.Product.111.rstbl.byml.zs'
BANC_WORK_PATH = f'Work/Banc/Scene/LakeHyliaHousing/{AREA}.bcett.json'
POINT = f'System/GameGraphics/LocationalLightPointSetting/{AREA}.game__gfx__LocationalLightPointSetting.bgyml'
FRONT = -3.
FLOOR_Y = 100.
WALL_PANEL_HEIGHT = 4.2
WALL_COURSES = 2
LAMP = AREA + 'CeilingLamp'
TORCH = AREA + 'WallTorch'
DOOR_STONE = AREA + 'EntranceStone'
DOOR_TORCH = AREA + 'EntranceTorch'
SCENERY = {
    LAMP: ('Land_HrlCity_ShopBombBoring_Inside_CeilingLamp', 'Market_Child', 1952381362167835125),
    TORCH: ('Land_Gerudo_FortressWallTorch_A_01', 'GerudoFortress_Adult', 12818753085814506123),
    DOOR_STONE: (pond_round.BRICK_TOP, 'FireTemple', pond_round.DONORS[pond_round.BRICK_TOP]),
    DOOR_TORCH: ('Land_Kakariko_Bonfire_A_01', 'KakarikoVillage_Child', 16394639636064016487),
}
EXIT_TEXT = {
    'en': ('Leave play area?', 'Yes', 'No'),
    'de': ('Spielbereich verlassen?', 'Ja', 'Nein'),
    'es': ('¿Salir de la zona de juego?', 'Sí', 'No'),
    'it': ('Uscire dall’area di gioco?', 'Sì', 'No'),
    'fr': ('Quitter l’aire de jeu ?', 'Oui', 'Non'),
}
HOST_TEXT = {
    'en': (
        'Hammer Hall Host',
        'A knight may sheathe his sword, dear.\nBut where does he put his wrath?',
        'Bring your Megaton Hammer. Play is free.\nGive a stone the face of an old grievance.\nThen see how long you can hold a grudge.',
        'Clear the hall in under a minute, and\nwe may yet make a gentle soul of you.',
        'Reset reward', 'Rage time!', 'Cancel',
        'There, dear. Your bomb bag is back to size.',
        'Your best time  ',
        'You unleashed your inner demons.\nThis deserves a reward. Something to bundle\nand unleash more anger.',
        'You unleashed your inner demons.\nThis deserves a reward. Something to treat\nyourself. Self-care is key.',
    ),
    'de': (
        'Gastgeberin der Hammerhalle',
        'Ein Ritter steckt sein Schwert in die Scheide.\nAber wohin mit seinem Zorn, mein Lieber?',
        'Bring deinen Stahlhammer mit. Das Spiel ist gratis.\nGib einem Stein das Gesicht eines alten Widersachers.\nMal sehen, wie lange du ihm grollen kannst.',
        'Räum die Halle in unter einer Minute leer.\nVielleicht wirst du ja noch ein sanftes Gemüt.',
        'Belohnung zurücksetzen', 'Zeit zum Toben!', 'Abbrechen',
        'So, mein Lieber. Deine Bombentasche hat\nwieder ihre alte Größe.',
        'Deine Bestzeit  ',
        'Du hast deinen inneren Dämonen freien Lauf\ngelassen. Das verdient eine Belohnung.\nEtwas, um noch mehr Wut zu bündeln.',
        'Du hast deinen inneren Dämonen freien Lauf\ngelassen. Das verdient eine Belohnung.\nGönn dir etwas. Man muss sich etwas Gutes tun.',
    ),
    'es': (
        'Anfitriona de la Sala del Martillo',
        'Un caballero envaina su espada, querido.\nPero ¿dónde guarda su ira?',
        'Trae tu martillo. Jugar es gratis.\nDale a una piedra la cara de un viejo rival.\nVeamos cuánto dura el rencor.',
        'Despeja la sala en menos de un minuto.\nQuizá aún podamos templar tu ánimo.',
        'Reiniciar recompensa', '¡Hora de la furia!', 'Cancelar',
        'Listo, querido. Tu bolsa de bombas vuelve\na tener su tamaño de antes.',
        'Tu mejor tiempo  ',
        'Has soltado a tus demonios. Eso merece un\npremio. Algo para guardar y desatar\naún más furia.',
        'Has soltado a tus demonios. Eso merece un\npremio. Date un capricho. Hay que cuidarse.',
    ),
    'it': (
        'Padrona della Sala del Martello',
        'Un cavaliere rinfodera la spada, caro.\nMa dove ripone la collera?',
        'Porta il martello. Si gioca gratis.\nDai a una pietra il volto di un vecchio rivale.\nVediamo quanto ti dura il rancore.',
        'Svuota la sala in meno di un minuto.\nForse sapremo ancora addolcirti l’animo.',
        'Azzera premio', 'Sfoga la rabbia!', 'Annulla',
        'Ecco, caro. La tua borsa delle bombe è\ntornata alla misura di prima.',
        'Il tuo tempo migliore  ',
        'Hai liberato i tuoi demoni. Meriti un premio.\nQualcosa per raccogliere e scatenare\nancora più rabbia.',
        'Hai liberato i tuoi demoni. Meriti un premio.\nConcediti qualcosa. Prendersi cura\ndi sé è importante.',
    ),
    'fr': (
        'Hôtesse de la salle du marteau',
        'Un chevalier rengaine son épée, mon cher.\nMais où donc range-t-il sa colère ?',
        'Apporte ta masse. La partie est gratuite.\nDonne à une pierre la figure d’un vieil ennemi.\nVoyons combien de temps dure ta rancune.',
        'Vide la salle en moins d’une minute.\nNous ferons peut-être de toi une âme paisible.',
        'Réinitialiser le prix', 'Place à la rage !', 'Annuler',
        'Voilà, mon cher. Ta sacoche à bombes\na retrouvé sa taille d’origine.',
        'Ton meilleur temps  ',
        'Tu as libéré tes démons. Cela mérite\nun prix. De quoi amasser et déchaîner\nencore plus de colère.',
        'Tu as libéré tes démons. Cela mérite\nun prix. Fais-toi plaisir. Il faut\nsavoir prendre soin de soi.',
    ),
}
MENU_CARDS = ('Welcome', 'Free', 'Best', 'Menu', 'MenuWithReset', 'ResetDone')
REWARD_CARDS = ('Bag', 'Rupees', 'Prize', 'RedRupee')
DOOR_TEXT = {
    'en': (
        "Hyrule Archives.\nHere is gathered Hyrule's bloody history.\nAll are welcome!",
        'Please keep your nose out of my stuff.',
        "I'm not home. Come find me at the tower!",
        'Hammer time! Talk to the owner.\nYou are currently stepping on her heels.',
    ),
    'de': (
        'Archiv von Hyrule.\nHier ist Hyrules blutige Geschichte versammelt.\nAlle sind willkommen!',
        'Steck deine Nase bitte nicht in meine Sachen.',
        'Ich bin nicht zu Hause. Du findest mich am Turm!',
        'Hammerzeit! Sprich mit der Besitzerin.\nDu stehst ihr gerade auf den Fersen.',
    ),
    'es': (
        'Archivos de Hyrule.\nAquí se guarda la sangrienta historia de Hyrule.\n¡Todo el mundo es bienvenido!',
        'Por favor, no metas las narices en mis cosas.',
        'No estoy en casa. ¡Búscame en la torre!',
        '¡Hora de martillar! Habla con la dueña.\nAhora mismo le estás pisando los talones.',
    ),
    'it': (
        'Archivi di Hyrule.\nQui è raccolta la storia sanguinosa di Hyrule.\nTutti sono i benvenuti!',
        'Per favore, non ficcare il naso nelle mie cose.',
        'Non sono in casa. Vieni a cercarmi alla torre!',
        'È ora di martellare! Parla con la proprietaria.\nLe stai pestando i talloni.',
    ),
    'fr': (
        'Archives d’Hyrule.\nIci repose la sanglante histoire d’Hyrule.\nTout le monde est bienvenu !',
        'Ne mets pas ton nez dans mes affaires, s’il te plaît.',
        'Je ne suis pas chez moi. Viens me trouver à la tour !',
        'À vos marteaux ! Parle à la propriétaire.\nTu es en train de lui marcher sur les talons.',
    ),
}


def host_name(language):
    return HOST_TEXT.get(language, HOST_TEXT['en'])[0]


def messages(language):
    leave, yes, no = EXIT_TEXT.get(language, EXIT_TEXT['en'])
    rules, result = pond_round.messages(language)
    _, welcome, free, menu, reset, play, cancel, done, best, bag, rupees = HOST_TEXT.get(language, HOST_TEXT['en'])
    rewards = dict(Bag=bag, Rupees=rupees, Prize=pond_prize.TEXT.get(language, pond_prize.TEXT['en']),
                   RedRupee=pond_prize.RED_TEXT.get(language, pond_prize.RED_TEXT['en']))
    door_pages = {actor: {'Prompt': text} for actor, text in zip(DOOR_CHECKS, DOOR_TEXT.get(language, DOOR_TEXT['en']),
                                                                 strict=True)}
    return {
        HOST: dict(Welcome=welcome, Free=free, Best=pond_round.time_text(best, pond_prize.BEST),
                   Menu=menu, MenuWithReset=menu, ResetDone=done,
                   **{'0001': reset, '0002': play, '0003': cancel}),
        PAYOUT: rewards,
        EXIT: {'Prompt': leave, '0001': yes, '0002': no},
        **door_pages,
        pond_round.START: rules,
        pond_round.FINISH: result,
    }


def blocker_graph():
    return dict(elevator_ai.graph(cycle_pause_frames=PAUSE, cycle_axis='X', cycle_body='Physical'),
                Filename=Path(BLOCKER_AI).stem)


def configure_exit(chart):
    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    leave = pond_round.change_scene(event, 'Leave', FIELD, RETURN)
    pond_round.choice(chart.events[0], event, {0: pond_round.stop_round(event, pond_round.set_active(event, False, leave))})


def configure_host(chart):
    from evfl.util import make_index

    cards = {card.name: card for card in chart.events}
    cards['ResetDone'].data.nxt = make_index(None)
    event = travel.EventGraph(chart)
    reset = pond_prize.reset(event, cards['ResetDone'])
    play = pond_round.change_scene(event, 'Enter', AREA, ARRIVAL, boot=talk.event_name(pond_round.START))
    pond_round.choice(cards['Menu'], event, {0: play}, labels=(2, 3))
    pond_round.choice(cards['MenuWithReset'], event, {0: reset, 1: play},
                      labels=(1, 2, 3), default=1, name='AnswerWithReset')
    menu = pond_prize.check_flag(event, 'ShowRewardReset', pond_prize.CLAIMED, cards['MenuWithReset'], cards['Menu'])
    cards['Best'].data.nxt = make_index(menu)
    best = pond_prize.compared(event, 'HasBestTime', pond_prize.BEST[0], pond_prize.NO_RECORD,
                               {0: cards['Best'], 1: menu, 2: menu})
    payout = event.action('StartPayout', 'EventSystemActor', 'EventTransition', {
        'EventName': talk.event_name(PAYOUT), 'IsWaitEnd': True, 'SpecialEventActionType': 1,
        'FadeInTypeEventEnd': 0,
    })
    recovery = pond_prize.recover_reward(event, payout, best)
    cards['Free'].data.nxt = make_index(pond_prize.pending_reward(event, payout, payout, recovery))


def configure_payout(chart):
    from evfl.util import make_index

    pond_round.system_speaker(chart)
    event = travel.EventGraph(chart)
    cards = {card.name: card for card in chart.events}
    reward = pond_prize.claim(event, cards)
    fade = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}, reward)
    chart.entry_points[0].main_event = make_index(fade)
    talk.name_dialogue(chart, HOST)


def compile_assets(romfs, destination):
    from functools import partial

    from ainb import AINB
    import mansion_garden

    nodes = blocker_graph()
    binary = AINB.from_dict(nodes).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Play area blocker AI failed its round-trip check')
    (destination / BLOCKER_AI).write_bytes(binary)
    compile_door(EXIT, destination, ('Prompt',), configure_exit, check=True)
    for actor in DOOR_CHECKS:
        compile_door(actor, destination, ('Prompt',), pond_round.system_speaker, check=True)
    community_hall.compile_assets(romfs, destination)
    mansion_garden.compile_assets(destination, romfs)
    talk.compile_assets(HOST, destination, talk.message_file(HOST), MENU_CARDS,
                        interaction=talk.interaction_graph(HOST, HOST, command=HOST_IDLE), configure=configure_host)
    talk.compile_assets(PAYOUT, destination, talk.message_file(PAYOUT), REWARD_CARDS, configure=configure_payout)
    for actor, cards, configure in (
        (pond_round.START, pond_round.START_CARDS, partial(pond_round.configure_start, field=FIELD, porch=RETURN)),
        (pond_round.FINISH, pond_round.RESULT_CARDS,
         partial(pond_round.configure_finish, area=AREA, arrival=ARRIVAL, field=FIELD, porch=RETURN,
                 reward_porch=PAYOUT_START, payout=PAYOUT, host=HOST)),
    ):
        talk.compile_assets(actor, destination, talk.message_file(actor), cards, configure=configure)
    pond_round.compile_logic(romfs, destination)
    pond_prize.compile_assets(romfs, destination)


def compile_door(actor, destination, cards, configure, *, check=False, action=None):
    path = f'AI/{actor}.root.ainb'
    graph = talk.graph(path, 'Root')
    graph['Nodes'] = [
        talk.node(path, 0, 'Element_Simultaneous', children=(1,),
                  props={'Int': [talk.prop('EndPolicy', 0), talk.prop('ResultPolicy', 0)]}),
        talk.node(path, 1, 'UserDefined', 'ExecuteGenericDummyAction'),
    ]
    if action is None:
        action = talk.CHECK_ACTION if check else talk.TALK_ACTION
    talk.compile_assets(actor, destination, talk.message_file(actor), cards,
                        interaction=talk.add_interaction(graph, actor, action=action),
                        configure=configure)


def door_pack(actor, tables, resource, raw, api, radii, *, check=False, open_box=False, invisible=False):
    byml, fmt = api.byml, api.fmt
    output, _ = api.static_props.make(actor, DOOR_MODEL, None, tables, resource, raw, api, radii=radii)
    path, = output
    sarc = api.zstool.Sarc(output[path])
    files = {name: sarc.read(name) for name in sarc.names()}
    actor_path = fmt.actor_path(actor)
    root = byml.loads(files[actor_path])
    open_door = actor in community_hall.DOOR_ACTORS or open_box
    talk.bind_actor(actor, files, root, resource, raw, api, check=check, open_door=open_door)
    invisible = invisible or actor in DOOR_CHECKS or open_door
    if check or open_door:
        verb = 'Open' if open_door else 'Check'
        client_path = f'Attention/ClientParam/{actor}_{verb}.game__attention__ClientParam.bgyml'
        client = byml.loads(files[client_path])
        if actor == community_hall.ENTRY or open_box:
            area, line, _ = client['CheckList']
            area['CheckType'] = byml.U32(flags.name_hash('AreaBox'))
            # The marker is 14 cm in front of the leaf. Extend the box
            # past the leaf face so touching it stays within Open range.
            area['CheckTypeAreaBox'].update(ForceEditModelArea=True,
                                            ModelMin=fmt.f3([-.78, -1.3, -.32]),
                                            ModelMax=fmt.f3([.78, 1.3, 1.46]))
            client['CheckList'] = [area, line]
        else:
            model = next(row for row in tables[fmt.ACTORINFO] if row['__RowId'] == DOOR_MODEL)
            offset = [0., 0., 0.] if invisible else door_face_offset(model, [1.] * 3)
            if not invisible:
                offset[1] = 1.05
            for probe in client['CheckList']:
                fan = probe['CheckTypeAreaFan']
                fan.update(AttentionFanRadius=CHECK_DISTANCE, AttentionFanAngle=100.,
                           AttentionFanTop=1.2, AttentionFanBottom=1.2, Offset=fmt.f3(offset),
                           IsIgnoreClientSize=True, ForceEditMargin=True)
                for margin in ('AutoMarginDefault', 'AutoMarginLockOn', 'AutoMarginBoot'):
                    fan[margin] = fmt.f3([.05] * 3)
        files[client_path] = byml.dumps(client)
        resource.need(client_path, max(resource.get(client_path), len(files[client_path]) + 8192))
    if invisible:
        files.pop(root['Components'].pop('ModelInfoRef')[1:])
        info = tables[fmt.ACTORINFO][-1]
        for key in ('FmdbName', 'ModelProjectName', 'ModelAabbMin', 'ModelAabbMax'):
            info.pop(key, None)
    fairy_waystone.bind_root(actor, files, root['Components'], resource, api)
    files[actor_path] = byml.dumps(root)
    data = api.zsmod.sarc_pack(files)
    resource.need(path, len(data) + 65536)
    resource.need(actor_path, len(files[actor_path]) + 8192)
    return {path: data}


def add_actor_packs(maps, tables, config, resource, raw, api):
    from encounters import clone_pack
    from lake_details import make_runtime_actor
    from lake_talk import make_speaker

    byml, fmt = api.byml, api.fmt
    info = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    radii = {'calc': 60., 'display': 60., 'load': 80.}
    exterior_and_exit = (EXIT, *LAKE_DOOR_CHECKS.values(), community_hall.EXIT)
    for actor in exterior_and_exit:
        maps.update(door_pack(actor, tables, resource, raw, api, radii, check=True))

    for actor in (*exterior_and_exit, PAYOUT, pond_round.START, pond_round.FINISH):
        path = talk.flow_path(actor)
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + 8192)
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes()
                for path in (f'AI/{HOST}.root.ainb', talk.flow_path(HOST))}
    maps.update(make_speaker(HOST, HOST_SOURCE, HOST_SHAPE, HOST_IDLE, compiled, tables, resource, raw, api))
    for actor, (source, _, _) in SCENERY.items():
        if actor in (TORCH, DOOR_TORCH):
            path, data = clone_pack(source, resource, tables, raw, api, clear_torch_prompt, name=actor)
            maps[path] = data
        else:
            pack, _ = api.static_props.make(actor, source, None, tables, resource, raw, api, radii=radii)
            maps.update(pack)
    maps.update(pond_round.actor_packs(tables, resource, raw, api))

    for actor, source in ((FLOOR, FLOOR_SOURCE), (BLOCKER, BLOCKER_SOURCE)):
        model = info[source]
        slab = {label: [model['ModelAabb' + label.title()][axis] for axis in 'XYZ'] for label in ('min', 'max')}
        pack, _, _ = make_runtime_actor(actor, source, None, tables, resource, raw, api, radii, slab_bounds=slab)
        maps.update(pack)
    blocker_pack = f'Pack/Actor/{BLOCKER}.pack.zs'
    sarc = api.zstool.Sarc(maps[blocker_pack])
    files = {name: sarc.read(name) for name in sarc.names()}
    actor_path = fmt.actor_path(BLOCKER)
    actor = byml.loads(files[actor_path])
    controller_path = api.paths(BLOCKER)['body_controller']
    controller = byml.loads(files[controller_path])
    unit, = controller['RigidBodyControllerUnitAry']
    unit['IsSkipTrackingWhenNoHit'] = False
    files[controller_path] = byml.dumps(controller)
    fairy_waystone.bind_root(BLOCKER, files, actor['Components'], resource, api)
    values = {'bottom': -config['blocker_travel_m'], 'top': config['blocker_travel_m'],
              'speed': config['blocker_speed_mps'], 'negative_speed': -config['blocker_speed_mps'],
              'pause': config['blocker_pause_frames']}
    ai_path = f'AI/{BLOCKER_AI}'
    files[ai_path] = elevator_ai.patch_constants(files[ai_path], blocker_graph(), values,
                                                  dict(elevator_ai.SLOTS, pause=PAUSE))
    files[actor_path] = byml.dumps(actor)
    maps[blocker_pack] = api.zsmod.sarc_pack(files)
    resource.need(blocker_pack, len(maps[blocker_pack]) + 65536)
    resource.need(actor_path, len(files[actor_path]) + 8192)
    return info


def clear_torch_prompt(source, components, param, private):
    components['AttentionSenderRef'] = ''


def decoration_donors(raw, scene_path, api):
    donors = {}
    for actor, (name, scene, actor_hash) in SCENERY.items():
        path = scene_path(scene, 'Static' if actor == DOOR_STONE else 'Dynamic')
        placed, = [a for a in api.byml.loads(raw(path))['Actors'] if a['Hash'] == actor_hash]
        if placed['Gyaml'] != name:
            raise ValueError(f'Unexpected decoration reference for {actor}')
        donors[actor] = dict(scene=path, actor=name, hash=actor_hash)
    return donors


def decorate_room(static, dynamic, config, models, api):
    from farore_well import identity
    from lake_details import place

    used, srts = identity((static, dynamic))
    width = config['width_m']
    lamp_model = models[SCENERY[LAMP][0]]
    lamp_y = FLOOR_Y + WALL_PANEL_HEIGHT * WALL_COURSES - lamp_model['ModelAabbMax']['Y'] - .04
    mounts = []
    for index, z in enumerate(config['decoration_z']):
        mounts.append(place(static, LAMP, f'{LAMP}/{index}', [0., lamp_y, z], [0., 0., 0.], [1.] * 3, used, srts, api))
        for side in (-1, 1):
            mounts.append(place(static, TORCH, f'{TORCH}/{index}/{side}', [side * (width / 2 - .04), 104.1, z],
                                [0., -side * math.pi / 2, 0.], [1.4] * 3, used, srts, api))
    return mounts


def door_face_offset(model, scale):
    low, high = (model['ModelAabb' + bound] for bound in ('Min', 'Max'))
    # The model's origin is at the hinge, outside the center of the door leaf.
    return [(low['X'] + high['X']) / 2 * scale[0], 0., high['Z'] * scale[2]]


def place_door_checks(static, dynamic, path, door_specs, model, api, *, hall_door_scale):
    from farore_well import identity

    used, srts = identity((static, dynamic))
    doors = {actor['Hash']: actor for actor in dynamic['Actors'] if actor['Gyaml'] == DOOR_PREVIEW}

    def leaf(label):
        source = api.windmill_elevator.fresh_id(f'{DOOR_PREVIEW}_{label}', set())
        return doors[api.windmill_elevator.fresh_id(f'{path}/{source}', set())]

    prompts = {}
    for spec in door_specs:
        label = spec['id']
        door = leaf(label)
        if label == community_hall.DOOR:
            frame = leaf(label + 'Frame')
            factor = hall_door_scale / door['Scale'][0]
            for part in (door, frame):
                old_scale = part['Scale']
                new_scale = [size * factor for size in old_scale]
                # Preserve the outside face center and sill while scaling each hinge-mounted part.
                before = door_face_offset(model, old_scale)
                after = door_face_offset(model, new_scale)
                offset = [a - b for a, b in zip(before, after, strict=True)]
                offset[1] = model['ModelAabbMin']['Y'] * (old_scale[1] - new_scale[1])
                part['Translate'] = api.local_offset(part['Translate'], part['Rotate'], offset)
                part['Scale'] = new_scale
        prompts[label] = place_door_check(dynamic, LAKE_DOOR_CHECKS[label], f'{DOOR_CHECK}/{label}',
                                         door, model, used, srts, api)
        if label == community_hall.DOOR:
            prompts[label]['frame'] = int(frame['Hash'])
    return prompts


def place_door_check(scene, actor, label, door, model, used, srts, api, *, facing=None):
    from lake_details import place

    offset = door_face_offset(model, door.get('Scale', [1.] * 3))
    offset[1] = 1.
    offset[2] += .14
    rotation = facing if facing is not None else door['Rotate']
    point = api.local_offset(door['Translate'], rotation, offset)
    item = place(scene, actor, label, point, rotation, [1.] * 3, used, srts, api)
    if 'Presence' in door:
        scene['Actors'][-1]['Presence'] = dict(door['Presence'])
    return dict(item, actor=actor, door=int(door['Hash']))


def place_threshold(static, speaker, point, rotation, scale, presence, used, srts, api):
    from lake_details import place

    area = place(static, 'Area', speaker + '/Area', point, rotation, scale, used, srts, api)
    area_actor = static['Actors'][-1]
    request = place(static, 'EventRequestActor', speaker, point, rotation, [1.] * 3, used, srts, api)
    request_actor = static['Actors'][-1]
    request_actor['Dynamic'] = {'RequestEventName': talk.event_name(speaker)}
    if presence is not None:
        area_actor['Presence'] = dict(presence)
        request_actor['Presence'] = dict(presence)
    group = api.windmill_elevator.fresh_id(speaker + '/Logic', used)
    static.setdefault('AiGroups', []).append({
        'Hash': group, 'Logic': logic.work_path(forest.gate_path(None)),
        'References': [{'Id': name, 'Path': name, 'Reference': api.byml.U64(actor['hash'])}
                       for name, actor in (('Area_6674', area), ('FieldAndDungeonEntranceEventRequestActor_57cf', request))],
    })
    return dict(area=area, request=request, group=int(group))


def place_entrance(static, dynamic, door, models, config, api):
    from farore_well import identity
    from lake_details import place

    used, srts = identity((static, dynamic))
    rotation = door['Rotate']
    model = models[DOOR_MODEL]
    threshold = api.local_offset(door['Translate'], rotation, door_face_offset(model, door['Scale']))

    def gated(actor, label, offset, scale):
        position = api.local_offset(threshold, rotation, offset)
        result = place(dynamic, actor, label, position, rotation, scale, used, srts, api)
        dynamic['Actors'][-1]['Presence'] = dict(door['Presence'])
        return result

    stone_size = [.55] * 3
    stone_top = models[pond_round.BRICK_TOP]['ModelAabbMax']['Y'] * stone_size[1]
    torch_top = models[SCENERY[DOOR_TORCH][0]]['ModelAabbMax']['Y']
    torch_size = [.72] * 3
    torch_y = stone_top + .25 - torch_top * torch_size[1]
    decorations = []
    for side in (-1, 1):
        x = side * config['stone_spacing_m']
        y = config['stone_base_m']
        z = config['stone_forward_m']
        decorations.append({
            'stone': gated(DOOR_STONE, f'{DOOR_STONE}/{side}', [x, y, z], stone_size),
            'torch': gated(DOOR_TORCH, f'{DOOR_TORCH}/{side}', [x, y + torch_y, z], torch_size),
        })
    host_position = api.local_offset(threshold, rotation, config['host_offset_m'])
    host = place(dynamic, HOST, HOST, host_position, rotation, [1.] * 3, used, srts, api)
    dynamic['Actors'][-1]['Presence'] = dict(door['Presence'])

    outside = api.local_offset(threshold, rotation, config['return_offset_m'])
    reward = api.local_offset(threshold, rotation, config['payout_offset_m'])
    face_host = [0., math.atan2(host_position[0] - reward[0], host_position[2] - reward[2]), 0.]
    entrance = dict(hash=int(door['Hash']), position=door['Translate'], threshold=threshold,
                    host=host, decorations=decorations)
    return entrance, outside, reward, face_host


def make_room(config, depth, floor_model, blocker_model, api):
    from farore_well import identity
    from lake_details import place

    floor_y = FLOOR_Y
    width, sweep = config['width_m'], config['blocker_travel_m']
    blocker_half = max(abs(blocker_model[key]['X']) for key in ('ModelAabbMin', 'ModelAabbMax'))
    side_clearance = width / 2 - sweep - blocker_half
    if side_clearance < 1.5 or not 0 < config['blocker_speed_mps'] <= 2:
        raise ValueError('The play area needs a walking lane on either side of the blockers')
    front, back = FRONT, FRONT + depth
    static = {'Actors': [], 'FilePath': BANC_WORK_PATH, 'PhiveHeader': {'PlacementGroups': []}}
    dynamic = {'Actors': [], 'FilePath': BANC_WORK_PATH}
    used, srts = identity((static, dynamic))
    native_size = [floor_model['ModelAabbMax'][axis] - floor_model['ModelAabbMin'][axis] for axis in 'XYZ']

    def tile(label, center, dimensions, rotation=(0., 0., 0.)):
        scale = [size / native for size, native in zip(dimensions, native_size, strict=True)]
        bounds = api.market_groups.bounds(floor_model, rotation, scale, [0., 0., 0.], api)
        position = [coord - (low + high) / 2
                    for coord, low, high in zip(center, bounds['min'], bounds['max'], strict=True)]
        place(static, FLOOR, AREA + label, position, list(rotation), scale, used, srts, api)

    across, along = width / 4, depth / 10
    height = WALL_PANEL_HEIGHT * WALL_COURSES
    for row in range(10):
        z = front + along * (row + .5)
        for column in range(4):
            x = -width / 2 + across * (column + .5)
            dimensions = [across + .01, .28, along + .01]
            tile(f'Floor/{row}/{column}', [x, floor_y - .14, z], dimensions)
            tile(f'Roof/{row}/{column}', [x, floor_y + height + .14, z], dimensions, (math.pi, 0., 0.))
        for course in range(WALL_COURSES):
            y = floor_y + WALL_PANEL_HEIGHT * (course + .5)
            for side in (-1, 1):
                tile(f'LongWall/{side}/{row}/{course}', [side * (width / 2 + .14), y, z],
                     [WALL_PANEL_HEIGHT + .02, .28, along + .01], (0., 0., side * math.pi / 2))
    for course in range(WALL_COURSES):
        y = floor_y + WALL_PANEL_HEIGHT * (course + .5)
        for column in range(4):
            x = -width / 2 + across * (column + .5)
            for name, z, angle in (('EntryWall', front - .14, math.pi / 2), ('BackWall', back + .14, -math.pi / 2)):
                tile(f'{name}/{column}/{course}', [x, y, z], [across + .01, .28, WALL_PANEL_HEIGHT + .02],
                     (angle, 0., 0.))

    blockers = []
    for index, (start_x, z) in enumerate(config['blockers']):
        if not -sweep <= start_x <= sweep or not front + 3 < z < back - 2:
            raise ValueError('The play area blocker starts outside its lane')
        blockers.append(place(dynamic, BLOCKER, f'{AREA}/Blocker/{index}', [start_x, floor_y + .02, z],
                              [0., 0., 0.], [1., 1., 1.], used, srts, api))
    exit_door = place(dynamic, EXIT, EXIT, [0., floor_y, front + .12],
                      [0., 0., 0.], [.85] * 3, used, srts, api)
    return static, dynamic, dict(depth_m=depth, width_m=width, height_m=height, wall_courses=WALL_COURSES,
                                side_clearance_m=side_clearance,
                                blockers=blockers, exit_door=exit_door)


def add(lake, config, shared, resource, raw, scene_path, banc_path, api, *, outdoor_dressing, hall_door_scale):
    from farore_well import START_POSITIONS, place_start
    from lake_details import place_points, point_template

    byml, fmt = api.byml, api.fmt
    maps = lake['maps']
    source_path = scene_path('Market_Child', 'Static')
    stock = byml.loads(raw(source_path))
    actors = {actor['Hash']: actor for actor in stock['Actors']}
    near, far = actors[12350508777170717537], actors[10895082013164983219]
    if (near['Gyaml'], far['Gyaml'], actors[BLOCKER_HASH]['Gyaml']) != (
            'Obj_Door_ShopBombBoring', 'Obj_HrlCity_Shop_Target_A_03', BLOCKER_SOURCE):
        raise ValueError('Unexpected stock bowling course reference')
    depth = abs(near['Translate'][0] - far['Translate'][0])
    floor_scene = scene_path('ShadowTemple', 'Dynamic')
    floor, = [a for a in byml.loads(raw(floor_scene))['Actors'] if a['Hash'] == FLOOR_HASH]
    if floor['Gyaml'] != FLOOR_SOURCE:
        raise ValueError('Unexpected play area floor reference')

    field_paths = [scene_path(FIELD, layer) for layer in ('Static', 'Dynamic')]
    field_static, field_dynamic = (byml.loads(maps[path]) for path in field_paths)
    child_door_id = api.windmill_elevator.fresh_id(DOOR_LABEL, set())
    door_id = api.windmill_elevator.fresh_id(f'{field_paths[1]}/{child_door_id}', set())
    door, = [a for a in field_dynamic['Actors'] if a['Hash'] == door_id and a['Gyaml'] == DOOR_PREVIEW]
    if door['Presence']['FlagName'] != flags.LOADED['D']:
        raise ValueError('The play area door must follow the pond build')
    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    models = add_actor_packs(maps, tables, config, resource, raw, api)
    for path, rows in tables.items():
        old_size = len(shared[path])
        shared[path] = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(shared[path]) - old_size)

    template = next(a for a in field_dynamic['Actors'] if a['Gyaml'] == 'StartPos' and a.get('Name') == 'EntrancePos')
    static, dynamic, report = make_room(config, depth, models[FLOOR_SOURCE], models[BLOCKER_SOURCE], api)
    fence = api.zstool.Sarc(maps[f'Pack/Actor/{pond_round.FENCE}.pack.zs'])
    fence_shape = byml.loads(fence.read(api.paths(pond_round.FENCE)['shape']))['AutoCalc']
    report['challenge'] = pond_round.place_objectives(static, dynamic, config['challenge'], report['width_m'],
                                                      FRONT, FRONT + depth, fence_shape, models[pond_round.DOOR],
                                                      raw, api)
    report['room_decorations'] = decorate_room(static, dynamic, config, models, api)
    report['decoration_donors'] = decoration_donors(raw, scene_path, api)
    module = pond_round.MODULE
    maps[module] = (talk.ASSETS / Path(module).name).read_bytes()
    resource.need(module, len(maps[module]) + 65536)
    starts = byml.loads(maps[START_POSITIONS])
    starts[AREA] = {}
    entry = [0., FLOOR_Y, 1.4]
    facing = [0., 0., 0.]
    start_id = place_start(starts[AREA], ARRIVAL, AREA + ARRIVAL, static, dynamic, entry, facing, api, template=template)
    starts[AREA][''] = dict(starts[AREA][ARRIVAL])
    maps.update({scene_path(AREA, 'Static'): byml.dumps(static), scene_path(AREA, 'Dynamic'): byml.dumps(dynamic)})

    entrance, outside, reward, face_host = place_entrance(field_static, field_dynamic, door, models, config['entrance'], api)
    doors, = [group['placements'] for group in outdoor_dressing if group['asset'] == 'LabDoorPreview']
    door_checks = place_door_checks(field_static, field_dynamic, field_paths[1], doors, models[DOOR_MODEL], api,
                                   hall_door_scale=hall_door_scale)
    host, = [a for a in actors.values() if a['Hash'] == HOST_HASH and a['Gyaml'] == HOST_SOURCE]
    entrance['host'].update(source_actor=host['Gyaml'], source_hash=HOST_HASH, source_scene=source_path, shape=HOST_SHAPE)
    return_id = place_start(starts[FIELD], RETURN, AREA + RETURN, field_static, field_dynamic,
                            outside, door['Rotate'], api)
    reward_id = place_start(starts[FIELD], PAYOUT_START, AREA + PAYOUT_START, field_static, field_dynamic,
                            reward, face_host, api)
    maps[field_paths[1]] = byml.dumps(field_dynamic)
    next(item for item in lake['report']['scenes'][FIELD] if item['path'] == field_paths[1])['added'] += 7 + len(door_checks)
    previous = len(maps[START_POSITIONS])
    shared[START_POSITIONS] = byml.dumps(starts)
    resource.need(START_POSITIONS, resource.get(START_POSITIONS) + len(shared[START_POSITIONS]) - previous)

    light = api.LIGHT_SCENE.format(AREA)
    checksum = byml.U32(zlib.crc32(AREA.encode()))
    lighting = {'Hash': checksum, 'GroupSetting': {'DoorLight': {
        'Hash': checksum, 'EnableGroupOffset': False, 'PlacementSetting': {}}}}
    lights = [dict(name=f'{AREA}_{index}', position=[x, 103.5, z])
              for index, (x, z) in enumerate((x, z) for x in (-3., 3.) for z in (0., 6., 12., 18., 24.))]
    lights.extend(dict(name=f'{LAMP}_{index}', position=[0., 106.6, z])
                  for index, z in enumerate(config['decoration_z']))
    place_points(lighting, ({'setting': POINT, 'lights': lights},), point_template(raw, api), raw, api)
    maps[POINT] = byml.dumps(dict(Name=AREA, Intensity=7.5, SourceRadius=.8, IsEnableExposure=False,
                                 IsUseColorTemperature=True, ColorTemperature=4300.))
    maps[light] = byml.dumps(lighting)
    resource.need(POINT, len(maps[POINT]) + 8192)
    resource.need(light, len(maps[light]) + 32768)
    banc = byml.loads(raw(banc_path(BANC_DONOR)))
    banc.update(Banc={'Main': BANC_WORK_PATH}, IsEnableBakeAO=False, IsEnableBakeLight=False,
                IsEnableBakeLightResource=False, IsEnableBakeTextureLOD=False, IsGenerateAutogenGameData=False,
                LocationalLightScenePlacement=fmt.work(light))
    maps[banc_path(AREA)] = byml.dumps(banc)
    original = raw(BANC_INFO)
    rows = byml.loads(original)
    donor, = [row for row in rows if row['__RowId'] == BANC_DONOR]
    rows.append(dict(donor, __RowId=AREA, BancMain=BANC_WORK_PATH))
    shared[BANC_INFO] = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
    resource.need(BANC_INFO, resource.get(BANC_INFO) + len(shared[BANC_INFO]) - len(original) + 8192)
    lake['report']['pond_play_area'] = dict(
        report, scene=AREA, entrance=entrance, door_checks=door_checks,
        prize=dict(flag=pond_prize.CLAIMED, minutes=pond_prize.MINUTES, bonus=pond_prize.BONUS,
                   capacity=pond_prize.CAPACITY),
        payout_start=dict(hash=reward_id, name=PAYOUT_START, position=reward, rotation=face_host),
        start=dict(hash=start_id, name=ARRIVAL, position=entry), return_start=dict(hash=return_id, name=RETURN, position=outside),
        blocker_donor=dict(scene=source_path, actor=BLOCKER_SOURCE, hash=BLOCKER_HASH),
        floor_donor=dict(scene=floor_scene, actor=FLOOR_SOURCE, hash=FLOOR_HASH,
                         collision='Box fitted to the native model bounds'))
