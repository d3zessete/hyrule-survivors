"""Add Sheik’s playable outfit and conversation to the staged adult build."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile

from evfl import EventFlow
from evfl.util import make_index

import build_row as api
import character_dialogue as dialogue
import character_talk as talk
import kakariko_zelda as zelda
import outfit_state as state
import pond_prize
import pond_round
import pt_br
import sheik_blade
import sheik_outfit_model
import sheik_dagger_recovery
import young_zelda_magic
from stock_models import read_model
from waystone_travel import EventGraph, MASTER_SWORD

STOCK_ROMFS = api.REPO / 'lookup-src/romfs'
PACKAGE_NAME = 'HylianSurvivors-Sheik-Playtest'
MODEL = state.SHEIK_MODEL
MODEL_PATH = f'Model/{MODEL}.{MODEL}.bfres.zs'
CHILD_MODEL = state.ZELDA_MODEL
CHILD_PATH = f'Model/{CHILD_MODEL}.{CHILD_MODEL}.bfres.zs'
HIDE_GROUP = 'G_HylianSurvivors_SheikOutfit'
PLAYER_PACK = 'Pack/Actor/Player_Adult.pack.zs'
PLAYER_EQUIPMENT = 'Component/EquipmentUserParam/Player_Adult.game__component__EquipmentUserParam.bgyml'
CHILD_PACK = 'Pack/Actor/Player_Child.pack.zs'
CHILD_EQUIPMENT = 'Component/EquipmentUserParam/Player_Child.game__component__EquipmentUserParam.bgyml'
POUCH = 'RSDB/PouchActorInfo.Product.111.rstbl.byml.zs'
SLOT = 1  # EventQueryPlayerIsEquipArmor's torso category.
EQUIP = state.EQUIP
WAIT = state.WAIT
CHILD_HEAD = state.CHILD_HEAD
STANDING_LINK_PATH = f'Model/{zelda.LINK_MODEL}.{zelda.LINK_MODEL}.bfres.zs'
EMPTY_TORSO_PACK = f'Pack/Actor/{state.CHILD_TORSO}.pack.zs'
OUTFITS = state.OUTFITS
DIALOGUE = {
    'en': ('Should I explore for a while?', 'Yes, please.', "I'm fine."),
    'de': ('Soll ich mich eine Weile umsehen?', 'Ja, bitte.', 'Alles gut.'),
    'fr': ('Dois-je explorer un peu ?', 'Oui, s’il te plaît.', 'Ça ira.'),
    'es': ('¿Salgo a explorar un rato?', 'Sí, por favor.', 'Estoy bien.'),
    'it': ('Dovrei esplorare un po’?', 'Sì, per favore.', 'Sto bene.'),
}
GROUP_MATERIALS = (
    'Mt_Angin', 'Mt_Angin_Acs', 'Mt_Angin_Acs_AlphaMask', 'Mt_Boots', 'Mt_Boots_Far',
    'Mt_Boots_Far_AlphaMask', 'Mt_Boots_Metal', 'Mt_Eye_Inner', 'Mt_Eye_Outer', 'Mt_Eyebrow',
    'Mt_Eyelashes', 'Mt_Eyeshadow', 'Mt_Face', 'Mt_Face_SoftEdge', 'Mt_Feather', 'Mt_Glove',
    'Mt_Glove_Metal', 'Mt_Hairs', 'Mt_Hand', 'Mt_Inner', 'Mt_Leater_Upper', 'Mt_Leather_Upper_Metal',
    'Mt_Teeth', 'Mt_Vest',
)
CHILD_MATERIALS = (
    'Mt_Band', 'Mt_Cloth', 'Mt_Cloth_Pants', 'Mt_Cloth_Parts', 'Mt_Cloth_Parts_AlphaMask',
    'Mt_EyeShadow_test', 'Mt_Eye_Inner', 'Mt_Eye_Outer', 'Mt_Eyebrow', 'Mt_Eyelashes_01',
    'Mt_Eyelashes_02', 'Mt_Eyelashes_03', 'Mt_Face', 'Mt_Face_Eyelid', 'Mt_Feather', 'Mt_Fur_Boots',
    'Mt_Fur_Boots_AlphaMask', 'Mt_Hairs', 'Mt_Leather', 'Mt_Metal', 'Mt_PantsParts',
    'Mt_ShoulderBelt', 'Mt_Skin', 'Mt_Teeth', 'Mt_Vest',
)


def cards(language):
    explore, yes, decline = DIALOGUE.get(language, DIALOGUE['en'])
    return zelda.messages(language)[zelda.SHEIK] | {'Explore': explore, '0001': yes, '0002': decline}


def only_speaker(event, other):
    from light_temple_realm_story import bind_nearest

    entry = event.chart.entry_points[0]
    bind_nearest(event, other)
    keep = event.action('ShowCurrentSpeaker', talk.STARTER, 'EventTriggerSetModelAlpha',
                        {'Alpha': 1.}, entry.main_event.v)
    hide = event.action('HideOtherSpeaker', other, 'EventTriggerSetModelAlpha', {'Alpha': 0.}, keep)
    exists = event.switch('OtherSpeakerIsLoaded', 'GameSystemActor', 'EventQueryExistActor', {0: hide, 1: keep},
                          {'ActorName': other, 'IsCheckEquippedEnemy': False,
                           'IsCheckEquippedNPC': False, 'IsCheckLife': False})
    entry.main_event = make_index(exists)


def wear(event, name, armor, *, active, before=None):
    from light_temple import wait
    from light_temple_realm_story import bind_nearest

    incoming, outgoing = (zelda.LINK, zelda.SHEIK) if active else (zelda.SHEIK, zelda.LINK)
    bind_nearest(event, incoming)
    show = event.action(f'{name}RevealHandoff', 'UISystemActor', 'EventEventFadeIn', state.OUTFIT_FADE.copy())
    refresh = event.action(f'{name}ReframePlayer', 'EventCamera',
                           'EventTriggerSendReserveCameraResetMessageToPlayerCamera',
                           {'CameraResetPolicy': 1, 'CameraResetInterpolateCountScale': 0.},
                           wait(event, f'{name}SettleHandoff', 8, show))
    complete = state.write_flag(event, f'{name}EndSwap', state.SWAPPING, False, refresh)
    complete = state.write_flag(event, f'{name}ResetOutfitTracking', state.TRACKING, False, complete)
    selected = state.write_flag(event, f'{name}SetMode', state.ACTIVE, active, complete)
    incoming_visible = event.action(f'{name}ShowIncomingSpeaker', incoming, 'EventTriggerSetModelAlpha',
                                   {'Alpha': 1.}, selected)
    alignment = {'PositionOffset': [0., 0., 0.], 'OffsetBase': 1, 'YAngle': 0., 'IsWaitEnd': True}
    take_place = event.action(f'{name}TakeOverAtSpeaker', 'Player_Event', 'EventPlayerWarpToTargetActor',
                              dict(alignment, ActorName=outgoing, InstanceName=outgoing, TargetActorKind=1,
                                   UseDemoWait=True, ASCommand='EvtWait'), incoming_visible)
    hide = event.action(f'{name}HideOutgoingSpeaker', talk.STARTER, 'EventTriggerSetModelAlpha',
                         {'Alpha': 0.}, take_place)
    exchange = event.action(f'{name}PlaceOtherAtPlayer', incoming, 'EventWarpToTargetActor',
                            dict(alignment, ActorName='Player', InstanceName='', TargetActorKind=0,
                                 PositionOffset=[0., -zelda.PLATEAU_STAND_DROP, 0.], ClothWarpMode=0),
                            hide)
    ready = event.switch(f'{name}OtherActorIsReady', 'GameSystemActor', 'EventQueryExistActor',
                         {0: exchange, 1: selected},
                         {'ActorName': incoming, 'IsCheckEquippedEnemy': False,
                          'IsCheckEquippedNPC': False, 'IsCheckLife': False})
    ready = event.action(f'{name}LoadOtherActor', 'GameSystemActor', 'EventTraverseAroundAndWaitCreateActor',
                         {'IsFastLoad': True, 'IsWaitEnd': True}, ready)
    finished = event.action(f'{name}WaitForOutfit', 'Player_Event', WAIT, {}, ready)
    action = state.equip(event, name, armor, finished)
    if before is not None:
        action = state.remember(event, name, before, action)
    begin = state.write_flag(event, f'{name}BeginSwap', state.SWAPPING, True, action)
    return event.action(f'{name}CoverHandoff', 'UISystemActor', 'EventEventFadeOut', state.OUTFIT_FADE.copy(), begin)


def configure_link(chart):
    card, = chart.events
    talk.name_dialogue(chart, zelda.LINK)
    event = EventGraph(chart)
    restore = wear(event, 'RestoreNormalTunic', 'Armor_Adult_Normal', active=False)
    for flag, name in ((state.ZORA, 'Zora'), (state.GORON, 'Goron')):
        use_tunic = wear(event, f'Restore{name}Tunic', f'Armor_Adult_{name}', active=False)
        restore = pond_prize.check_flag(event, f'Remembered{name}Tunic', flag, use_tunic, restore)
    pond_round.choice(card, event, {0: restore}, default=1, name='ChooseWhetherToTakeOver')
    only_speaker(event, zelda.SHEIK)


def configure(chart):
    explore = chart.events[-1]
    talk.name_dialogue(chart, zelda.SHEIK_SOURCE)
    event = EventGraph(chart)

    def is_equipped(name, asset, yes, no):
        return event.switch(name, 'Player_Event', 'EventQueryPlayerIsEquipArmor', {0: yes, 1: no},
                            {'ArmorSlot': SLOT, 'ArmorName': asset})

    enter = None
    for tunic, outfit in OUTFITS.items():
        name = tunic.rsplit('_', 1)[-1]
        outfit_action = wear(event, f'WearSheik{name}', outfit, active=True, before=tunic)
        if name == 'Normal':
            enter = outfit_action
        else:
            enter = is_equipped(f'Has{name}Tunic', tunic, outfit_action, enter)

    pond_round.choice(explore, event, {0: enter}, default=1, name='ChooseWhetherToExplore')
    only_speaker(event, zelda.LINK)


def standing_link_model(raw):
    """Rename the single-model BFRES in place without touching its rig or meshes."""
    data = bytearray(raw)
    stock, private = b'Player_Adult', zelda.LINK_MODEL.encode('ascii')
    if data[:4] != b'FRES' or len(stock) != len(private):
        raise ValueError('Expected the stock Adult Link BFRES and a same-length model name')
    filename, model, dictionary = struct.unpack_from('<QQQ', data, 0x20)
    model_name, = struct.unpack_from('<Q', data, model + 8)
    dictionary_key, = struct.unpack_from('<Q', data, dictionary + 32)
    # A one-key ResDic branches on the lowest set bit of the last character.
    if (data[model:model + 4] != b'FMDL' or dictionary_key != model_name
            or struct.unpack_from('<Ii', data, dictionary) != (0, 1)
            or struct.unpack_from('<iHH', data, dictionary + 8) != (-1, 1, 0)):
        raise ValueError('Unexpected Adult Link model dictionary')
    for offset, old, new in ((model_name, stock, private),
                              (filename, stock + b'.' + stock, private + b'.' + private)):
        string = offset + 2
        if data[string:string + len(old) + 1] != old + b'\0':
            raise ValueError('Unexpected Adult Link model name')
        data[string:string + len(old)] = new
    bit = (private[-1] & -private[-1]).bit_length() - 1
    struct.pack_into('<i', data, dictionary + 24, bit)
    return bytes(data)


def add(package, stock, model=None):
    dictionaries = api.zsmod.dicts_by_id(stock / 'Pack/ZsDic.pack.zs')

    def read(root, rel):
        return api.zsmod.unzs((root / rel).read_bytes(), dictionaries)[0]

    base_romfs = package / 'romfs'
    flow = talk.flow_path(zelda.SHEIK)
    if not all((base_romfs / talk.flow_path(actor)).is_file() for actor in (zelda.SHEIK, zelda.LINK)):
        raise ValueError('Rebuild the base package with the current Kakariko outfit conversations.')
    report_path = package / 'BUILD.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if report['package'] != 'HylianSurvivors':
        raise ValueError(f'Expected a HylianSurvivors base package at {package}')
    if MODEL_PATH in report['outputs']:
        raise ValueError(f'The base package already contains the Sheik outfit: {package}')
    data = read(base_romfs, api.fmt.RESTBL)
    resources = api.fmt.ResourceTable(data)
    tables = {name: api.byml.loads(read(base_romfs, name))
              for name in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO, POUCH)}
    actor_info = {row['__RowId']: row for row in tables[api.fmt.ACTORINFO]}
    output = {}

    def stock_model(path):
        return read(stock, path)

    native_link = 'Player_Adult.Player_Adult.bfres'
    link = standing_link_model(read_model(stock_model, native_link))
    output[STANDING_LINK_PATH] = link
    resources.need(STANDING_LINK_PATH, max(len(link), resources.get(f'Model/{native_link}.zs')) + 2 * 1024 * 1024)
    for child, path, reference in (
            (False, MODEL_PATH, zelda.SHEIK_RIG),
            (True, CHILD_PATH, sheik_outfit_model.ZELDA_MODEL)):
        if child or model is None:
            raw, _, _ = sheik_outfit_model.build_outfit(stock_model, child=child)
        else:
            raw = read(model.parent, model.name)
            if not raw.startswith(b'FRES'):
                raise ValueError(f'Expected a fitted outfit BFRES at {model}')
        reference_path = f'Model/{reference}.{reference}.bfres.zs'
        resources.need(path, max(len(raw), resources.get(reference_path)) + 2 * 1024 * 1024)
        output[path] = raw

    def unpack(data):
        sarc = api.zstool.Sarc(data)
        return {key: sarc.read(key) for key in sarc.names()}

    zora_pack = unpack(read(stock, 'Pack/Actor/Armor_Adult_Zora.pack.zs'))
    zora = api.byml.loads(zora_pack[api.fmt.actor_path('Armor_Adult_Zora')])['Components']
    bind = zora['SameBoneModelBindRef'][1:]
    pouch = zora['PouchContentRef'][1:]
    plain_pack = unpack(read(stock, 'Pack/Actor/Armor_Adult_Normal.pack.zs'))
    plain = api.byml.loads(plain_pack[api.fmt.actor_path('Armor_Adult_Normal')])['Components']
    armor_pouch = plain['PouchContentRef'][1:]
    adult_bounds = ((-.79, -.11, -.38), (.79, 1.80, .31))
    child_bounds = ((-.58, -.16, -.45), (.58, 1.28, .32))
    costumes = [(tunic, outfit, MODEL, zelda.SHEIK_SOURCE, adult_bounds)
                for tunic, outfit in OUTFITS.items()]
    # The live child renders the fitted full-body model on the head attachment.
    costumes.append((CHILD_HEAD, CHILD_MODEL, CHILD_MODEL, 'Npc_Hylia_Zelda_Child', child_bounds))
    for template, outfit, project, source_npc, (minimum, maximum) in costumes:
        npc = actor_info[source_npc]
        donor = read(stock, f'Pack/Actor/{template}.pack.zs')
        files = unpack(donor)
        original = api.byml.loads(files.pop(api.fmt.actor_path(template)))
        components = original['Components']
        armor_source = components
        if template == CHILD_HEAD:
            armor_source = api.byml.loads(files[api.fmt.actor_path('Armor_Mask_Base')])['Components']
        armor = api.byml.loads(files[armor_source['ArmorRef'][1:]])
        armor['HideMaterialGroupNameList'] = [HIDE_GROUP]
        model_info = {'FmdbName': project, 'ModelProjectName': project}
        armor_path = f'Component/ArmorParam/{outfit}.game__component__ArmorParam.bgyml'
        info_path = f'Component/ModelInfo/{outfit}.engine__component__ModelInfo.bgyml'
        actor_path = api.fmt.actor_path(outfit)
        components.update(ArmorRef='?' + armor_path, ModelInfoRef='?' + info_path)
        if template != CHILD_HEAD:
            files[bind] = zora_pack[bind]
            files[pouch] = zora_pack[pouch]
            components.update(SameBoneModelBindRef='?' + bind, PouchContentRef='?' + pouch)
        for path, obj in ((armor_path, armor), (info_path, model_info), (actor_path, original)):
            files[path] = api.byml.dumps(obj)
            resources.need(path, len(files[path]) + 8192)
        pack_path = f'Pack/Actor/{outfit}.pack.zs'
        output[pack_path] = api.zsmod.sarc_pack(files, like=donor)
        resources.need(pack_path, len(output[pack_path]) + 65536)
        for key, rows in tables.items():
            source, = [r for r in rows if r['__RowId'] == template]
            row = dict(source, __RowId=outfit)
            if key == api.fmt.ACTORINFO:
                row.update(ActorName=outfit, **model_info,
                           ModelAabbMin=dict(zip('XYZ', minimum, strict=True)),
                           ModelAabbMax=dict(zip('XYZ', maximum, strict=True)),
                           InstanceHeapSize=npc['InstanceHeapSize'] + 262144,
                           PreActorRenderInfoHeapSize=npc['PreActorRenderInfoHeapSize'] + 65536)
            elif key == POUCH:
                row.update(IsAutoSaveAfterGet=False, PouchSpecialDeal='None')
            rows.append(row)

    # Child Link has no stock torso replacement. Reuse his tiny default
    # equipment placeholder to evict a carried-over costume from that slot.
    donor = read(stock, f'Pack/Actor/{CHILD_HEAD}.pack.zs')
    files = unpack(donor)
    actor_path = api.fmt.actor_path(state.CHILD_TORSO)
    empty_torso = api.byml.loads(files.pop(api.fmt.actor_path(CHILD_HEAD)))
    empty_torso['Components']['PouchContentRef'] = '?' + armor_pouch
    files[armor_pouch] = plain_pack[armor_pouch]
    files[actor_path] = api.byml.dumps(empty_torso)
    output[EMPTY_TORSO_PACK] = api.zsmod.sarc_pack(files, like=donor)
    resources.need(actor_path, len(files[actor_path]) + 8192)
    resources.need(EMPTY_TORSO_PACK, len(output[EMPTY_TORSO_PACK]) + 65536)
    for key, rows in tables.items():
        source, = [r for r in rows if r['__RowId'] == CHILD_HEAD]
        row = dict(source, __RowId=state.CHILD_TORSO)
        if key == api.fmt.ACTORINFO:
            row['ActorName'] = state.CHILD_TORSO
        elif key == POUCH:
            row.update(IsAutoSaveAfterGet=False, PouchSpecialDeal='None', PouchCategory='Armor')
            row.pop('ActionGuideType', None)
        rows.append(row)

    native_resource = lambda path: read(stock, path)
    original_menu = native_resource(state.MENU_SEQUENCE)
    output[state.MENU_SEQUENCE] = state.mark_inventory_return(original_menu)
    resources.need(state.MENU_SEQUENCE, len(output[state.MENU_SEQUENCE])
                   + max(resources.get(state.MENU_SEQUENCE) - len(original_menu), 8192))
    output[sheik_blade.PACK] = sheik_blade.build_weapon(native_resource, tables, resources, api)
    output[sheik_blade.INVISIBLE_PACK] = sheik_blade.build_invisible_sheath(native_resource, tables, resources, api)
    for actor in sheik_blade.ZELDA_BLADES.values():
        output[f'Pack/Actor/{actor}.pack.zs'] = sheik_blade.build_weapon(
            native_resource, tables, resources, api, stock=MASTER_SWORD, name=actor)
    common = api.zstool.Sarc(read(stock, 'Pack/AI.Global.Product.111.pack.zs'))
    preview = native_resource(state.PREVIEW_PACK)
    files = unpack(preview)
    preview_actor = api.fmt.actor_path(state.PREVIEW_ACTOR)
    actor = api.byml.loads(files[preview_actor])
    components = actor['Components']
    preview_info = api.byml.loads(files[components['AIInfoRef'][1:]])
    preview_info_path = f'AI/AIInfo/{state.PREVIEW_ROOT}.engine__actor__AIInfo.bgyml'
    preview_path = f'AI/{state.PREVIEW_ROOT}.ainb'
    preview_info['RootAIRef'] = f'Work/AI/Root/{state.PREVIEW_ROOT}.ain'
    components['AIInfoRef'] = '?' + preview_info_path
    files[preview_actor] = api.byml.dumps(actor)
    files[preview_info_path] = api.byml.dumps(preview_info)
    files[preview_path] = state.child_preview(files[state.PREVIEW_STOCK], common)
    output[state.PREVIEW_PACK] = api.zsmod.sarc_pack(files, like=preview)
    for path in (preview_actor, preview_info_path, preview_path):
        resources.need(path, len(files[path]) + 8192)
    resources.need(state.PREVIEW_PACK, max(len(output[state.PREVIEW_PACK]), resources.get(state.PREVIEW_PACK)) + 65536)
    output[young_zelda_magic.PACK] = young_zelda_magic.build_emitter(native_resource, common, tables, resources, api)
    for sheath, path in sheik_blade.SHEATHS.items():
        output[path] = sheik_blade.build_sheath(sheath, native_resource, common, resources, api)
    for path, rows in tables.items():
        old = read(base_romfs, path)
        output[path] = api.byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resources.need(path, resources.get(path) + max(len(output[path]) - len(old), 0) + 8192)

    temple_cutscenes = tuple(row['__RowId'] for row in api.byml.loads(read(stock, talk.SETTINGS))
                             if row['__RowId'].startswith('Dm_TimeTemple_'))
    combat_slots = sheik_dagger_recovery.stock_slots(native_resource(sheik_dagger_recovery.ADULT_AS))
    schedulers, attacks = {}, {}
    for path, equipment_path, materials in (
            (PLAYER_PACK, PLAYER_EQUIPMENT, GROUP_MATERIALS),
            (CHILD_PACK, CHILD_EQUIPMENT, CHILD_MATERIALS),
            ('Pack/Actor/Player_Base.pack.zs', None, ())):
        source = base_romfs if (base_romfs / path).is_file() else stock
        original = read(source, path)
        pack = unpack(original)
        if equipment_path:
            equipment = api.byml.loads(pack[equipment_path])
            equipment.setdefault('HiddenMaterialGroupList', []).append({
                'GroupName': HIDE_GROUP, 'MaterialNameList': list(materials)})
            pack[equipment_path] = api.byml.dumps(equipment)
            resources.need(equipment_path, len(pack[equipment_path]) + 8192)
        scheduler = pack[state.SCHEDULER]
        adult_recovery = path != CHILD_PACK
        key = scheduler, pack['AI/' + sheik_blade.DRAWN_DONOR + '.ainb'], adult_recovery
        if key not in schedulers:
            schedulers[key] = state.scheduler(scheduler, common, temple_cutscenes, api.zstool.Sarc(original),
                                              recovery_slots=combat_slots if adult_recovery else None)
        pack[state.SCHEDULER] = schedulers[key]
        resources.need(state.SCHEDULER, len(pack[state.SCHEDULER]) + 8192)
        if path == CHILD_PACK:
            young_zelda_magic.add_holder(pack, resources, api)
        for attack in sheik_blade.ATTACKS:
            native = pack[attack]
            if native not in attacks:
                attacks[native] = young_zelda_magic.attack(native, common, CHILD_MODEL)
            pack[attack] = attacks[native]
            resources.need(attack, len(pack[attack]) + 8192)
        output[path] = api.zsmod.sarc_pack(pack, like=original)
        resources.need(path, max(resources.get(path), len(output[path])) + 65536)

    message = talk.message_file(zelda.SHEIK)
    labels = tuple(label for label in cards('en') if not label.isnumeric())
    output[flow] = talk.flowchart(zelda.SHEIK, message, labels, configure=configure)
    EventFlow().read(output[flow])
    resources.need(flow, max(resources.get(flow), len(output[flow])) + 8192)

    archives = sorted((base_romfs / 'Mals').glob('*.Product.110.sarc.zs'))
    if not archives:
        raise ValueError(f'The base package has no message archives: {package}')
    for path in archives:
        rel = path.relative_to(base_romfs).as_posix()
        locale = path.name.split('.')[0][-2:]
        original = read(base_romfs, rel)
        files = unpack(original)
        msg_path = message + '.msbt'
        if msg_path not in files:
            raise ValueError(f'Expected the postgame Sheik dialogue in {rel}')
        files[msg_path] = dialogue.make_message_table(cards(locale))
        if locale == 'pt':
            pt_br.apply(files, {msg_path})
        output[rel] = api.zsmod.sarc_pack(files, like=original)
        resources.need(msg_path, len(files[msg_path]) + 8192)
        resources.need(rel, resources.get(rel) + max(len(output[rel]) - len(original), 0) + 8192)

    output[api.fmt.RESTBL] = resources.dumps()
    api.write_romfs(package, output, dictionaries)
    for path, contents in output.items():
        report['outputs'][path] = {'uncompressed_bytes': len(contents)}
    for path in report['shared_registry_sha256']:
        report['shared_registry_sha256'][path] = hashlib.sha256((package / 'romfs' / path).read_bytes()).hexdigest()
    kakariko = report['sites']['kakariko']
    kakariko['outputs'] = sorted(set(kakariko['outputs']) | output.keys())
    report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return len(report['outputs'])


def build_playtest(base, stock, model, destination):
    if destination.exists():
        raise FileExistsError(f'The playtest output already exists: {destination}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        package = Path(temporary) / PACKAGE_NAME
        shutil.copytree(base, package)
        count = add(package, stock, model)
        package.rename(destination)
    print(f'Built the playable Sheik playtest in {count} ROMFS files at {destination}.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True, help='built HylianSurvivors package without the outfit')
    parser.add_argument('--romfs', type=Path, default=STOCK_ROMFS, help='stock ROMFS for equipment and dictionaries')
    parser.add_argument('--model', type=Path, help='override the fitted Sheik outfit model generated from the stock ROMFS')
    parser.add_argument('--out', type=Path, required=True, help='parent directory for the separate playtest package')
    args = parser.parse_args()
    try:
        build_playtest(args.base, args.romfs, args.model, args.out / PACKAGE_NAME)
    except (OSError, ValueError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
