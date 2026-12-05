"""Temple witnesses with one age-specific dialogue card per conversation."""
from dataclasses import dataclass
from functools import partial
import math

import character_dialogue as dialogue
import character_talk as talk
import fortress_visit
import light_temple_puzzle as puzzle
import pond_round
import waystone_travel as travel


FORTRESS = 'Banc/GerudoFortress/GerudoFortress_Adult_Static.bcett.byml.zs'
DOMAIN = 'Banc/ZoraDomain/ZoraDomain_Adult_Static.bcett.byml.zs'
FOUNTAIN = 'Banc/ZoraFountain/ZoraFountain_Adult_Static.bcett.byml.zs'
CITY = 'Banc/GoronCity/GoronCity_Adult_Static.bcett.byml.zs'
FOREST = 'Banc/KokiriForest/KokiriForest_Child_Static.bcett.byml.zs'
LOST_WOODS = 'Banc/LostWood/LostWood_Child_Static.bcett.byml.zs'
IDLE = 'Act_Normal_Wait'
GERUDO_SHAPE = 'Npc_Gerudo_GEN_cct_Standing'
GERUDO_SPEAR = 'Npc_Equipment_005'
ZORA_SHAPE = 'Npc_Zora_ZN_cct_Standing'
KING_SHAPE = 'Npc_Zora_ZU_KingZora__KingBody'
GORON_SHAPE = 'Npc_Goron_GON_cct_Standing'
GORON_SHOPKEEPER = 'LightTemple_GoronMemory011_Shop'
KOKIRI_SHAPES = tuple(f'Npc_Kokiri_{kind}_cct_Standing' for kind in ('MC', 'WC'))
DEKU_SPROUT = 'LightTemple_KokiriMemorySprout'
CHOICES = (91, 92)
ONE_HEART = 4
SUPPLY_HOLD_FRAMES = 55
CAMERA_RETURN_FRAMES = 10
# Keep the hidden event starter alive through the camera return.
WITNESS_DELETE_FRAMES = SUPPLY_HOLD_FRAMES + CAMERA_RETURN_FRAMES + 5
MENU = {
    'en': ('That sounds familiar.', 'Expose the false memory.'),
    'de': ('Das kommt mir bekannt vor.', 'Falsche Erinnerung entlarven.'),
    'fr': ('Ça me dit quelque chose.', 'Dénoncer le faux souvenir.'),
    'es': ('Eso me suena.', 'Desenmascarar el recuerdo falso.'),
    'it': ('Mi suona familiare.', 'Smaschera il falso ricordo.'),
}


@dataclass(frozen=True)
class Witness:
    actor: str
    source_actor: str
    source_scene: str
    source_hash: int
    shape: str
    child: str | None
    adult: str | None
    speaker: str | None = None
    idle: str = IDLE
    false_memory: tuple[str | None, str, str] | None = None
    talked_flag: str | None = None
    model_donor: tuple[str, int] | None = None
    equipment: str | None = None

    def card(self, age):
        return self.child if age == 'Child' else self.adult

    def is_false(self, age):
        return self.false_memory is not None and self.false_memory[0] in (None, age)


def message_id(actor, label):
    return f'{talk.message_file(actor)}:{label}' if label else None


def gerudo(suffix, source_hash, child, adult, *, named=False, false_memory=None, spear=False):
    native = 'Npc_Gerudo_' + suffix
    child_label = f'Talk_{child:02d}' if child else None
    return Witness(f'LightTemple_Memory{suffix}', native, FORTRESS, source_hash, GERUDO_SHAPE,
                   message_id(fortress_visit.speaker(native), child_label), message_id(native, adult),
                   speaker=native if named else None, false_memory=false_memory,
                   equipment=GERUDO_SPEAR if spear else None)


def zora(suffix, source_hash, child, adult, *, scene=DOMAIN, idle=IDLE, false_memory=None):
    child_actor = 'Npc_Zora_' + suffix
    native = child_actor + '_Adult'
    return Witness(f'LightTemple_ZoraMemory{suffix}', native, scene, source_hash, ZORA_SHAPE,
                   message_id(child_actor, child), message_id(native, adult), idle=idle, false_memory=false_memory)


