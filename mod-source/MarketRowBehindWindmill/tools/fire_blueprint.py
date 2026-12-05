"""The carpenter's locked waypoint, Fire Temple trial, and drain repair."""
from copy import deepcopy
import math
from pathlib import Path
import zlib

import carpenter_flags as flags
import carpenter_prototype as prototype
import character_talk as talk
import pedestal_quest as quest

BLUEPRINT = 'MarketRowWindmill_DrainBlueprintChest'
REWARD = 'MarketRowWindmill_DrainBlueprint'
LOCK_DONOR = 'Logic/FireTemple_Level_Room_04_Prefab_d826.logic.module.ainb'
FIELD_LOCK_ACTOR = 'Obj_TBox_A_01_memo11'
FIELD_LOCK_ID = 2967378296224661060
FIRE_DUNGEON = 'Scene/Component/DungeonParam/FireTemple.game__scene__DungeonParam.bgyml'
LIFT = 230833259470483108
SCARECROW = 17503730889789491193
FIRE_START_ANCHOR = 515057236932794603
FIRE_ROOM_ANCHOR = 733410589668723010
UPPER_CHEST_DONOR = 862385681502746018
LADDER = 'MarketRowWindmill_FireTrialLadder'
LADDER_DONOR = 'Land_Gerudo_Ladder_A_02'
LADDERS = (
    ('LiftStep', [42.25, 156.96, -18.09], 158.35, 0., quest.FIRE_ROOM),
    ('UpperPlatform', [38.61, 186.98, -9.60], 194.55, math.pi / 2, quest.FIRE_UPPER_ROOM),
)
WATER_FLAGS = ('HavePlayedEvent.Dm_Kakariko_0050', 'KakarikoVillage_Npc_Hylia_009_Child_DeleteWaterPlane')
WATER_ACTORS = ('Obj_Kakariko_WaterPlane_', 'Obj_WaterPlaneCircle_A_01',
                'EftLoc_Kakariko_WaterPlane_', 'EftLoc_WaterFall_Basin_')
BURNT_VILLAGE = 'KakarikoVillage_Adult_Alternative'
DAMAGED_WELL = (12634071794456298482, 'Land_Kakariko_WellParts_A_02')
WELL_FOUNTAIN = ((6117758713719051638, 'Land_Kakariko_WellParts_A_05'),
                 (3195365065865048163, 'Land_Kakariko_BuildingParts_A_17'))
FIELD_STREAM = (4601568564548132471, 'Land_HrlField_KakarikoWaterPlane_A_01')

PAGES = {
    'FireChestKey': "Here, take the key to the chest\nbeside me. I've been saving it\nfor when the work was done.",
    'FireChestReminder': "The key I gave you opens the\nchest right beside me.",
    'FireTempleReminder': "Try your new waypoint as a child.\nTake the lift by the scarecrow, then\nclimb to the highest platform.\nMove fast in that heat!",
    'OfferDrain': "Blueprint E shows how to repair\nthe old drain. Shall we bring a\nbit of life back to the village?",
    'DrainWait': "I'll clear the channel. Take a walk\nand see it flow when you come back.",
    'DrainDeclined': "Let me know when you're ready.",
    'DrainRestored': "\"Time passes, people move...\nThe clear water's surface reflects\ngrowth.\"",
    'DrainSpeech': "A guy passing through here\nmumbled something like this, like\nhe was practicing a speech.",
    'DrainProud': "Look at what we achieved. We can\nbe really proud. Life is finding\nit's way back to Hyrule.",
    'DrainPause': "Hm...",
    'DrainCute': "That guy was pretty cute.",
}
RESTORED_CARDS = ('DrainRestored', 'DrainSpeech', 'DrainProud', 'DrainPause', 'DrainCute')
MESSAGES = {f'{REWARD}_{label}': value for label, value in {
    'Name': 'Blueprint E', 'Caption': "Plans for repairing Kakariko's drain.",
    'GetMessage': 'You found Blueprint E!',
    'GetCaption': "Show this to the carpenter in Kakariko.",
}.items()}


