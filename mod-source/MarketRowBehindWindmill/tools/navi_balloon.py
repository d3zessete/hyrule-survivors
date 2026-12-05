"""Use the game's ambient Navi message queue for the mod's reactions."""
import struct
from pathlib import Path

import carpenter_flags as game_flags
import character_dialogue as dialogue
import character_talk as talk
import fortress_visit as logic
from housing_localization import ENEMY_NAMES, NPC_NAMES, plain_name


CHAT = 'EventFlowMsg/NaviChat.msbt'
PACK = 'Pack/NaviBallonMess.pack.zs'
REGISTRY = 'GameParameter/NaviMgrGlobalParam/GlobalGameParameterTable.game__navi__NaviMgrGlobalParam.bgyml'
PARAM = 'Game/NaviBalloonMessageParam/{}.game__navi__NaviBalloonMessageParam.bgyml'
PILLAR = PARAM.format('Kakariko112')
NATIVE_TRIGGER = 'Logic/BottomOfTheWell_Level_Room_01_Prefab_d905.logic.module.ainb'
NATIVE_ACTION = 'Kokko.action.getangry.module'
ANCHOR = 'NaviCommentAnchor'
DARK_LINK_AI = 'Enemy_MiddleBoss_DarkLink_PostSensorUtility.utility.postsensor.root.ainb'
MEG_AI = 'Enemy_MiddleBoss_Poe_Meg.utility.nocalcskip.root.ainb'
NAMES = ('TempleArrival', 'EchoCreated', 'HallArrival', 'HammerStart',
         'AdultDeku', 'DarkLinkHit', 'MegBattle', 'KakarikoBuilt', 'LakeBuilt')