def goron(suffix, source_hash, child, adult, *, named=False, false_memory=None):
    name = 'Npc_Goron_' + suffix
    native = name + '_Adult'
    return Witness('LightTemple_GoronMemory' + suffix, native, CITY, source_hash, GORON_SHAPE,
                   message_id(name + '_Child', child), message_id(native, adult),
                   speaker=name + '_Child' if named else None, false_memory=false_memory)


def kokiri(suffix, source_hash, child, *, girl=False, model_donor=None):
    native = f'Npc_Kokiri_{suffix}_Child'
    return Witness('LightTemple_KokiriMemory' + suffix, native, FOREST, source_hash, KOKIRI_SHAPES[girl],
                   message_id(native, child), None, talked_flag=f'LightTemple_05_TalkedTo{suffix}', model_donor=model_donor)


KOKIRI = (
    kokiri('002', 13334792712138863381, 'Talk_100'),
    # Reuse the old shopkeeper's checkoff slot in existing saves.
    Witness('LightTemple_KokiriMemory003', 'Npc_SkullKid_Child', LOST_WOODS, 16007098343293895148,
            'Enemy_SkullKid_Standing', message_id('Npc_SkullKid_Child', 'Talk_23'), None,
            idle='Wait', talked_flag='LightTemple_05_TalkedTo003'),
    kokiri('004', 1386443955301027580, 'Talk_17', model_donor=('Npc_Kokiri_007_Child', 6882168009719929077)),
    kokiri('005', 16465011017775622899, 'Talk_17'),
    kokiri('010', 1178312870343263414, 'Talk_16', girl=True),
    kokiri('012', 619224767235411499, 'Talk_04', girl=True,
           model_donor=('Npc_Kokiri_011_Child', 16452070960945053360)),
    kokiri('Fado', 11342173145800141467, 'Talk_203', girl=True),
)
KOKIRI_TALK_FLAGS = tuple(witness.talked_flag for witness in KOKIRI)


# Genuine memories point at the dialogue already used by each NPC and era.
# Each false memory lists the age (None for both), invented line, and supply.
FLOORS = {
    1: (
        gerudo('001', 8607511372931424010, 1, 'Talk_123'),
        gerudo('005', 14511624818594946139, None, 'Talk_41', false_memory=(
            'Child', "The captain set a horse aside\nfor you. She said you'd earned\na turn at the archery range.", puzzle.MEMORY_FLAGS[0])),
        gerudo('007', 12392413019202599391, 3, None, spear=True, false_memory=(
            'Adult', "Nabooru made it out safely.\nShe's waiting at the Colossus.\nI'll take you straight to her.", puzzle.MEMORY_FLAGS[1])),
        gerudo('008', 15755027030717238983, 1, 'Talk_59', named=True),
        gerudo('012', 12208361855278338208, 1, 'Talk_02', spear=True),
    ),
    2: (
        zora('002', 3332328362996518873, 'Talk_06', 'Talk_13', idle='Act_Think_Wait'),
        zora('004', 1681703365722583089, 'Talk_16', 'Talk_01', idle='Act_Pray'),
        zora('005', 13488917119420688644, 'Talk_243', None, false_memory=(
            'Adult', 'You made it back in time.\nThe Domain never froze, and Ruto\nis waiting with Lord Jabu-Jabu.', puzzle.ZORA_MEMORY_FLAGS[0])),
        zora('007', 12014844657207155885, 'Talk_109', 'Talk_05', scene=FOUNTAIN),
        Witness('LightTemple_ZoraMemoryKing', 'Npc_Zora_KingZora_adult', DOMAIN, 16477889668099956463, KING_SHAPE,
                None, message_id('Npc_Zora_KingZora_adult', 'Talk_00'), speaker='Npc_Zora_KingZora_child',
                false_memory=('Child', "Ruto is safe, lad. She came home\nall on her own. You won't have to\ngo inside Lord Jabu-Jabu.", puzzle.ZORA_MEMORY_FLAGS[1])),
    ),
    3: (
        goron('001', 5451308315044941994, 'Talk_05', 'Talk_14'),
        goron('003', 5549927805299096657, 'Talk_11', 'Talk_12'),
        goron('004', 15786683883250113215, 'Talk_18', 'Talk_00'),
        goron('005', 5279829931539256781, 'Talk_12', None, false_memory=(
            'Adult', 'Darunia came back from the temple\nwith everyone. He saved you a place\nby the fire, Brother.', puzzle.GORON_MEMORY_FLAGS[0])),
        goron('011_Shop', 11148119585223104732, None, 'Talk_03', named=True, false_memory=(
            'Child', "Go on, little brother. Take some\nDeku sticks for the cavern.\nBig Brother said they're on him.", puzzle.GORON_MEMORY_FLAGS[1])),
    ),
    4: (
        *KOKIRI,
        Witness('LightTemple_KokiriMemoryMido', 'Npc_Kokiri_Mido_Child', FOREST, 15309024097747311596,
                KOKIRI_SHAPES[0], message_id('Npc_Kokiri_Mido_Child', 'Talk_07'), None,
                speaker='Npc_Kokiri_Mido_Child', false_memory=(
                    'Adult', 'I always knew it was you, Link.\nI always knew you were destined\nfor great things.',
                    puzzle.KOKIRI_MEMORY_FLAGS[0])),
        Witness(DEKU_SPROUT, 'Npc_DekuTreeChild', FOREST.replace('_Child', '_Adult'),
                1395962608914600557, 'Npc_U_DekuTreeChild_cct_Standing',
                None, message_id('Npc_DekuTreeChild', 'Talk_04'),
                speaker='Npc_DekuTreeChild', idle='Wait', false_memory=(
                    'Child', 'I sprouted the very day you left\nthe forest. The Kokiri watched me\ngrow for seven years.', puzzle.KOKIRI_MEMORY_FLAGS[1])),
    ),
}
WITNESSES = tuple(witness for floor in FLOORS.values() for witness in floor)
ACTORS = tuple(witness.actor for witness in WITNESSES)


