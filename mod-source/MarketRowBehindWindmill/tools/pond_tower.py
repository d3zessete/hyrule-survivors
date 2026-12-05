"""The roadside Silver Tower Longshot challenge."""
import math
from pathlib import Path
import zlib

import carpenter_flags as flags
import character_talk as talk
import fairy_waystone
import fortress_visit as logic
import pond_playarea as hall
import pond_prize as prize
import pond_round as round_flow
import waystone_travel as travel


AREA = 'LakeHyliaHousing_SilverTower'
WORK_PATH = f'Work/Banc/Scene/LakeHyliaHousing/{AREA}.bcett.json'
ARRIVAL = 'SilverTowerEntrance'
RETURN = 'SilverTowerReturn'
HOST = AREA + 'Kokiri'
HOST_SOURCE = 'Npc_Kokiri_007_Adult'
HOST_HASH = 13052790398441834829
HOST_SHAPE = 'Npc_Kokiri_MC_cct_Standing'
HOST_IDLE = 'Act_Normal_Wait'
EXIT = AREA + 'ExitDoor'
START = AREA + 'Start'
FINISH = AREA + 'Finish'
ACTIVE = AREA + 'Active'
BRICK = AREA + 'BrickPanel'
DARK_TILE = AREA + 'BlackTile'
CEILING = AREA + 'WoodCeiling'
TARGET = AREA + 'GrappleTarget'
COIN = AREA + 'Token'
COUNTER = AREA + 'Counter'
LONGSHOT = 'Item_Longshot'
STOCK_BRIDGE = 'Land_HrlField_DrawBridge_A_01'
STOCK_TARGET = 'Obj_HookShotTarget_A_01'
ORBIT_AI = f'AI/{TARGET}.root.ainb'
RAIL_MOTION_DONOR = 'AI/RailMoveObject_01.root.ainb'
RAIL_SPEED = 'Actor_RailLiftMoveSpeed'
RAIL_SPEED_TABLE = 'Component/Blackboard/BlackboardParamTable/RailLift.engine__component__BlackboardParamTable.bgyml'
RAIL_POINTS = 72
BEST = tuple(f'{AREA}_Best{part}' for part in ('Minutes', 'Seconds', 'Milliseconds'))
SAVED_BEST = tuple(zip(BEST, (prize.NO_RECORD, 0, 0)))
STOCK_COIN = 'Obj_RupeeToken_Silver'
STOCK_COUNTER = 'Obj_silverRupeeCounter_04'
STOCK_BRICK = 'Land_WaterTemple_DecoBrickWall_A_01'
STOCK_DARK_TILE = 'Land_ShadowTemple_BlackFade_B_02'
TOKEN_DONOR = 'Logic/Obj_SilverToken_GroupShadowTemple_Prefab_ce27.logic.module.ainb'
TOKEN_ROOT = 'AI/Obj_Rupee_Silver.root.ainb'
TOKEN_AI = f'AI/{COIN}.root.ainb'
PICKUP_FLAG_KEY = 'SilverTowerPickupFlag'
BLACKBOARD_TABLE = 'Component/Blackboard/BlackboardParamTable/{}.engine__component__BlackboardParamTable.bgyml'
MODULE = f'Logic/{AREA}.logic.module.ainb'
POINT = f'System/GameGraphics/LocationalLightPointSetting/{AREA}.game__gfx__LocationalLightPointSetting.bgyml'
COIN_NAMES = tuple(f'Silver{number:02d}' for number in range(1, 11))
PICKUP_FLAGS = tuple(f'{AREA}PickedUp{number:02d}' for number in range(1, 11))
ROUND_FLAGS = (ACTIVE, *PICKUP_FLAGS)
COUNTER_NAMES = ('SilverCounter1', 'SilverCounter2')
FINISH_REQUEST = 'TowerResult'
PACK_ACTORS = (HOST, EXIT, BRICK, DARK_TILE, CEILING, TARGET, COIN, COUNTER)
EVENT_DONORS = {
    talk.event_name(START): 'FaroreWindArrive',
    talk.event_name(FINISH): 'ForestTemple_SageOfForest_StartingElevator',
}
DONORS = {
    STOCK_BRICK: ('WaterTemple', 'Dynamic', 16814221437361620631),
    STOCK_DARK_TILE: ('ShadowTemple', 'Dynamic', 10728512139440631860),
    STOCK_BRIDGE: ('HyruleField_Child', 'Static', 10233645194156655880),
    STOCK_TARGET: ('WaterTemple', 'Dynamic', 11966735649748804106),
    HOST_SOURCE: ('KokiriForest_Adult', 'Static', HOST_HASH),
    STOCK_COIN: ('ShadowTemple', 'Static', 7172156376513844490),
    STOCK_COUNTER: ('ShadowTemple', 'Static', 2699463646692811448),
}
# The native pouch retains both eras' ammo. Bombs and Bombchus share a limit.
SUPPLIES = tuple((actor, f'PouchData.{actor}.StockNum', f'PouchContentMaxNum.{limit}')
                 for actor, limit in (
                     ('Item_DekuStick', 'DekuStick'), ('Item_DekuNut', 'DekuNut'),
                     ('Item_DekuSeed', 'DekuSeed'), ('Item_Arrow_Normal', 'Arrow'),
                     ('Item_Bomb', 'Bomb'), ('Item_Bombchu', 'Bomb'),
                 )) + (('', 'PlayerStatus.MP', 'PlayerStatus.MPMax'),)