STALCHILDREN = 'Stalchildren'
FIX_SEAL = 'FixSeal'
INDICES = {**dict(zip(NAMES, range(503, 512), strict=True)), STALCHILDREN: 502, FIX_SEAL: 501}
COMBAT_MESSAGES = {'EchoCreated', 'HammerStart', 'AdultDeku', 'DarkLinkHit', 'MegBattle', STALCHILDREN}
SEAL_LINE = {
    'en': 'Fix the loose seal!', 'de': 'Erneuere das brüchige Siegel!', 'fr': 'Répare le sceau qui faiblit !',
    'es': '¡Repara el sello debilitado!', 'it': 'Ripara il sigillo indebolito!',
    'nl': 'Herstel het verzwakte zegel!', 'pl': 'Napraw osłabioną pieczęć!',
    'pt': 'Repare o selo enfraquecido!', 'ru': 'Восстанови ослабевшую печать!',
    'ja': '弱まった封印を直して！', 'ko': '약해진 봉인을 고쳐!', 'CNzh': '修好松动的封印！', 'TWzh': '修好鬆動的封印！',
}
SPIN_ATTACK = {
    'en': 'SPIN ATTACK!', 'de': 'WIRBELATTACKE!', 'fr': 'ATTAQUE CIRCULAIRE !',
    'es': '¡ATAQUE CIRCULAR!', 'it': 'ATTACCO ROTANTE!', 'nl': 'DRAAIAANVAL!',
    'pl': 'ATAK OBROTOWY!', 'pt': 'ATAQUE GIRATÓRIO!', 'ru': 'АТАКА С ВРАЩЕНИЕМ!',
    'ja': '回転斬り！', 'ko': '회전베기!', 'CNzh': '回旋斩！', 'TWzh': '迴旋斬！',
}
SCENES = ('TempleArrival', 'HallArrival', 'AdultDeku', 'KakarikoBuilt', 'LakeBuilt')
MODULES = {key: f'Logic/HousingNavi_{key}.logic.module.ainb' for key in SCENES}
LINES = {
    'en': ('So this is the Temple of Light', "The sage heard you!", 'He built all this in one day?!',
           'SMASH EVERYTHING!', 'Oh {deku}, I miss you.', "Don't hurt yourself...", 'Oh hey {meg}!',
           "Let's visit the new buildings!", 'Living lakeside style!'),
    'de': ('Das ist also der Lichttempel!', 'Dein Ruf wurde erhört!', 'Das hat er alles an einem Tag gebaut?!',
           'MACH ALLES PLATT!', 'Ach, {deku}, ich vermisse dich.', 'Tu dir nicht selbst weh…', 'Oh, hallo {meg}!',
           'Schauen wir uns die neuen Gebäude an!', 'So lebt man am See!'),
    'fr': ('Alors, voici le temple de la Lumière !', 'Ton appel a été entendu !', 'Il a construit tout ça en un jour ?!',
           'CASSE TOUT !', 'Oh, {deku}, tu me manques.', 'Ne te fais pas mal…', 'Oh, salut {meg} !',
           'Allons voir les nouveaux bâtiments !', 'La belle vie au bord du lac !'),
    'es': ('¡Así que este es el Templo de la Luz!', '¡Tu llamada ha sido escuchada!', '¡¿Construyó todo esto en un día?!',
           '¡ROMPE TODO!', 'Ay, {deku}, te echo de menos.', 'No te hagas daño…', '¡Ah, hola, {meg}!',
           '¡Visitemos los edificios nuevos!', '¡Así se vive junto al lago!'),
    'it': ('Ecco il Tempio della Luce!', 'La tua chiamata è stata ascoltata!', 'Ha costruito tutto questo in un giorno?!',
           'SPACCA TUTTO!', 'Oh, {deku}, mi manchi.', 'Non farti male…', 'Oh, ciao, {meg}!',
           'Andiamo a vedere i nuovi edifici!', 'Che vita, in riva al lago!'),
    'nl': ('Dus dit is de Tempel van het Licht!', 'Je roep is gehoord!', 'Heeft hij dit allemaal in één dag gebouwd?!',
           'SLA ALLES KAPOT!', 'Ach, {deku}, ik mis je.', 'Doe jezelf geen pijn…', 'O, hoi {meg}!',
           'Laten we de nieuwe gebouwen bekijken!', 'Zo leef je aan het meer!'),
    'pl': ('A więc to jest Świątynia Światła!', 'Twoje wołanie zostało usłyszane!', 'Zbudował to wszystko w jeden dzień?!',
           'ROZWAL WSZYSTKO!', 'Och, {deku}, tęsknię za tobą.', 'Nie zrób sobie krzywdy…', 'O, cześć, {meg}!',
           'Odwiedźmy nowe budynki!', 'Tak się mieszka nad jeziorem!'),
    'pt': ('Então este é o Templo da Luz!', 'Seu chamado foi ouvido!', 'Ele construiu tudo isso em um dia?!',
           'QUEBRE TUDO!', 'Ah, {deku}, sinto sua falta.', 'Não se machuque…', 'Ah, oi, {meg}!',
           'Vamos visitar os prédios novos!', 'Isso é que é viver à beira do lago!'),
    'ru': ('Так вот он, Храм Света!', 'Твой зов услышали!', 'Он построил всё это за один день?!',
           'КРУШИ ВСЁ!', 'Ах, {deku}, я скучаю по тебе.', 'Не порань себя…', 'О, привет, {meg}!',
           'Заглянем в новые здания!', 'Вот это жизнь у озера!'),
    'ja': ('ここが光の神殿なのね！', '声が届いたね！', 'これを一日で建てちゃったの！？',
           'ぜんぶ壊しちゃえ！', '{deku}、会いたいな。', '自分を傷つけないでね…', 'あっ、{meg}だ！',
           '新しい建物を見に行こう！', '湖のそばで暮らすっていいね！'),
    'ko': ('여기가 빛의 신전이구나!', '네 부름이 닿았어!', '이걸 하루 만에 지었다고?!',
           '전부 부숴 버려!', '{deku}, 보고 싶어요.', '너 자신을 다치게 하진 마…', '어, {meg} 안녕!',
           '새 건물들을 보러 가자!', '호숫가에서 사는 기분이 이런 거구나!'),
    'CNzh': ('原来这里就是光之神殿！', '贤者听到你的呼唤了！', '他一天就盖好了这些？！',
             '全部砸烂！', '啊，{deku}，我好想你。', '别伤到自己……', '咦，{meg}，你好！',
             '我们去看看新建筑吧！', '这就是湖畔生活！'),
    'TWzh': ('原來這裡就是光之神殿！', '賢者聽到你的呼喚了！', '他一天就蓋好了這些？！',
             '全部砸爛！', '啊，{deku}，我好想你。', '別傷到自己……', '咦，{meg}，你好！',
             '我們去看看新建築吧！', '這就是湖畔生活！'),
}


def label(key):
    return 'HousingNavi_' + key


def read_flag(key):
    return f'HavePlayedNaviBalloonMessage.type{INDICES[key]:03}'