UNKNOWN = {
    'en': ("I don't know you.", 'Do I know you?'),
    'de': ('Ich kenne dich nicht.', 'Kenne ich dich?'),
    'es': ('No te conozco.', '¿Te conozco?'),
    'it': ('Non ti conosco.', 'Ti conosco?'),
    'fr': ('Je ne te connais pas.', 'On se connaît\u00a0?'),
}


def messages(language):
    unfamiliar, uncertain = UNKNOWN.get(language, UNKNOWN['en'])
    return {
        witness.actor: {'Unknown': uncertain if witness.talked_flag else unfamiliar,
                        **({'False': witness.false_memory[1]} if witness.false_memory else {})}
        for witness in WITNESSES
    }


def genuine_cards(witnesses=WITNESSES):
    return {message for witness in witnesses for message in (witness.child, witness.adult) if message}


def menu_paths():
    return {message_id.split(':')[0] + '.msbt' for message_id in genuine_cards()} | {
        talk.message_file(actor) + '.msbt' for actor in ACTORS}


def menu_labels(language):
    return {f'{index:04d}': text for index, text in zip(CHOICES, MENU.get(language, MENU['en']), strict=True)}


def add_menu_labels(files, language):
    for message_id in sorted(genuine_cards()):
        table, label = message_id.split(':')
        indices, texts, *_ = dialogue.message_index(files[table + '.msbt'])
        if label not in indices or b'\x0e\x00\x00\x04\x00\x00\x00' in texts[indices[label]]:
            raise ValueError(f'Expected a single memory card at {message_id}')
    labels = menu_labels(language)
    for path in sorted(menu_paths()):
        files[path] = dialogue.append_message_labels(files[path], labels)


PROGRESS_CUE = 1