def put_chest(instance, reward, transform, scene, model, gate, used, srts, api, *, room=None):
    actor, group, report = prototype.place_chest(instance, reward, transform, scene, model,
                                                 quest.presence(gate), used, srts, api)
    if room is not None:
        actor['Dynamic']['DefaultDungeonRoomIndex'] = room
    scene['AiGroups'].append(group)
    scene['AiGroups'].sort(key=lambda item: item['Hash'])
    return actor, group, report


def restore_actor(scene, variant, layer, source, used, srts, api):
    label = f'{variant}/DrainWater/{source["Hash"]}'
    actor_id = api.windmill_elevator.fresh_id(label, used)
    srt = zlib.crc32(label.encode())
    if srt in srts or source.get('Links'):
        raise ValueError(f'Unexpected drain-water placement {label}')
    srts.add(srt)
    scene['Actors'].append(dict(source, Hash=actor_id, SRTHash=api.byml.U32(srt),
                                Phive={'Placement': {'ID': actor_id}},
                                Presence=quest.presence(flags.DRAIN_VISIBLE)))
    return {'hash': int(actor_id), 'donor_hash': int(source['Hash']), 'layer': layer}


def place_village(maps, variants, scene_path, raw, model, identity, api, *, transform):
    byml = api.byml
    dry_maps = {}
    for variant in variants:
        paths = [scene_path(variant, layer) for layer in ('Static', 'Dynamic')]
        dry_maps[variant] = {path: byml.loads(maps[path]) for path in paths}
    used, srts = identity(scene for variant in dry_maps.values() for scene in variant.values())
    field = byml.loads(raw(scene_path('HyruleField_Child', 'Static')))
    donor, = [actor for actor in field['Actors'] if actor['Hash'] == FIELD_LOCK_ID]
    if donor['Gyaml'] != FIELD_LOCK_ACTOR:
        raise ValueError('Unexpected stock field chest')

    instance, reward, flag = quest.chest_parts('Fire')
    first, *others = variants
    actor, group, chest = put_chest(instance, reward, transform,
                                    dry_maps[first][scene_path(first, 'Static')], model,
                                    flags.GERUDO_PASS, used, srts, api)
    for variant in others:
        static = dry_maps[variant][scene_path(variant, 'Static')]
        static['Actors'].append(deepcopy(actor))
        static['AiGroups'].append(deepcopy(group))
        static['AiGroups'].sort(key=lambda item: item['Hash'])

    water = {variant: [] for variant in variants}
    for layer in ('Static', 'Dynamic'):
        child = byml.loads(raw(scene_path('KakarikoVillage_Child', layer)))
        donors = [actor for actor in child['Actors']
                  if actor.get('Presence', {}).get('FlagName') in WATER_FLAGS
                  and actor['Presence']['IsNegation'] and actor['Gyaml'].startswith(WATER_ACTORS)]
        for variant in variants:
            path = scene_path(variant, layer)
            scene = dry_maps[variant][path]
            for source in donors:
                water[variant].append(restore_actor(scene, variant, layer, source, used, srts, api))
            if variant == BURNT_VILLAGE and layer == 'Dynamic':
                damaged, = [a for a in scene['Actors'] if (a['Hash'], a['Gyaml']) == DAMAGED_WELL]
                # The burnt scene is selected after the fire event. Switch its
                # damaged well for the intact roof when the drain repair loads.
                damaged['Presence'] = quest.presence(flags.DRAIN_VISIBLE, negated=True)
                for donor in WELL_FOUNTAIN:
                    source, = [a for a in child['Actors'] if (a['Hash'], a['Gyaml']) == donor]
                    water[variant].append(restore_actor(scene, variant, layer, dict(source, Bakeable=False),
                                                        used, srts, api))
            maps[path] = byml.dumps(scene)
    if any(not entries for entries in water.values()):
        raise ValueError('Missing stock water for the drain')
    return dict(chest, scene=first, scenes=list(variants), unlock_flag=flag, reward_model='Item_FaroreWind',
                pickup_text=f"{quest.NEW_WAYPOINT} added to Farore's Wind!", key_flag=flags.FIRE_CHEST_KEY,
                donor_hash=FIELD_LOCK_ID), water