BOMBCHU_OWNED = 'IsGet.Item_Bombchu'
TARGET_SECONDS = 45
INTRO_CARDS = ('Welcome', 'Tower', 'Hat', 'Prize')
HOST_CARDS = ('Best', *INTRO_CARDS, 'NeedLongshot', 'AlreadyTimed')
FINISH_CARDS = ('Result', 'Refilled', 'Full')
TEXT = {
    'en': ('Leave the Silver Tower?', 'Yes', 'No',
           'Bring the Longshot to play.', 'Finish your current timed challenge first.',
           f'Aim for the moving targets overhead.\nCollect all 10 crystals in under {TARGET_SECONDS} seconds.',
           'You collected all 10 crystals!\nTime  ', 'Try again', 'Leave',
           'Your ammunition and magic have been refilled.', 'Your supplies were full. You earned 5 rupees!'),
    'de': ('Den Silberturm verlassen?', 'Ja', 'Nein',
           'Zum Spielen brauchst du den Enterhaken.', 'Beende zuerst deine laufende Zeitprüfung.',
           f'Ziele auf die beweglichen Punkte an der Decke.\nSammle alle 10 Kristalle in unter {TARGET_SECONDS} Sekunden.',
           'Alle 10 Kristalle gesammelt!\nZeit  ', 'Noch mal', 'Verlassen',
           'Deine Munition und Magie sind aufgefüllt.', 'Deine Vorräte waren voll. Du erhältst 5 Rubine!'),
    'es': ('¿Salir de la Torre de Plata?', 'Sí', 'No',
           'Necesitas el gancho largo para jugar.', 'Termina primero tu desafío contrarreloj.',
           f'Apunta a los blancos móviles del techo.\nRecoge los 10 cristales en menos de {TARGET_SECONDS} segundos.',
           '¡Has recogido los 10 cristales!\nTiempo  ', 'Reintentar', 'Salir',
           'Tu munición y tu magia se han repuesto.', 'Ya tenías todo lleno. ¡Has ganado 5 rupias!'),
    'it': ('Uscire dalla Torre d’argento?', 'Sì', 'No',
           'Ti serve il rampino lungo per giocare.', 'Prima finisci la sfida a tempo in corso.',
           f'Mira ai bersagli mobili sul soffitto.\nRaccogli tutti e 10 i cristalli\nin meno di {TARGET_SECONDS} secondi.',
           'Hai raccolto tutti e 10 i cristalli!\nTempo  ', 'Riprova', 'Esci',
           'Munizioni e magia ripristinate.', 'Le scorte erano piene. Hai guadagnato 5 rupie!'),
    'fr': ('Quitter la tour d’argent ?', 'Oui', 'Non',
           'Il te faut le super grappin pour jouer.', 'Termine d’abord ton défi chronométré.',
           f'Vise les cibles mobiles au plafond.\nRamasse les 10 cristaux\nen moins de {TARGET_SECONDS} secondes.',
           'Tu as ramassé les 10 cristaux !\nTemps  ', 'Réessayer', 'Partir',
           'Tes munitions et ta magie ont été rechargées.', 'Tes réserves étaient pleines. Tu gagnes 5 rubis !'),
}

HOST_TEXT = {
    'en': ('Silver Tower Keeper', 'Your best time  ', (
        "So. Much. Field! It's time we Kokiri\nmingle a bit and start exploring.\nStarting with this tower over there.",
        "The carpenter messed up the scale a bit,\nbut it's bigger than it looks\nfrom the outside!",
        'I even managed to set up a small game\nin there. Check it out if you have time!',
        f'If you manage to collect all crystals\nin under {TARGET_SECONDS} seconds, I can refill\nall your things! For free!',
    ), ('All my things!', 'For free!', "Nah, I'm good.")),
    'de': ('Hüter des Silberturms', 'Deine Bestzeit  ', (
        'So. Viel. Feld! Wir Kokiri sollten\nunters Volk und etwas entdecken.\nFangen wir mit dem Turm da an.',
        'Der Zimmermann hat sich beim Maßstab\netwas vertan, aber innen ist der Turm\ngrößer, als er von außen aussieht!',
        'Ich habe drinnen sogar ein kleines\nSpiel eingerichtet. Schau vorbei,\nwenn du Zeit hast!',
        f'Sammelst du alle Kristalle in weniger\nals {TARGET_SECONDS} Sekunden, fülle ich dir\nalle Vorräte auf! Umsonst!',
    ), ('Alle meine Vorräte!', 'Umsonst!', 'Nein, danke.')),
    'es': ('Guardián de la Torre de Plata', 'Tu mejor tiempo  ', (
        '¡Cuánta. Campiña! Ya va siendo hora\nde que los kokiri salgamos a explorar.\nEmpecemos por esa torre.',
        'El carpintero se lió con las medidas,\n¡pero es más grande de lo que parece\ndesde fuera!',
        'Hasta he montado un jueguecito dentro.\n¡Échale un vistazo si tienes tiempo!',
        f'Si recoges todos los cristales en menos\nde {TARGET_SECONDS} segundos, ¡puedo reponer\ntodas tus cosas! ¡Gratis!',
    ), ('¡Todas mis cosas!', '¡Gratis!', 'No, gracias.')),
    'it': ('Custode della Torre d’argento', 'Il tuo tempo migliore  ', (
        'Quanto. Campo! È ora che noi Kokiri\nfacciamo conoscenze ed esploriamo.\nCominciamo da quella torre.',
        'Il falegname ha sbagliato un po’\nle misure, ma dentro è più grande\ndi quanto sembri da fuori!',
        'Sono persino riuscito a preparare\nun giochino lì dentro. Provalo\nse hai tempo!',
        f'Se raccogli tutti i cristalli in meno\ndi {TARGET_SECONDS} secondi, ti rifornisco di tutto!\nGratis!',
    ), ('Tutte le mie scorte!', 'Gratis!', 'No, grazie.')),
    'fr': ('Gardien de la tour d’argent', 'Ton meilleur temps  ', (
        'Que. De. Plaine ! Il est temps que\nles Kokiris voient du monde.\nCommençons par cette tour là-bas.',
        'Le charpentier a un peu raté\nles proportions, mais elle est plus\ngrande qu’elle n’en a l’air !',
        'J’ai même réussi à y installer\nun petit jeu. Viens voir si tu as\nun peu de temps !',
        f'Si tu ramasses tous les cristaux en\nmoins de {TARGET_SECONDS} secondes, je peux refaire\ntoutes tes réserves ! Gratuitement !',
    ), ('Toutes mes réserves !', 'Gratuitement !', 'Non, merci.')),
}