def switch_cutscene(event, flag, plate_run, floor):
    from light_temple import set_flag, wait
    from light_temple_realm import camera_params

    side = next(side for side in puzzle.SIDES if f'_{side}MemoryExposed' in flag)
    sign = -1 if side == puzzle.SIDES[0] else 1
    restore = event.action('RestorePlayerCamera', 'EventCamera', 'EventMoveCameraToSavePoint',
                           {'IsWaitEnd': True, 'MoveFrame': CAMERA_RETURN_FRAMES, 'CollisionInterpolateSkip': True,
                            'ReviseMode': 0, 'IsRestoreDoF': True})
    show = wait(event, 'HoldOnNewSwitch', SUPPLY_HOLD_FRAMES, restore)
    cue = event.action('PlayProgressCue', 'SoundSystemActor', 'EventTriggerSoundReadRiddle',
                       {'BgmReadRiddleType': PROGRESS_CUE}, show)
    create = set_flag(event, 'CreateFloorSwitch', flag, True, cue)
    x, y, z = floor
    eye = [x - plate_run + 3.6, y + 2.3, z + sign * (plate_run - 2.9)]
    target = [x - plate_run, y + .18, z + sign * plate_run]
    camera = camera_params('', eye, target, 0, 48.)
    camera.update(PosVectorSetType=0, AtVectorSetType=0, CameraCollisionMode=0, EnableCameraAlpha=False)
    focus = event.action('FrameFloorSwitch', 'EventCamera', 'EventMoveToTargetPosCamera', camera, create)
    return event.action('SavePlayerCamera', 'EventCamera', 'EventTriggerCameraSavePoint', {}, focus)


def configure(chart, witness, plate_run, floor):
    from light_temple import set_flag, wait
    from evfl.util import make_index

    child, adult = chart.events
    event = travel.EventGraph(chart)
    message = talk.message_file(witness.actor)
    for age, card in (('Child', child), ('Adult', adult)):
        label = 'False' if witness.is_false(age) else 'Unknown'
        card.data.params.data['MessageId'] = witness.card(age) or f'{message}:{label}'
    adult.data.nxt = make_index(None)
    if witness.speaker:
        talk.name_dialogue(chart, witness.speaker)

    def close_card(name, following=None):
        return event.action(name, 'GameSystemActor', 'EventCloseMessageDialog', {'IsWaitEnd': True}, following)

    def after_talking(name, following=None):
        if witness.talked_flag:
            following = set_flag(event, name + 'RecordTalk', witness.talked_flag, True, following)
        return close_card(name, following)

    close = after_talking('CloseMemoryCard')
    wrong = None
    if not all(witness.is_false(age) for age in ('Child', 'Adult')):
        hit = event.action('PlayLinkHurt', 'Player_Event', 'EventPlayerPlayASForFlowchart',
                           {'IsWaitEnd': True, 'ASCommand': 'DamageS', 'IsAllSlot': True, 'KeepOneTimeAnm': False,
                            'UseAnmDriven': False, 'ClothWarpMode': 0, 'ForceFadeFrame': 0.})
        hurt = event.action('LoseOneHeart', 'Player_Event', 'EventTriggerHealLife', {'Value': -ONE_HEART}, hit)
        wrong = after_talking('CloseBeforeHurt', hurt)
    correct = None
    if witness.false_memory:
        flag = witness.false_memory[2]
        hidden = wait(event, 'WaitForWitnessFade', 24, switch_cutscene(event, flag, plate_run, floor))
        vanish = event.action('FadeWitnessOut', talk.STARTER, 'EventTriggerStartFadeOut', {'FadeFrame': 18}, hidden)
        correct = event.switch('AlreadyExposed', 'GameDataActor', 'EventQueryIsGameDataBool',
                               {0: close, 1: close_card('CloseBeforeCutscene', vanish)},
                               {'GameDataName': flag, 'Index': -1})
    for age, card in (('Child', child), ('Adult', adult)):
        if witness.talked_flag and age == 'Adult':
            continue
        expose = correct if witness.is_false(age) else wrong
        pond_round.choice(card, event, {0: expose, 1: close}, labels=CHOICES[::-1], default=1, name=age + 'Answer')
    choice = travel.select_era(event, 'ReadMemoryForAge', child, adult)
    chart.entry_points[0].main_event = make_index(choice)


def compile_assets(destination, plate_run, floor):
    for witness in WITNESSES:
        actor = witness.actor
        talk.compile_assets(actor, destination, talk.message_file(actor), ('Child', 'Adult'),
                            configure=partial(configure, witness=witness, plate_run=plate_run, floor=floor),
                            interaction=talk.interaction_graph(actor, actor, command=witness.idle))