def place_field_stream(maps, scene_path, raw, identity, api):
    layer = 'Dynamic'
    variant = 'HyruleField_Adult'
    path = scene_path(variant, layer)
    child = api.byml.loads(raw(scene_path('HyruleField_Child', layer)))
    source, = [a for a in child['Actors'] if (a['Hash'], a['Gyaml']) == FIELD_STREAM]
    scene = api.byml.loads(maps[path])
    static = api.byml.loads(maps[scene_path(variant, 'Static')])
    used, srts = identity((static, scene))
    added = restore_actor(scene, variant, layer, source, used, srts, api)
    maps[path] = api.byml.dumps(scene)
    return dict(added, scene=variant, path=path)


def place_trial(files, raw, resource, scene_path, model, tables, identity, api, chest_config):
    from lake_details import place

    byml = api.byml
    static_path, dynamic_path = (scene_path(quest.FIRE, part) for part in ('Static', 'Dynamic'))
    static, dynamic = (byml.loads(files[path]) for path in (static_path, dynamic_path))
    used, srts = identity((static, dynamic))
    stock = {a['Hash']: a for scene in (static, dynamic) for a in scene['Actors']}
    platform = stock[chest_config['platform']]
    if (stock[LIFT]['Gyaml'] != 'Obj_FireTemple_RiseFloor_A_02'
            or platform['Gyaml'] != 'Land_FireTemple_TBoxPedestal_A_02'
            or stock[UPPER_CHEST_DONOR].get('Dynamic', {}).get('DefaultDungeonRoomIndex') != quest.FIRE_UPPER_ROOM):
        raise ValueError('Unexpected Fire Temple lift or upper platform')
    position = api.local_offset(platform['Translate'], platform['Rotate'], chest_config['local_offset'])
    transform = [*position, math.degrees(platform['Rotate'][1])]
    _, _, chest = put_chest(BLUEPRINT, REWARD, transform, static, model, quest.CHILD,
                            used, srts, api, room=quest.FIRE_UPPER_ROOM)
    chest.update(scene=quest.FIRE, unlock_flag=flags.BLUEPRINT_E,
                 pickup_text=MESSAGES[f'{REWARD}_GetMessage'])

    shape = f'{LADDER_DONOR}__Physical'
    new_files, ladder_info = api.static_props.make(LADDER, LADDER_DONOR, shape, tables, resource, raw, api)
    native = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == LADDER_DONOR)
    native_height = native['ModelAabbMax']['Y']
    ladders = []
    for label, bottom, top, yaw, room in LADDERS:
        record = place(dynamic, LADDER, f'{quest.FIRE}/Child/{label}', bottom, [0., yaw, 0.],
                       [1., (top - bottom[1]) / native_height, 1.], used, srts, api)
        dynamic['Actors'][-1].update(Presence=quest.presence(quest.CHILD),
                                     Dynamic={'DefaultDungeonRoomIndex': room})
        ladders.append(dict(record, role=label, top_y=top, room_id=room))

    rooms = byml.loads(raw(FIRE_DUNGEON))
    environment = rooms['RoomParam'][quest.FIRE_UPPER_ROOM]['EnvParamFile']
    if 'ScorchingRoom' not in environment:
        raise ValueError('Unexpected Fire Temple heat setting')
    for room in (quest.FIRE_ROOM, 7):
        rooms['RoomParam'][room]['EnvParamFile'] = environment
    files.update(new_files)
    files.update({static_path: byml.dumps(static), dynamic_path: byml.dumps(dynamic),
                  FIRE_DUNGEON: byml.dumps(rooms)})
    prototype.reserve(files, resource, raw, FIRE_DUNGEON, FIRE_DUNGEON)
    logic = chest['logic']
    files[logic] = (talk.ASSETS / Path(logic).name).read_bytes()
    prototype.reserve(files, resource, raw, logic, prototype.CHEST_LOGIC_DONOR)
    return chest, dict(ladder_info, placements=ladders, lift_hash=LIFT, scarecrow_hash=SCARECROW,
                       high_platform_donor=UPPER_CHEST_DONOR, chest_platform=int(platform['Hash']),
                       heat_room_ids=[quest.FIRE_ROOM, 7, quest.FIRE_UPPER_ROOM])