def host_name(language):
    return HOST_TEXT.get(language, HOST_TEXT['en'])[0]


def messages(language):
    leave, yes, no, need, timed, rules, result, retry, quit_, refilled, full = TEXT.get(language, TEXT['en'])
    _, best, intro, choices = HOST_TEXT.get(language, HOST_TEXT['en'])
    entry = dict(zip(INTRO_CARDS, intro, strict=True))
    entry.update({f'{index:04d}': label for index, label in enumerate(choices, 1)})
    entry.update(Best=round_flow.time_text(best, BEST), NeedLongshot=need, AlreadyTimed=timed)
    minute, second, ms = map(round_flow.time_tag, round_flow.TIMER_RESULTS)
    return {
        HOST: entry, EXIT: {'Prompt': leave, '0001': yes, '0002': no},
        START: {'Rules': rules}, FINISH: {
            'Result': result.encode('utf-8') + minute + b':' + second + b'.' + ms,
            'Refilled': refilled, 'Full': full, '0001': retry, '0002': quit_,
        },
    }


def set_active(event, name, value, following=None):
    return event.action(name, 'GameDataActor', 'EventTriggerSetGameDataBool',
                        {'GameDataName': ACTIVE, 'Index': -1, 'Value': value}, following)


def configure_host(chart):
    from evfl.util import make_index

    best, welcome, _, _, card, need, timed = chart.events
    event = travel.EventGraph(chart)
    need.data.nxt = timed.data.nxt = make_index(None)
    move = round_flow.change_scene(event, 'Enter', AREA, ARRIVAL, boot=talk.event_name(START))
    equipped = event.switch('HasLongshot', 'GameDataActor', 'EventQueryCheckIsGet',
                            {0: move, 1: need}, {'ActorName': LONGSHOT})
    yes = event.switch('TimerFree', round_flow.CLOCK, 'EventQueryMiniGameTimerIsCounting', {0: timed, 1: equipped})
    round_flow.choice(card, event, {0: yes, 1: yes}, labels=(1, 2, 3))
    chart.entry_points[0].main_event = make_index(prize.compared(event, 'HasBest', BEST[0], prize.NO_RECORD,
                                                                  {0: best, 1: welcome, 2: welcome}))


def configure_exit(chart):
    round_flow.system_speaker(chart)
    event = travel.EventGraph(chart)
    leave = round_flow.change_scene(event, 'Leave', hall.FIELD, RETURN)
    round_flow.choice(chart.events[0], event, {0: round_flow.stop_round(event, set_active(event, 'EndTower', False, leave))})


def configure_start(chart):
    from evfl.util import make_index

    round_flow.system_speaker(chart)
    rules, = chart.events
    event = travel.EventGraph(chart)
    rules.data.nxt = make_index(round_flow.start_round(event, set_active(event, 'StartTower', True)))
    fade = event.action('FadeIn', 'UISystemActor', 'EventEventFadeIn',
                        {'Color': 0, 'IsWaitEnd': True, 'IsNoPlayAnime': False, 'Length': 1}, rules)
    for index, flag in reversed(tuple(enumerate(PICKUP_FLAGS, 1))):
        fade = prize.flag_event(event, f'ResetCrystal{index:02d}', flag, False, fade)
    chart.entry_points[0].main_event = make_index(set_active(event, 'ResetTower', False, fade))


def needs_refill(event, name, supply, yes, no):
    item, stock, capacity = supply
    compare = event.switch(name, 'GameDataActor', 'EventQueryCompareGameDataInt',
                           {0: yes, 1: no}, {'GameDataA': stock, 'GameDataB': capacity, 'Operator': 4})
    if item == 'Item_Bombchu':
        return event.switch(name + 'Unlocked', 'GameDataActor', 'EventQueryIsGameDataBool',
                            {0: compare, 1: no}, {'GameDataName': BOMBCHU_OWNED, 'Index': -1})
    return compare


def rewards(event, refilled, full, result):
    from evfl.util import make_index

    refilled.data.nxt = full.data.nxt = make_index(result)
    refill_save = event.action('SaveRefill', 'GameSystemActor', 'EventTriggerRequestAutoSave', {}, refilled)
    fill = refill_save
    for index, supply in reversed(tuple(enumerate(SUPPLIES))):
        item, stock, capacity = supply
        if item:
            copy = event.action(f'Stock{index}', 'GameDataActor', 'EventTriggerCopyGameDataInt',
                                {'SrcGameDataName': capacity, 'DstGameDataName': stock,
                                 'SrcGameDataIndex': -1, 'DstGameDataIndex': -1}, fill)
            ready = event.action(f'WaitForStack{index}', 'EventSystemActor', 'EventWait',
                                 {'Frames': 1, 'IsWaitEnd': True}, copy)
            # Use the regular pouch action to register an ammo stack even if it was emptied.
            refill = event.action(f'EnsureStack{index}', 'PouchSystemActor', 'EventTriggerAddOrRemovePouchContent',
                                  {'Actor': item, 'Num': 1, 'IsEquipDIrect': False,
                                   'IsSetMessageTargetActorName': False, 'IsGetEvent': False}, ready)
        else:
            refill = event.action('RestoreMagic', 'Player_Event', 'EventTriggerPlayerHealMPMax', {}, fill)
        fill = needs_refill(event, f'FillSupply{index}', supply, refill, fill)
    full_save = event.action('SaveRupees', 'GameSystemActor', 'EventTriggerRequestAutoSave', {}, full)
    any_missing = event.action('PayRupees', 'PouchSystemActor', 'EventTriggerIncreaseRupee', {'Value': 5}, full_save)
    for index, supply in reversed(tuple(enumerate(SUPPLIES))):
        any_missing = needs_refill(event, f'CheckSupply{index}', supply, fill, any_missing)
    minutes, seconds, _ = round_flow.TIMER_RESULTS
    fast = prize.compared(event, 'UnderRewardTime', seconds, TARGET_SECONDS, {0: any_missing, 1: result, 2: result})
    return prize.compared(event, 'FirstMinute', minutes, 0, {0: result, 1: fast, 2: result})