def add(static, area, witnesses, positions, used, srts, transition, maps, tables, resource, raw, api, *, arrival_center):
    from lake_details import place
    from lake_talk import make_speaker

    stock = {scene: {a['Hash']: a for a in api.byml.loads(raw(scene))['Actors']}
             for scene in {witness.source_scene for witness in witnesses}}
    layout = transition['puzzle']
    hub = layout['center']['position']
    arm_ends = [layout['sides'][side]['globe']['position'] for side in puzzle.SIDES]
    start_yaw = layout['center']['rotation'][1]
    reach = layout['beam_range']
    for step in range(layout['mirror_steps']):
        heading = start_yaw + math.tau * step / layout['mirror_steps']
        arm_ends.append([hub[0] + reach * math.sin(heading), hub[1], hub[2] + reach * math.cos(heading)])
    placed = []
    for witness, (x, y, z, scale, *heading) in zip(witnesses, positions, strict=True):
        actor, native = witness.actor, witness.source_actor
        if stock[witness.source_scene][witness.source_hash]['Gyaml'] != native:
            raise ValueError(f'Unexpected memory placement for {actor}')
        visual, visual_hash = witness.model_donor or (native, witness.source_hash)
        if stock[witness.source_scene][visual_hash]['Gyaml'] != visual:
            raise ValueError(f'Unexpected model donor for {actor}')
        # Reserve the downstairs beam paths and the interaction space around them.
        if y < hub[1] + 4.:
            for end_x, _, end_z in arm_ends:
                dx, dz = end_x - hub[0], end_z - hub[2]
                fraction = min(1., max(0., ((x - hub[0]) * dx + (z - hub[2]) * dz) / (dx * dx + dz * dz)))
                if math.hypot(x - hub[0] - fraction * dx, z - hub[2] - fraction * dz) < 2.2:
                    raise ValueError(f'{actor} is in a mirror path')
        face = arrival_center if witness.talked_flag else hub
        yaw = math.atan2(face[0] - x, face[2] - z)
        if heading:
            degrees, = heading
            yaw = math.radians(degrees)
        paths = (talk.flow_path(actor), f'AI/{actor}.root.ainb')
        compiled = {path: (talk.ASSETS / path.rsplit('/', 1)[-1]).read_bytes() for path in paths}
        at_counter = actor == GORON_SHOPKEEPER
        maps.update(make_speaker(actor, visual, witness.shape, witness.idle, compiled, tables, resource, raw, api,
                                 front_talk=not at_counter, close_talk=at_counter,
                                 keep_equipment=bool(witness.equipment)))
        placement = place(static, actor, f'{area}/{actor}', [x, y, z], [0., yaw, 0.], [scale] * 3, used, srts, api)
        fake = witness.false_memory
        if fake:
            static['AiGroups'][-1]['References'].append(
                {'Id': actor, 'Path': actor, 'Reference': api.byml.U64(placement['hash'])})
        placed.append(dict(placement, actor=actor, source_actor=native, source_hash=witness.source_hash,
                           source_scene=witness.source_scene, shape=witness.shape, event=talk.event_name(actor),
                           model_source=dict(actor=visual, hash=visual_hash, scene=witness.source_scene),
                           exposed_flag=fake[2] if fake else None,
                           cards={age: ('False' if witness.is_false(age) else witness.card(age))
                                  for age in ('Child', 'Adult')},
                           **({'equipment_actor': witness.equipment} if witness.equipment else {}),
                           **({'talked_flag': witness.talked_flag} if witness.talked_flag else {})))
    return placed


def place_shop_counter(scene, area, shopkeeper, config, models, used, srts, api):
    from lake_details import place

    actor = api.PREFIX + 'ForestLiftTable'
    source = 'Obj_ForestTemple_Elevator_A_01'
    rotation = shopkeeper['rotation']
    top = api.local_offset(shopkeeper['position'], rotation, [0., config['height_m'], config['forward_m']])
    scale = config['scale']
    model = models[actor]
    height = (model['ModelAabbMax']['Y'] - model['ModelAabbMin']['Y']) * scale[1]
    position = api.static_props.fit(model, top[::2], top[1] - height, rotation, scale, api)
    return dict(place(scene, actor, f'{area}/GoronShopCounter', position, rotation, scale, used, srts, api),
                actor=actor, source_actor=source, source_hash=17186750663376553326,
                source_scene=puzzle.combat.FOREST, collision_shape=source + '__Physical',
                shopkeeper_hash=shopkeeper['hash'], top_y=top[1])
