"""Nayru's Love rewards and the first-floor stair fence."""
from pathlib import Path

import carpenter_prototype as prototype
import character_dialogue as dialogue
import character_talk as talk
import elevator_ai
import windmill_elevator


CHANGE_AGE = 'LightTemple_NayruChangeAgeUnlocked'
SAGES_HELP = 'LightTemple_NayruSagesHelpUnlocked'
WELCOME_COMPLETE = 'LightTemple_SheikWelcomeComplete'
LOWER_GATE = 'LightTemple_LowerWelcomeGate'
GATE = 'LightTemple_WelcomeGate'
GATE_TRAVEL_M = 4.2
GATE_SPEED_MPS = 3.6
GATE_SHOT_FRAMES = 84
MODEL = 'Item_NayruLove'
CHESTS = {
    'Age': ('LightTemple_ChangeAgeChest', 'LightTemple_ChangeAgeReward', CHANGE_AGE),
    'Sage': ('LightTemple_SagesHelpChest', 'LightTemple_SagesHelpReward', SAGES_HELP),
}


def save_records():
    return tuple((windmill_elevator.fresh_id(chest, set()), flag) for chest, _, flag in CHESTS.values())


def restore_opened_chests(event, following):
    from carpenter_flags import CHEST_OPEN
    from light_temple import set_flag

    for chest, unlock in reversed(save_records()):
        opened = f'{CHEST_OPEN}.{chest}'
        suffix = str(chest)
        restore = set_flag(event, 'KeepSpellFromOpenedChest' + suffix, unlock, True, following)
        re_open = set_flag(event, 'KeepChestOpenForUnlockedSpell' + suffix, opened, True, following)
        check = event.switch('CheckOpenedChest' + suffix, 'GameDataActor', 'EventQueryIsGameDataBool',
                             {0: restore, 1: following}, {'GameDataName': opened, 'Index': -1})
        check_unlocked = event.switch('CheckUnlockedSpellChest' + suffix,
                                      'GameDataActor', 'EventQueryIsGameDataBool',
                                      {0: following, 1: re_open}, {'GameDataName': opened, 'Index': -1})
        following = event.switch('CheckSpellUnlock' + suffix, 'GameDataActor', 'EventQueryIsGameDataBool',
                                 {0: check_unlocked, 1: check}, {'GameDataName': unlock, 'Index': -1})
    return following


def reward_messages():
    descriptions = {
        'Age': ('Change Age', "Change between child and adult Link\nin the Temple of Light.\nChanging age uses no magic."),
        'Sage': ("Sage's Help", 'Summon the sage of this floor to\nhold a switch or block a beam.\nCast again to move the sage.'),
    }
    return {f'{reward}_{label}': text for key, (_, reward, _) in CHESTS.items()
            for title, detail in (descriptions[key],)
            for label, text in {
                'Name': title, 'Caption': detail, 'GetCaption': detail,
                'GetMessage': dialogue.colored_text(title, 3) + b" added to Nayru's Love!",
            }.items()}


def compile_chests(romfs, destination):
    from ainb import AINB

    donor = (romfs / prototype.CHEST_LOGIC_DONOR).read_bytes()
    for chest, _, flag in CHESTS.values():
        graph = prototype.chest_graph(donor, chest, flag)
        binary = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(binary).to_binary() != binary:
            raise ValueError(f'{chest} failed its round-trip check')
        (destination / f'{chest}.logic.module.ainb').write_bytes(binary)


def place_chests(scene, transforms, model, used, srts, maps, resource, raw, api):
    placements = {}
    for (key, (chest, reward, flag)), (expected, _) in zip(CHESTS.items(), save_records(), strict=True):
        actor, group, placed = prototype.place_chest(chest, reward, transforms[key], scene, model, None, used, srts, api)
        del actor['Presence']
        if placed['hash'] != expected:
            raise ValueError(f'Saved instance ID changed for {chest}')
        scene['AiGroups'].append(group)
        logic = placed['logic']
        maps[logic] = (talk.ASSETS / Path(logic).name).read_bytes()
        prototype.reserve(maps, resource, raw, logic, prototype.CHEST_LOGIC_DONOR)
        placements[key] = dict(placed, unlock_flag=flag, reward_model=MODEL)
    return placements


def prepare_gate(maps, tables, resource, raw, api, source, shape, top):
    from ainb import AINB

    files, _ = api.static_props.make(GATE, source, shape, tables, resource, raw, api)
    pack_path, = files
    pack = api.zstool.Sarc(files[pack_path])
    private = {name: pack.read(name) for name in pack.names()}
    paths = api.paths(GATE)
    units = api.byml.loads(private[paths['body_controller']])['RigidBodyControllerUnitAry']
    unit, = units
    # The same runtime kinematic body drives the Kakariko lift.
    graph = elevator_ai.graph(cycle_body=unit['Name'], one_way_flag=LOWER_GATE)
    graph['Filename'] = GATE + '.root'
    binary = AINB.from_dict(graph).to_binary()
    binary = elevator_ai.patch_constants(binary, graph, {
        'bottom': top - GATE_TRAVEL_M, 'negative_speed': -GATE_SPEED_MPS,
    })
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Welcome gate AI failed its round-trip check')
    ai = f'AI/{GATE}.root.ainb'
    info = f'AI/AIInfo/{GATE}.engine__actor__AIInfo.bgyml'
    root = api.byml.loads(private[paths['actor']])
    root['Components']['AIInfoRef'] = '?' + info
    private.update({ai: binary, info: api.byml.dumps({'RootAIRef': f'Work/AI/Root/{GATE}.root.ain'}),
                    paths['actor']: api.byml.dumps(root)})
    for name in (ai, info, paths['actor']):
        resource.need(name, len(private[name]) + 8192)
    maps[pack_path] = api.zsmod.sarc_pack(private)
    resource.need(pack_path, len(maps[pack_path]) + 65536)