def configure_finish(chart):
    from evfl.util import make_index

    round_flow.system_speaker(chart)
    result, refilled, full = chart.events
    event = travel.EventGraph(chart)
    replay = round_flow.change_scene(event, 'Retry', AREA, ARRIVAL, boot=talk.event_name(START))
    leave = round_flow.change_scene(event, 'Leave', hall.FIELD, RETURN)
    round_flow.choice(result, event, {0: replay, 1: leave})
    reward = rewards(event, refilled, full, result)
    save = event.action('SaveTowerRecord', 'GameSystemActor', 'EventTriggerRequestAutoSave', {}, reward)
    record = prize.personal_best(event, round_flow.TIMER_RESULTS, save, reward, best=BEST)
    finish = event.action('FinishSignal', 'UISystemActor', 'EventShowFinish',
                          {'IsWaitEnd': True, 'IsNewRecords': False, 'Type': 0, 'MiniGameType': 0}, record)
    stop = round_flow.stop_round(event, finish)
    chart.entry_points[0].main_event = make_index(set_active(event, 'EndTower', False, stop))


def compile_assets(romfs, destination):
    from ainb import AINB
    from build_row import fmt, zsmod, zstool
    from ferry_witches import SHIP_ACTOR

    hall.compile_door(EXIT, destination, ('Prompt',), configure_exit, check=True)
    talk.compile_assets(HOST, destination, talk.message_file(HOST), HOST_CARDS,
                        interaction=talk.interaction_graph(HOST, HOST, command=HOST_IDLE), configure=configure_host)
    for actor, cards, configure in (
        (START, ('Rules',), configure_start), (FINISH, FINISH_CARDS, configure_finish),
    ):
        talk.compile_assets(actor, destination, talk.message_file(actor), cards, configure=configure)
    compile_logic(romfs, destination)
    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')

    def stock_ai(actor, path):
        pack = (romfs / 'Pack/Actor' / f'{actor}.pack.zs').read_bytes()
        sarc = zstool.Sarc(zsmod.unzs(pack, dictionaries)[0])
        return AINB.from_binary(sarc.read(path)).as_dict()

    rail = stock_ai(SHIP_ACTOR, RAIL_MOTION_DONOR)
    mover, = [n for n in rail['Nodes'] if n['Name'] == 'ExecuteRailMoveObjectMotion']
    orbit = talk.graph(ORBIT_AI, 'Root')
    orbit['Blackboard'] = {'F32': rail['Blackboard']['F32']}
    orbit['Nodes'] = []
    move = logic.add_node(orbit, mover)
    move['Flags'] = ['Is Root Node']
    active, *_ = move['Parameters']['Inputs']['Bool']
    active.pop('Blackboard Index')
    active['Flags'] = ['Uses Default']

    crystal = stock_ai(STOCK_COIN, TOKEN_ROOT)
    writer = stock_ai('AgonyStoneReactArea', 'AI/AgonyStoneReactArea.root.ainb')['Nodes'][5]
    sensor = crystal['Nodes'][3]
    pickup = crystal['Nodes'][11]
    if (crystal['Nodes'][1]['Name'], writer['Name'], sensor['Plugs']['Child'][0]['Node Index'],
            pickup['Node Type']) != ('QueryRigidBodyEntityIsContactHit', 'OneShotSetNonStructGameDataBool',
                                      11, 'Element_Simultaneous'):
        raise ValueError('Unexpected stock Silver Crystal pickup action')
    crystal['Filename'] = Path(TOKEN_AI).stem
    crystal['Blackboard']['String'] = [
        {'Blackboard Index': 0, 'Name': PICKUP_FLAG_KEY, 'Notes': '',
         'Source File': fmt.work(BLACKBOARD_TABLE.format(COIN)), 'Inherit Mode': 'InheritFromRoot', 'Default Value': ''},
    ]
    record = logic.add_node(crystal, writer)
    name, = record['Parameters']['Inputs']['String']
    name.update({'Default Value': '', 'Flags': [], 'Blackboard Index': 0})
    pickup['Plugs']['Child'].insert(0, {'Name': '', 'Node Index': record['Node Index']})

    for path, graph in ((ORBIT_AI, orbit), (TOKEN_AI, crystal)):
        binary = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'{path} failed its round-trip check')
        (destination / Path(path).name).write_bytes(binary)