def messages(files, locale):
    from housing_localization import GHOSTS

    def native(table, entry):
        labels, texts, *_ = dialogue.message_index(files[table])
        return plain_name(texts[labels[entry]])

    tree = native(NPC_NAMES, 'Land_Kokiri_DekuTree_A_01_Name')
    meg = native(ENEMY_NAMES, GHOSTS[0] + '_Name').partition(',')[0]
    titles = {'JPja': '長女', 'KRko': '첫째 ', 'TWzh': '大姊', 'CNzh': '大姐'}
    meg = meg.removeprefix(titles.get(locale, ''))
    lines = LINES[locale] if locale in LINES else LINES[locale[2:]]
    existing = {label(key): line.format(deku=tree, meg=meg) for key, line in zip(NAMES, lines, strict=True)}
    return {**existing, label(STALCHILDREN): SPIN_ATTACK.get(locale, SPIN_ATTACK.get(locale[2:], SPIN_ATTACK['en'])),
            label(FIX_SEAL): SEAL_LINE.get(locale, SEAL_LINE.get(locale[2:], SEAL_LINE['en']))}


def update_registry(binary, paths, api):
    """Populate unused entries in the native typeNNN BYML hash table."""
    _, key_table, old_strings, root = struct.unpack_from('<HIII', binary, 2)
    reader = api.byml._Reader(binary)
    keys = reader.table(key_table)
    fields = {keys[reader.u24(p)]: p for p in range(root + 4, root + 4 + 8 * reader.u24(root + 1), 8)}
    pointer = fields['BalloonMessageParamList']
    at, = struct.unpack_from('<I', binary, pointer + 4)
    count = reader.u24(at + 1)
    start = at + 4
    if (set(fields) != {'BalloonMessageParamList', 'IntervalTime'} or binary[root] != 0xc1
            or binary[pointer + 3] != 0x20 or binary[at] != 0x20 or count != 512
            or binary[fields['IntervalTime'] + 3] != 0xd2
            or binary[start + 8 * count:start + 9 * count] != b'\xa0' * count):
        raise ValueError('Unexpected Navi balloon registry layout')
    old = reader.table(old_strings)
    work = {game_flags.name_hash(f'type{INDICES[key]:03}'): api.fmt.work(path) for key, path in paths.items()}
    entries = dict(struct.iter_unpack('<II', binary[start:start + 8 * count]))
    if len(entries) != count or any(key not in entries or old[entries[key]] for key in work):
        raise ValueError('Expected unused native Navi balloon slots')
    table, index = api.byml._table(set(old) | set(work.values()))
    updated = bytearray(binary)
    updated.extend(b'\0' * (-len(updated) % 4))
    struct.pack_into('<I', updated, 8, len(updated))
    updated.extend(table)
    for i, (key, ordinal) in enumerate(entries.items()):
        struct.pack_into('<I', updated, start + 8 * i + 4, index[work.get(key, old[ordinal])])
    return bytes(updated)


def add_parameters(maps, resource, raw, api):
    native = raw(PACK)
    sarc = api.zstool.Sarc(native)
    files = {path: sarc.read(path) for path in sarc.names()}
    donor = api.byml.loads(files[PILLAR])
    paths = {key: PARAM.format(label(key)) for key in INDICES}
    for key, path in paths.items():
        combat = key in COMBAT_MESSAGES
        data = dict(donor, Name=label(key), LabelList=[{'Label': label(key), 'Proportion': 1}],
                    IsNotRequestInCombat=not combat, IsDisplayDuringAttention=combat,
                    IsSetReadFlagIfNoRequest=False, IsSetReadFlagIfDestruction=False)
        if combat:
            data.update(IsCancelAtEnemyAttention=False, IsIgnoreInterval=True)
        if key == FIX_SEAL:
            data['IsIgnoreInterval'] = True
        files[path] = api.byml.dumps(data)
        resource.need(path, max(resource.get(PILLAR), len(files[path])) + 4096)
    registry = raw(REGISTRY)
    for path, before, after in ((PACK, native, api.zsmod.sarc_pack(files, like=native)),
                                (REGISTRY, registry, update_registry(registry, paths, api))):
        maps[path] = after
        resource.need(path, max(len(after), resource.get(path) + len(after) - len(before)) + 8192)


def logic_request(graph, romfs, key, condition):
    from ainb import AINB

    native = AINB.from_binary((romfs / NATIVE_TRIGGER).read_bytes()).as_dict()
    template, = [node for node in native['Nodes'] if node['Name'] == 'TriggerNaviRequestBallonMessage']
    node = logic.add_node(graph, template)
    node.update(Queries=[], Plugs={})
    node['Parameters']['Inputs']['Int'][0]['Default Value'] = INDICES[key]
    node['Parameters']['Inputs']['Bool'][0].update({'Node Index': -1, 'Flags': ['Uses Default']})
    logic.bind_bool(node, 'IsDrive', condition)


def compile_scenes(romfs, destination):
    from ainb import AINB
    import light_temple_puzzle as puzzle
    from waystone_travel import ERA

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    donor = read(puzzle.SPIRIT_RELAY)
    wall = read(puzzle.SPIRIT_WALL)['Nodes']
    both, either, delay = donor['Nodes'][2], wall[9], wall[13]
    flag = wall[0]
    for key, path in MODULES.items():
        graph = dict(donor, Filename=Path(path).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

        def get(name):
            node = logic.add_node(graph, flag)
            node['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
            node['Parameters']['Inputs']['String'][0]['Default Value'] = name
            return node['Node Index'], 0

        def combine(template, a, b, output='True'):
            node = logic.add_node(graph, template)
            slot = node['Parameters']['Inputs']['Bool'][0]
            for field in ('Node Index', 'Output Index', 'Flags'):
                slot.pop(field, None)
            slot['Sources'] = [{'Node Index': i, 'Output Index': port, 'Flags': []} for i, port in (a, b)]
            node['Queries'] = list(dict.fromkeys(i for i, _ in (a, b)))
            node['Plugs'] = {'Generic': [{'Node Index': a[0], 'Name': 'BoolMulti'}]}
            index, value = next((i, v) for i, v in enumerate(node['Parameters']['Outputs']['Bool'])
                                if v['Name'] == output)
            value['Is Output'] = True
            return node['Node Index'], index

        seen = get(read_flag(key))
        wants_comment = combine(both, seen, seen, output='False')
        if key == 'AdultDeku':
            child = get(ERA)
            adult = combine(both, child, child, output='False')
            wants_comment = combine(both, wants_comment, adult)
        if key in ('KakarikoBuilt', 'LakeBuilt'):
            site = 'kakariko' if key == 'KakarikoBuilt' else 'lake'
            first, second = (get(game_flags.LOADED[project]) for project in game_flags.SITES[site])
            built = combine(either, first, second)
            wants_comment = combine(both, wants_comment, built)

        anchor = logic.add_node(graph, donor['Nodes'][1])
        anchor.update(Queries=[], Plugs={})
        anchor['Properties']['String'][0]['Default Value'] = ANCHOR
        for slot in anchor['Parameters']['Inputs']['Bool']:
            slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        port, alive = next((i, v) for i, v in enumerate(anchor['Parameters']['Outputs']['Bool'])
                           if v['Name'] == 'Logic_Alive')
        alive['Is Output'] = True
        wants_comment = combine(both, wants_comment, (anchor['Node Index'], port))
        wait = logic.add_node(graph, delay)
        wait.update(Queries=[], Plugs={})
        wait['Parameters']['Inputs']['Bool'][0]['Node Index'] = -1
        wait['Parameters']['Inputs']['Float'][0]['Default Value'] = 40.
        logic.bind_bool(wait, 'Bool', wants_comment)
        wait['Parameters']['Outputs']['Bool'][0]['Is Output'] = True
        logic_request(graph, romfs, key, (wait['Node Index'], 0))
        data = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(data).to_binary() != data:
            raise ValueError(f'{path} failed its round trip')
        (destination / Path(path).name).write_bytes(data)


def add_scenes(village, lake, resource, raw, scene_path, api):
    from adult_world import FIELD, KAKARIKO
    from community_hall import AREA, ARRIVAL as HALL_START
    from farore_well import identity
    from lake_details import place
    from light_temple import AREAS, ARRIVAL as TEMPLE_START
    from pedestal_quest import DEKU

    cauldron = lake['report']['light_temple']['cauldron']
    settings = (((lake,), AREAS[:1], 'TempleArrival', 'StartPos', TEMPLE_START),
                ((lake,), (AREA,), 'HallArrival', 'StartPos', HALL_START),
                ((village, lake), (DEKU,), 'AdultDeku', 'StartPos', 'Entrance'),
                ((village,), KAKARIKO, 'KakarikoBuilt', 'StartPos', 'HitTargetStartPos'),
                ((lake,), (FIELD,), 'LakeBuilt', cauldron['actor'], None))
    for editions, areas, key, donor, name in settings:
        module = MODULES[key]
        binary = (talk.ASSETS / Path(module).name).read_bytes()
        resource.need(module, len(binary) + 65536)
        for edition in editions:
            maps = edition['maps']
            maps[module] = binary
            for area in areas:
                static = scene_path(area, 'Static')
                dynamic = scene_path(area, 'Dynamic')
                scene = api.byml.loads(maps[static] if static in maps else raw(static))
                movement = api.byml.loads(maps[dynamic] if dynamic in maps else raw(dynamic))
                source, = [a for a in movement['Actors'] if a['Gyaml'] == donor and a.get('Name') == name
                           and (key != 'LakeBuilt' or a['Hash'] == cauldron['hash'])]
                used, srts = identity((scene, movement))
                anchor = place(scene, 'DestinationAnchor', f'{area}/{ANCHOR}', source['Translate'], [0.] * 3,
                               [1.] * 3, used, srts, api)
                groups = scene.setdefault('AiGroups', [])
                id_ = api.windmill_elevator.fresh_id(f'{area}/{label(key)}', used)
                groups.append({'Hash': id_, 'Logic': logic.work_path(module), 'References': [
                    {'Id': ANCHOR, 'Path': ANCHOR, 'Reference': api.byml.U64(anchor['hash'])}]})
                groups.sort(key=lambda group: group['Hash'])
                maps[static] = api.byml.dumps(scene)


def ai_request(graph, key):
    return graph.native(NATIVE_ACTION, 'OneShotNaviRequestBallonMessage', Index=INDICES[key])


def once(graph, key):
    already_played = graph.add('UserDefined', 'ExecuteGenericSetResultSuccess')
    return graph.select(graph.read(read_flag(key)), already_played, ai_request(graph, key))


def compile_battles(destination, common, boss_packs):
    from ainb import AINB
    from encounters import DARK_LINK, MEG, PRIVATE
    from light_temple_echo import Graph

    for pack, donor, key, source in zip(boss_packs, (DARK_LINK_AI, MEG_AI), ('DarkLinkHit', 'MegBattle'),
                                        (DARK_LINK, MEG), strict=True):
        data = AINB.from_binary(pack.read('AI/' + donor)).as_dict()
        file = donor.replace(source, PRIVATE[source])
        data['Filename'] = Path(file).stem
        data['Blackboard'] = data['Blackboard'] or {'F32': []}
        graph = Graph(data, common)
        command, = data['Commands']
        original = graph.nodes[command['Root Node Index']]
        if key == 'DarkLinkHit':
            hit = graph.native('Enemy_BubbleBase.action.root', 'QueryLifeIsExternalDamaged')
            branch = graph.select(hit, once(graph, key), graph.dummy())
        else:
            # Match the stock Meg utility's battle verb. A new fight gets one greeting.
            battle = graph.nodes[original['Parameters']['Inputs']['Bool'][0]['Node Index']]
            if battle['Name'] != 'QueryBSAIsBrainVerbAttribute':
                raise ValueError('Unexpected native Meg battle condition')
            child = graph.native('Obj_Fairy_RoamFreeMove.actionseq.root', 'QueryIsChildhood')
            queue = graph.sequence(graph.write(read_flag(key), False), ai_request(graph, key))
            idle = graph.add('UserDefined', 'ExecuteGenericSetResultNone')
            once_in_battle = graph.add('Element_SplitTiming', props={'Int': [talk.prop('ChildStateSyncPolicy', 0)]})
            once_in_battle['Plugs'] = {'Child': [{'Node Index': n['Node Index'], 'Name': phase}
                                                for n, phase in ((queue, 'Enter'), (idle, 'Update'),
                                                                 (graph.dummy(), 'Leave'))]}
            branch = graph.select(child, graph.select(battle, once_in_battle, graph.dummy()), graph.dummy())
        wrapper = graph.parallel(original, branch)
        original['Flags'].remove('Is Root Node')
        wrapper['Flags'].append('Is Root Node')
        command['Root Node Index'] = wrapper['Node Index']
        (destination / file).write_bytes(graph.binary())


def compile_assets(romfs, destination):
    import build_row as api

    dictionaries = api.zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')

    def pack(path):
        return api.zstool.Sarc(api.zsmod.unzs((romfs / path).read_bytes(), dictionaries)[0])

    common = pack('Pack/AI.Global.Product.111.pack.zs')
    bosses = [pack(f'Pack/Actor/{name}.pack.zs') for name in ('Enemy_MiddleBoss_DarkLink', 'Enemy_MiddleBoss_Poe_Meg')]
    compile_scenes(romfs, destination)
    compile_battles(destination, common, bosses)