def compile_logic(romfs, destination):
    from ainb import AINB

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(round_flow.SIMPLE_DONOR)
    _, reader, both, _, _ = graph['Nodes']
    donor = read(TOKEN_DONOR)
    coin, request, counter = (donor['Nodes'][i] for i in (0, 2, 14))
    if [node['Name'] for node in (reader, both, coin, request, counter)] != [
        'HoldGameDataGetBoolSimple', 'OperateAND', 'ActorLogicSimpleActor', 'ActorLogicEventRequestActor',
        'ActorLogicRupeeCounter',
    ]:
        raise ValueError('Unexpected native silver-rupee logic templates')
    graph.update(Filename=Path(MODULE).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def instance(template, name):
        node = logic.add_node(graph, template)
        node['Properties']['String'][0]['Default Value'] = name
        node.update(Queries=[], Plugs={})
        for slot in node['Parameters']['Inputs']['Bool']:
            slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        return node

    flags_read = []
    for name in ROUND_FLAGS:
        flag = logic.add_node(graph, reader)
        flag['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        flag['Parameters']['Inputs']['String'][0]['Default Value'] = name
        flags_read.append(flag['Node Index'])
    active = (flags_read[0], 0)
    for name in COIN_NAMES:
        logic.bind_bool(instance(coin, name), 'Logic_Create', active)
    for name in COUNTER_NAMES:
        node = instance(counter, name)
        logic.bind_bool(node, 'Start', active)
        logic.bind_bool(node, 'TokenVisible', active)
    finished = logic.add_node(graph, both)
    slot = finished['Parameters']['Inputs']['Bool'][0]
    for key in ('Node Index', 'Output Index', 'Flags'):
        slot.pop(key, None)
    slot['Sources'] = [{'Node Index': index, 'Output Index': 0, 'Flags': []} for index in flags_read]
    finished['Queries'] = flags_read
    finished['Plugs']['Generic'] = [{'Node Index': active[0], 'Name': 'BoolMulti'}]
    finished['Parameters']['Outputs']['Bool'][1]['Is Output'] = True
    # Keep offering the finish while Link is airborne or another event is closing.
    logic.bind_bool(instance(request, FINISH_REQUEST), 'EventRequestTrigger', (finished['Node Index'], 1))
    binary = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Silver Tower logic failed its round-trip check')
    (destination / Path(MODULE).name).write_bytes(binary)


def grapple_pack(tables, resource, raw, api, radii):
    from ferry_witches import SHIP_PACK

    pack, _ = api.static_props.make(TARGET, STOCK_TARGET, STOCK_TARGET + '__Physical',
                                    tables, resource, raw, api, radii=radii, body_layer='GroundHighRes')
    path, archive = next(iter(pack.items()))
    archive = api.zstool.Sarc(archive)
    files = {name: archive.read(name) for name in archive.names()}
    p = api.paths(TARGET)
    target = api.zstool.Sarc(raw(f'Pack/Actor/{STOCK_TARGET}.pack.zs'))
    body = api.byml.loads(target.read(api.paths(STOCK_TARGET)['body']))
    body['MotionType'] = api.byml.loads(files[p['body']])['MotionType']
    files[p['body']] = api.byml.dumps(body)
    body_controller = api.byml.loads(files[p['body_controller']])
    unit, = body_controller['RigidBodyControllerUnitAry']
    unit['IsSkipTrackingWhenNoHit'] = False
    files[p['body_controller']] = api.byml.dumps(body_controller)
    controller = api.byml.loads(files[p['controller']])
    controller['AliasEntityList'] = [
        {'AliasEntity': 'Main', 'ControllerName': 'Body', 'IsCharacterController': False, 'RigidBodyName': 'Physical'},
    ]
    files[p['controller']] = api.byml.dumps(controller)
    actor = api.byml.loads(files[p['actor']])
    fairy_waystone.bind_root(TARGET, files, actor['Components'], resource, api)
    ship = api.zstool.Sarc(raw(SHIP_PACK))
    board = f'Component/Blackboard/BlackboardInfo/{TARGET}.engine__component__BlackboardInfo.bgyml'
    files[RAIL_SPEED_TABLE] = ship.read(RAIL_SPEED_TABLE)
    files[board] = api.byml.dumps({'BlackboardParamTables': [api.fmt.work(RAIL_SPEED_TABLE)]})
    actor['Components']['BlackboardRef'] = '?' + board
    resource.need(board, len(files[board]) + 8192)
    files[p['actor']] = api.byml.dumps(actor)
    pack[path] = api.zsmod.sarc_pack(files)
    resource.need(path, len(pack[path]) + 65536)
    return pack


def bridge_deck(model):
    # The lowered bridge's chains rise above its deck, behind the roof.
    lo, hi = (model['ModelAabb' + side] for side in ('Min', 'Max'))
    return {'min': [lo['X'], lo['Y'], 0.], 'max': [hi['X'], .05, 11.25]}


def add_packs(maps, tables, models, resource, raw, api):
    from encounters import clone_pack
    from lake_details import make_runtime_actor
    from lake_talk import make_speaker

    radii = {'calc': 60., 'display': 60., 'load': 80.}
    maps.update(hall.door_pack(EXIT, tables, resource, raw, api, radii, check=True))
    compiled = {path: (talk.ASSETS / Path(path).name).read_bytes()
                for path in (f'AI/{HOST}.root.ainb', talk.flow_path(HOST))}
    maps.update(make_speaker(HOST, HOST_SOURCE, HOST_SHAPE, HOST_IDLE, compiled, tables, resource, raw, api))
    bounds = {side: [models[STOCK_BRICK]['ModelAabb' + side.title()][axis] for axis in 'XYZ']
              for side in ('min', 'max')}
    pack, _, _ = make_runtime_actor(BRICK, STOCK_BRICK, None, tables, resource, raw, api, radii, slab_bounds=bounds)
    maps.update(pack)
    dark_tiles, _ = api.static_props.make(DARK_TILE, STOCK_DARK_TILE, None, tables, resource, raw, api, radii=radii)
    maps.update(dark_tiles)
    ceiling, _, _ = make_runtime_actor(CEILING, STOCK_BRIDGE, None, tables, resource, raw, api, radii,
                                      slab_bounds=bridge_deck(models[STOCK_BRIDGE]))
    maps.update(ceiling)
    maps.update(grapple_pack(tables, resource, raw, api, radii))

    def repeatable(source, components, param, private):
        components['ActorGameDataSetting'] = (
            '?Component/ActorGameDataSetting/BancResetNoItemWarp.game__component__ActorGameDataSetting.bgyml')

    def crystal(source, components, param, private):
        repeatable(source, components, param, private)
        private(f'AI/{source}.root.ainb', lambda _: (talk.ASSETS / Path(TOKEN_AI).name).read_bytes(), donor=TOKEN_ROOT)
        info_path = f'AI/AIInfo/{source}.engine__actor__AIInfo.bgyml'
        info = param(info_path, lambda obj: obj.update(RootAIRef=f'Work/AI/Root/{COIN}.root.ain'),
                     donor=components['AIInfoRef'][1:])
        components['AIInfoRef'] = '?' + info
        slot = {'BBKey': PICKUP_FLAG_KEY, 'InitValConverted': '', 'IsInstanceParam': True, 'IsRecord': False,
                'IsSafeParamForExternalTools': False, 'StringParamType': 'String128'}
        stock_table = BLACKBOARD_TABLE.format('Obj_Rupee_Silver')

        def pickup_table(data):
            data.clear()
            data['BlackboardParamStringArray'] = [slot]

        table = param(BLACKBOARD_TABLE.format(source), pickup_table, donor=stock_table)
        board = f'Component/Blackboard/BlackboardInfo/{source}.engine__component__BlackboardInfo.bgyml'
        private_board = param(board, lambda obj: obj['BlackboardParamTables'].append(api.fmt.work(table)),
                              donor=components['BlackboardRef'][1:])
        components['BlackboardRef'] = '?' + private_board

    for source, actor, edit in ((STOCK_COIN, COIN, crystal), (STOCK_COUNTER, COUNTER, repeatable)):
        path, data = clone_pack(source, resource, tables, raw, api, edit, name=actor)
        maps[path] = data

    for path in (*(talk.flow_path(actor) for actor in messages('en')), MODULE):
        maps[path] = (talk.ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(maps[path]) + (65536 if path == MODULE else 8192))


def make_room(config, models, api):
    from farore_well import identity
    from lake_details import place

    radius, height = config['radius_m'], config['height_m']
    sides, courses = config['wall_sides'], config['wall_courses']
    floor = hall.FLOOR_Y
    band_height = config['black_tile_height_m']
    if not 0 < radius < 8 or not 0 < band_height < height < 14 or sides < 8 or courses < 2:
        raise ValueError('Silver Tower dimensions exceed the playable layout')
    static = {'Actors': [], 'FilePath': WORK_PATH, 'PhiveHeader': {'PlacementGroups': []}}
    dynamic = {'Actors': [], 'FilePath': WORK_PATH}
    used, srts = identity((static, dynamic))

    def panel(actor, model, label, center, rotation, dimensions):
        bounds = models[model]
        native_dims = [bounds['ModelAabbMax'][axis] - bounds['ModelAabbMin'][axis] for axis in 'XYZ']
        scale = [size / native for size, native in zip(dimensions, native_dims, strict=True)]
        envelope = api.market_groups.bounds(bounds, rotation, scale, [0.] * 3, api)
        position = [center[index] - (envelope['min'][index] + envelope['max'][index]) / 2 for index in range(3)]
        place(static, actor, AREA + '/' + label, position, rotation, scale, used, srts, api)

    thickness = .34
    side_length = 2 * radius * math.tan(math.pi / sides)
    rise = height / courses
    for course in range(courses):
        y = floor + (course + .5) * rise
        for side in range(sides):
            angle = math.tau * side / sides
            outer = radius + thickness / 2
            panel(BRICK, STOCK_BRICK, f'Wall/{course}/{side}', [outer * math.sin(angle), y, outer * math.cos(angle)],
                  [0., angle + math.pi, 0.], [side_length + .10, rise + .025, thickness])

    dark = models[STOCK_DARK_TILE]
    native_width, native_height = (dark['ModelAabbMax'][axis] - dark['ModelAabbMin'][axis] for axis in 'XZ')
    tile_radius = radius - .04
    tile_width = 2 * tile_radius * math.tan(math.pi / sides) - .045
    for side in range(sides):
        angle = math.tau * side / sides
        place(static, DARK_TILE, f'{AREA}/BlackTile/{side}',
              [tile_radius * math.sin(angle), floor + height / 2, tile_radius * math.cos(angle)],
              [math.pi / 2, angle + math.pi, 0.], [tile_width / native_width, 1., band_height / native_height], used, srts, api)

    pitch = (2 * radius + .50) / 3
    for row in range(3):
        for column in range(3):
            x, z = (column - 1) * pitch, (row - 1) * pitch
            panel(hall.FLOOR, hall.FLOOR_SOURCE, f'Floor/{row}/{column}', [x, floor - .14, z], [0., 0., 0.],
                  [pitch + .025, .28, pitch + .025])
    underside = floor + height - .13
    deck = bridge_deck(models[STOCK_BRIDGE])
    lo, hi = deck['min'], deck['max']
    width = 2 * radius + .70
    scale = [width / (hi[0] - lo[0]), .42, width / (hi[2] - lo[2])]
    position = [-(lo[0] + hi[0]) * scale[0] / 2, underside - lo[1] * scale[1], -width / 2]
    ceiling = place(static, CEILING, CEILING, position, [0., 0., 0.], scale, used, srts, api)

    rings = config['grapple_rings']
    distances = [ring['radius_m'] for ring in rings]
    if (len(set(distances)) != 3 or len(rings) != 3
            or not all(0 < ring['degrees_per_second'] <= 10 for ring in rings)
            or not all(.65 < distance < radius - .8 for distance in distances)):
        raise ValueError('Silver Tower needs three distinct ceiling orbits clear of the walls')
    pivot = [0., underside - .10, 0.]

    def on_ring(distance, degrees, y):
        radians = math.radians(degrees)
        return [distance * math.cos(radians), y, -distance * math.sin(radians)]

    positions = [on_ring(distance, angle, floor + h)
                 for distance, angle, heights in config['crystal_tracks'] for h in heights]
    if (len(positions) != len(COIN_NAMES) or len({y for _, y, _ in positions}) != len(COIN_NAMES)
            or any(math.hypot(x, z) >= radius - .8 or not floor < y < underside - 2. for x, y, z in positions)):
        raise ValueError('Silver Tower needs ten reachable rupees at different heights')
    refs = []

    def objective(actor, name, position, rotation=(0., 0., 0.), scale=1.):
        item = place(static, actor, f'{AREA}/{name}', position, list(rotation), [scale] * 3, used, srts, api)
        placed = static['Actors'][-1]
        refs.append({'Id': name, 'Path': name, 'Reference': placed['Hash']})
        return item, placed

    grapples = []
    static['Rails'] = []
    for index, ring in enumerate(rings, 1):
        distance, phase, speed = (ring[key] for key in ('radius_m', 'phase_degrees', 'degrees_per_second'))
        # Keep native movers and their guide rails in the same placement layer.
        target = place(static, TARGET, f'{TARGET}/{index}', on_ring(distance, phase, pivot[1]),
                       [math.pi / 2, 0., 0.], [1., 1., 1.], used, srts, api)
        label = f'{AREA}/Orbit/{index}'
        rail = api.windmill_elevator.fresh_id(label, used)
        step = 360. / RAIL_POINTS
        chord = 2 * distance * math.sin(math.pi / RAIL_POINTS)
        # All chords on a ring cover the same angle and take the same time.
        meters_per_second = chord * speed / step
        points = [{'Gyaml': 'Guide', 'Hash': api.windmill_elevator.fresh_id(f'{label}/{sample}', used),
                   'Translate': on_ring(distance, phase + sample * step, pivot[1]),
                   'NextDistance': chord, 'PrevDistance': chord} for sample in range(RAIL_POINTS)]
        static['Rails'].append({'Gyaml': 'Guide', 'Name': 'Guide', 'Hash': rail, 'IsClosed': True, 'Points': points})
        static['Actors'][-1].update(Rails=[{'Dst': rail, 'Gyaml': 'Reference', 'Name': 'Reference'}],
                                    Dynamic={RAIL_SPEED: meters_per_second})
        grapples.append(dict(target, **ring, rail=int(rail), speed_mps=meters_per_second))

    coins = []
    for name, point, flag in zip(COIN_NAMES, positions, PICKUP_FLAGS, strict=True):
        item, crystal = objective(COIN, name, point, scale=1.13)
        crystal['Dynamic'] = {PICKUP_FLAG_KEY: flag}
        coins.append(dict(item, pickup_flag=flag))
    counters = []
    for index, (side, name) in enumerate(zip((-1, 1), COUNTER_NAMES, strict=True)):
        angle = side * math.pi * 3 / 4
        distance = radius - .08
        item, counter = objective(COUNTER, name, [math.sin(angle) * distance, floor, math.cos(angle) * distance],
                                  [0., angle + math.pi, 0.])
        group = coins[index::len(COUNTER_NAMES)]
        counter['Links'] = [{'Name': 'Reference', 'Gyaml': 'Reference', 'Src': counter['Hash'],
                             'Dst': api.byml.U64(coin['hash'])} for coin in group]
        counters.append(dict(item, coins=[coin['hash'] for coin in group]))
    finish, request = objective('EventRequestActor', FINISH_REQUEST, [0., floor, 0.])
    request['Dynamic'] = {'RequestEventName': talk.event_name(FINISH)}
    static['AiGroups'] = [{'Hash': api.windmill_elevator.fresh_id(AREA + '/Logic', used),
                           'Logic': logic.work_path(MODULE), 'References': refs}]

    exit_position = api.static_props.fit(models[hall.DOOR_MODEL], [0., -radius + .12], floor,
                                         [0., 0., 0.], [.82] * 3, api)
    exit_door = place(dynamic, EXIT, EXIT, exit_position, [0., 0., 0.], [.82] * 3, used, srts, api)
    return static, dynamic, dict(radius_m=radius, height_m=height, walls=sides, courses=courses,
                                 black_tile_band=dict(height_m=band_height, center_y=floor + height / 2, tiles=sides),
                                 ceiling=ceiling, grapple_targets=grapples,
                                 orbit=dict(center=pivot, ai=ORBIT_AI,
                                            points_per_rail=RAIL_POINTS, motion_donor=RAIL_MOTION_DONOR),
                                 coins=coins, counters=counters, finish_request=finish['hash'],
                                 exit_door=exit_door)


def add(lake, config, shared, resource, raw, scene_path, banc_path, api):
    from farore_well import START_POSITIONS, identity, place_start
    from lake_details import place, place_points, point_template

    byml, fmt = api.byml, api.fmt
    maps = lake['maps']
    donors = {}
    for name, (scene, layer, hash_) in DONORS.items():
        path = scene_path(scene, layer)
        anchor, = [actor for actor in byml.loads(raw(path))['Actors'] if actor['Hash'] == hash_]
        if anchor['Gyaml'] != name:
            raise ValueError(f'Unexpected Silver Tower donor {name}')
        donors[name] = dict(scene=path, hash=hash_)
    donors[STOCK_BRICK]['collision'] = 'Fitted stone-panel box'
    donors[STOCK_DARK_TILE]['collision'] = None
    donors[STOCK_BRIDGE]['collision'] = 'Fitted wooden deck box'
    donors[STOCK_TARGET]['collision'] = STOCK_TARGET + '__Physical (native Hookshot receiver)'
    donors[STOCK_COIN]['collision'] = 'Obj_RupeeToken_Silver player-only capsule'

    tables = {path: byml.loads(shared[path]) for path in (fmt.ACTORINFO, fmt.GAMEACTORINFO)}
    models = {row['__RowId']: row for row in tables[fmt.ACTORINFO]}
    add_packs(maps, tables, models, resource, raw, api)
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data

    old_starts = shared[START_POSITIONS]
    starts = byml.loads(old_starts)
    static, dynamic, report = make_room(config, models, api)
    field_paths = [scene_path(hall.FIELD, layer) for layer in ('Static', 'Dynamic')]
    field_static, field_dynamic = (byml.loads(maps[path]) for path in field_paths)
    template = next(a for a in field_dynamic['Actors'] if a['Gyaml'] == 'StartPos' and a.get('Name') == 'EntrancePos')
    starts[AREA] = {}
    arrival = [0., hall.FLOOR_Y, 3.0 - config['radius_m']]
    arrival_rotation = [0., math.pi, 0.]
    arrival_id = place_start(starts[AREA], ARRIVAL, AREA + ARRIVAL, static, dynamic, arrival,
                             arrival_rotation, api, template=template)
    starts[AREA][''] = dict(starts[AREA][ARRIVAL])
    maps.update({scene_path(AREA, 'Static'): byml.dumps(static), scene_path(AREA, 'Dynamic'): byml.dumps(dynamic)})

    host_config = config['roadside_host']
    outside = host_config['return_position']
    pos = host_config['position']
    heading = math.atan2(outside[0] - pos[0], outside[2] - pos[2])
    presence = {'FlagName': flags.LOADED['D'], 'IsCheckLazy': False, 'IsNegation': False}
    used, srts = identity((field_static, field_dynamic))
    host = place(field_dynamic, HOST, HOST, pos, [0., heading, 0.], [1.] * 3, used, srts, api)
    field_dynamic['Actors'][-1]['Presence'] = dict(presence)
    torch = place(field_dynamic, hall.DOOR_TORCH, HOST + '/Torch', host_config['torch_position'],
                  [0., heading, 0.], [.85] * 3, used, srts, api)
    field_dynamic['Actors'][-1]['Presence'] = dict(presence)
    return_id = place_start(starts[hall.FIELD], RETURN, AREA + RETURN, field_static, field_dynamic,
                            outside, [0., math.atan2(pos[0] - outside[0], pos[2] - outside[2]), 0.], api)
    shared[START_POSITIONS] = byml.dumps(starts)
    resource.need(START_POSITIONS, resource.get(START_POSITIONS) + len(shared[START_POSITIONS]) - len(old_starts))
    for scene, path, added in zip((field_static, field_dynamic), field_paths, (0, 3), strict=True):
        maps[path] = byml.dumps(scene)
        next(layer for layer in lake['report']['scenes'][hall.FIELD] if layer['path'] == path)['added'] += added

    checksum = byml.U32(zlib.crc32(AREA.encode()))
    light = api.LIGHT_SCENE.format(AREA)
    lighting = {'Hash': checksum, 'GroupSetting': {'DoorLight': {
        'Hash': checksum, 'EnableGroupOffset': False, 'PlacementSetting': {}}}}
    lights = [dict(name=f'{AREA}_{index}', position=position) for index, position in enumerate(
        ([x, hall.FLOOR_Y + y, z] for y in (2.6, 6.5, 9.)
         for x, z in ((-2.6, 0.), (2.6, 0.), (0., -2.6), (0., 2.6))))]
    place_points(lighting, ({'setting': POINT, 'lights': lights},), point_template(raw, api), raw, api)
    maps[POINT] = byml.dumps(dict(Name=AREA, Intensity=6.5, SourceRadius=.65, IsEnableExposure=False,
                                 IsUseColorTemperature=True, ColorTemperature=4500.))
    maps[light] = byml.dumps(lighting)
    resource.need(POINT, len(maps[POINT]) + 8192)
    resource.need(light, len(maps[light]) + 32768)
    banc = byml.loads(raw(banc_path(hall.BANC_DONOR)))
    banc.update(Banc={'Main': WORK_PATH}, IsEnableBakeAO=False, IsEnableBakeLight=False,
                IsEnableBakeLightResource=False, IsEnableBakeTextureLOD=False, IsGenerateAutogenGameData=False,
                LocationalLightScenePlacement=fmt.work(light))
    maps[banc_path(AREA)] = byml.dumps(banc)
    old_registry = shared[hall.BANC_INFO]
    rows = byml.loads(old_registry)
    donor, = [row for row in rows if row['__RowId'] == hall.BANC_DONOR]
    rows.append(dict(donor, __RowId=AREA, BancMain=WORK_PATH))
    shared[hall.BANC_INFO] = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
    resource.need(hall.BANC_INFO, resource.get(hall.BANC_INFO) + len(shared[hall.BANC_INFO]) - len(old_registry) + 8192)
    lake['report']['silver_tower'] = dict(report, scene=AREA, logic=MODULE, donors=donors,
                                          entrance=dict(host=host, torch=torch, presence=presence),
                                          start=dict(hash=arrival_id, name=ARRIVAL, position=arrival, rotation=arrival_rotation),
                                          return_start=dict(hash=return_id, name=RETURN, position=outside))
