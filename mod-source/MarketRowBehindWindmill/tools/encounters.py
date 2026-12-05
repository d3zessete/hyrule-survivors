"""Build optional boss encounters shared by both housing mods."""
import argparse
import json
import math
from pathlib import Path
import struct
import zlib

import carpenter_flags as flags
import character_dialogue as dialogue
import character_talk as talk
import farore_well
import fortress_visit
import forest_temple_warp as temple
import navi_balloon
import pedestal_quest as quest
import volvagia

OCTO = 'Enemy_MiddleBoss_BigOcto'
MEG = 'Enemy_MiddleBoss_Poe_Meg'
MEG_DUMMY = MEG + '_Dummy'
JOELLE = 'Enemy_Poe_Joelle'
POE_SISTERS = 'Enemy_Poe_Sisters'
DODONGO = 'Enemy_DungeonBoss_Dodongo'
DARK_LINK = 'Enemy_MiddleBoss_DarkLink'
PREFIX = 'HousingEncounter_'
GERUDO_CLOCK_DONOR = volvagia.ROCKS
GERUDO_CLOCK = PREFIX + 'GerudoMorning'
GERUDO_HOUR = 8
PRIVATE = {OCTO: PREFIX + 'BigOcto', MEG: PREFIX + 'Meg',
           MEG_DUMMY: PREFIX + 'MegDummy', DODONGO: PREFIX + 'KingDodongo', DARK_LINK: PREFIX + 'DarkLink',
           volvagia.STOCK: volvagia.ACTOR, GERUDO_CLOCK_DONOR: GERUDO_CLOCK, JOELLE: PREFIX + 'Joelle'}
START_POS = farore_well.START_POSITIONS
FORMAT = 'System/CombinationDataTableData/game__life__ExternalDamageReactionTable_{}.pp__CombinationDataTableData.bgyml'
ENTRANCE_LOGIC = 'Logic/Module/Common_FieldDungeonEntranceSet/Common_FieldDungeonEntranceSet_bad1.logic.module.ain'
MEG_LOGIC = PREFIX + 'Meg.logic.module'
MEG_DEFEAT_LOGIC = PREFIX + 'MegDefeat.logic.module'
MEG_LOGIC_DONOR = 'Logic/ForestTemple_Level_Room_02_Prefab_7182.logic.module.ainb'
MEG_SPEECH = PREFIX + 'MegDefeat'
MEG_EVENT = talk.event_name(MEG_SPEECH)
MEG_EVENT_DONOR = 'ForestTemple_SageOfForest_StartingElevator'
MEG_REQUEST = 'EventRequestActor_MegDefeat'
MEG_PAGES = (
    b'Why are you so ' + dialogue.colored_text('mean', 2) + b'?\nI will hold a grudge on you forever!',
    b'Me and my sisters are going to play\na ' + dialogue.colored_text('trick', 3)
    + b' on you one day, I swear!',
)
JOELLE_SPEECH = PREFIX + 'JoelleDefeat'
JOELLE_EVENT = talk.event_name(JOELLE_SPEECH)
JOELLE_LOGIC = JOELLE_SPEECH + '.logic.module'
JOELLE_REQUEST = 'EventRequestActor_JoelleDefeat'
JOELLE_LOGIC_DONOR = 'Logic/ForestTemple_Level_Room_12_Prefab_5266.logic.module.ainb'
JOELLE_DONOR_HASH = 1318515348456036528
JOELLE_PAGES = (
    'Why do they call it the Spirit\nTemple if you get attacked here\ninstead of worshipped?',
    "And this dry air is so bad for\nmy plasma. I've had enough.",
    "I'll return to my sisters in the\nforest villa. Together we are\nstronger.",
    "Don't you dare cross my\npath again!",
)
SPIRIT_MIRROR_ROOM = 18
SPIRIT_FLOORMASTER = 12933898607240183354
BLUE_CORRIDOR_ROOM = 20
BLUE_CORRIDOR_END_ROOM = 23
DODONGO_LOGIC = PREFIX + 'GerudoBarricade.logic.module'
DODONGO_LOGIC_DONOR = 'Logic/Enemy_DungeonBoss_Dodongo_Set_c635.logic.module.ainb'
DODONGO_UTILITY = PRIVATE[DODONGO] + '.utility.root.ainb'
DODONGO_UTILITY_DONOR = DODONGO + '.utility.root.ainb'
WELL_GATE = PREFIX + 'WellBarricade'
WELL_LOGIC = WELL_GATE + '.logic.module'
WELL_BASIN_FLOOR = PREFIX + 'WellBasinFloor'
WELL_BASIN_WATER = 'Obj_WaterPlane_A_01'
WELL_FLOOR_DONOR = 'FldObj_AirWall_Player'
DARK_LINK_LOGIC_DONOR = 'Logic/DarkLinkStage_85ff.logic.root.ainb'
DEFEAT_FLAG_DONOR = 'Logic/InsideJabuJabuBelly_Level_Room_06_Prefab_336b.logic.module.ainb'
ARCHERY_HOST = PREFIX + 'ArcheryHost'
ARCHERY_DONOR = 'Npc_Gerudo_008'
ARCHERY_HOST_SHAPE = 'Npc_Gerudo_GEN_cct_Standing'
ARCHERY_HOST_PAGES = (
    'Just look at him roll. What a\nbeautiful, raw, majestic creature.',
    'We train all day to hit a target.\nHe comes through once and takes\nthe whole range with him.',
    'So you stalled him. What do you\nwant from me, a medal?',
    'Get out of my sight, little hero.\nAnd if my eyes are watering,\nit’s the dust. Keep walking.',
    "He does this, you know.\nWhen he's had enough, he just\npretends to be a statue.",
)
BOMB_FLOWER = 'Obj_BombFlower_A_03'
OCTO_UTILITY = PRIVATE[OCTO] + '.utility.root.ainb'
OCTO_UTILITY_DONOR = OCTO + '.utility.root.ainb'
OCTO_CLEANUP = PREFIX + 'OctoCleanup.logic.module'
OCTO_CLEANUP_DONOR = 'Logic/Enemy_MiddleBoss_BigOcto_Prefab_076e.logic.module.ainb'
OCTO_HEALTH_MULTIPLIER = 3
OCTO_CLEANUP_SECONDS = 3
ASSETS = Path(__file__).resolve().parent / 'assets'
GERUDO = 'GerudoFortress_Adult'
MEADOW = 'SacredForestMeadow_Child'
DEKU = 'InsideTheDekuTree'
FOREST = 'ForestTemple'


def age(child):
    return quest.presence(quest.CHILD, negated=not child)


def clone_pack(source, resource, tables, raw, api, edit, *, name=None):
    """Fork only the changed parameters so the donor fights retain their own data."""
    name = name or PRIVATE[source]
    stock = raw(f'Pack/Actor/{source}.pack.zs')
    sarc = api.zstool.Sarc(stock)
    files = {path: sarc.read(path) for path in sarc.names()}

    def private(path, change, *, donor=None):
        target = path.replace(source, name)
        if path == target or target in files:
            raise ValueError(f'Cannot fork {path} for {name}')
        donor = donor or path
        files[target] = change(files[donor])
        resource.need(target, len(files[target]) + max(resource.get(donor) - len(files[donor]), 8192))
        return target

    def param(path, change, *, donor=None):
        def encode(data):
            value = api.byml.loads(data)
            change(value)
            return api.byml.dumps(value)

        return private(path, encode, donor=donor)

    def actor_settings(actor):
        edit(source, actor['Components'], param, private)

    param(api.fmt.actor_path(source), actor_settings)
    for table in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO):
        donor, = [r for r in tables[table] if r['__RowId'] == source]
        tables[table].append(dict(donor, __RowId=name))
    path = f'Pack/Actor/{name}.pack.zs'
    data = api.zsmod.sarc_pack(files, like=stock)
    resource.need(path, len(data) + max(resource.get(f'Pack/Actor/{source}.pack.zs') - len(stock), 65536))
    return path, data


def set_damage_rate(data, source_type, target_type, multiplier, byml):
    """Update a float in ExternalDamageParameters.DamageRates (BYML hash map)."""
    _, keys, _, root = struct.unpack_from('<HIII', data, 2)
    reader = byml._Reader(data)
    names = reader.table(keys)

    def child(offset, key, node_type):
        if data[offset] != 0xC1:
            raise ValueError(f'Expected a BYML dictionary for {key}')
        for entry in range(offset + 4, offset + 4 + 8 * reader.u24(offset + 1), 8):
            if names[reader.u24(entry)] == key and data[entry + 3] == node_type:
                return struct.unpack_from('<I', data, entry + 4)[0]
        raise ValueError(f'Missing damage parameter {key}')

    external = child(root, 'ExternalDamageParameters', 0xC1)
    rates = child(external, 'DamageRates', 0x20)
    count = reader.u24(rates + 1)
    entries = {}
    for index in range(count):
        offset = rates + 4 + 8 * index
        if data[rates + 4 + 8 * count + index] == 0xD2:
            entries[struct.unpack_from('<I', data, offset)[0]] = offset + 4
    target = entries[target_type]
    source_rate, = struct.unpack_from('<f', data, entries[source_type])
    if source_rate <= 0:
        raise ValueError('Expected a positive source damage rate')
    return data[:target] + struct.pack('<f', source_rate * multiplier) + data[target + 4:]


def octo_damage(data, byml):
    """Use the standard hit checks for the Deku Tree encounter."""
    _, keys, _, root = struct.unpack_from('<HIII', data, 2)
    reader = byml._Reader(data)
    names = reader.table(keys)
    fields = {names[reader.u24(entry)]: entry + 4
              for entry in range(root + 4, root + 4 + 8 * reader.u24(root + 1), 8)}
    arrow, returning = (flags.name_hash(kind) for kind in ('Arrow', 'Boomerang'))
    data = bytearray(set_damage_rate(data, arrow, returning, 1., byml))
    for key in ('DamageCalculatorExtensionType', 'GuardCalculatorExtensionType'):
        if struct.unpack_from('<I', data, fields[key])[0] != flags.name_hash('BigOcto'):
            raise ValueError(f'Unexpected Big Octo {key}')
        struct.pack_into('<I', data, fields[key], flags.name_hash('None'))
    return bytes(data)


def enemy_packs(raw, resource, tables, api, dark_link):
    output = {}
    byml = api.byml

    donor = FORMAT.format('Default')
    table = byml.loads(raw(donor))
    table['$parent'] = api.fmt.work(donor)
    table['CellList'] = {
        key.replace('Arrow___', 'SlingshotBullet___', 1): dict(cell, RowKey='SlingshotBullet')
        for key, cell in table['CellList'].items() if key.startswith('Arrow___')
    }
    path = FORMAT.format(PREFIX + 'Meg')
    output[path] = byml.dumps(table)
    resource.need(path, len(output[path]) + max(resource.get(donor) - len(raw(donor)), 8192))
    poe_reaction = api.fmt.work(path)

    def damage_type(name):
        sarc = api.zstool.Sarc(raw(f'Pack/Actor/{name}.pack.zs'))
        path = f'GameBalance/AttackParam/{name}.game__gamebalance__AttackParam.bgyml'
        types = {attack['DamageType'] for attack in byml.loads(sarc.read(path))['AttackParams']}
        damage, = types
        return damage

    def base_attack(name):
        sarc = api.zstool.Sarc(raw(f'Pack/Actor/{name}.pack.zs'))
        path = f'Component/BowParam/{name}.game__component__BowParam.bgyml'
        return byml.loads(sarc.read(path))['BaseAttack']

    arrow, seed = map(damage_type, ('NormalArrow', 'Shootable_DekuSeed'))
    # Both projectiles use the same base multiplier, but the bow has twice
    # the weapon's BaseAttack. Compensate at the private Poe encounters.
    seed_multiplier = base_attack('Weapon_Range_Bow') / base_attack('Weapon_Range_SlingShot')

    def edit(source, components, param, private):
        if source == GERUDO_CLOCK_DONOR:
            for key in ('ActorHolderRef', 'ActorLogicNodeRef', 'BlackboardRef'):
                del components[key]
            ai_info = components['AIInfoRef'].removeprefix('?')
            components['AIInfoRef'] = '?' + param(ai_info, lambda info: info.update(
                RootAIRef=f'Work/AI/Root/{GERUDO_CLOCK}.root.ain'))
            private(f'AI/{source}.root.ainb', lambda _: (ASSETS / f'{GERUDO_CLOCK}.root.ainb').read_bytes())
            return

        if source == volvagia.STOCK:
            volvagia.edit(components, param, private, api)
            return

        stem = POE_SISTERS if source == JOELLE else source

        def fork_param(path, change):
            return param(path.replace(stem, source), change, donor=path)

        def fork_component(key, change):
            components[key] = '?' + fork_param(components[key].removeprefix('?'), change)

        def navi_utility(bsa, field, donor):
            source_ai = f'AI/{donor}'
            asset = donor.replace(source, PRIVATE[source])
            path = private(source_ai, lambda _: (ASSETS / asset).read_bytes())
            bsa[field] = 'Work/AI/Root/Enemy/' + Path(path).stem + '.ain'

        def fork_interrupt(bsa):
            scheduler_path = f'BSA/SchedulerParam/{stem}.game__bsa__SchedulerParam.bgyml'

            def interrupts(settings):
                interrupt = settings['InterruptSeqParam']
                if source == OCTO:
                    interrupt['IsBoomerangTrigOnly'] = False
                    interrupt['IsWeakPointHitReaciton'] = True
                elif source in (MEG, JOELLE):
                    interrupt['DamageReactionTable'] = poe_reaction
                else:
                    interrupt['IsForceInterruptDieOnLifeZero'] = True

            def scheduler(settings):
                path = f'BSA/InterruptSeqParam/{stem}.game__bsa__InterruptSeqParam.bgyml'
                settings['InterruptSeqParam'] = api.fmt.work(fork_param(path, interrupts))

            bsa['SchedulerParamPath'] = api.fmt.work(fork_param(scheduler_path, scheduler))
            if source == OCTO:
                utility = private(f'AI/{OCTO_UTILITY_DONOR}', lambda _: (ASSETS / OCTO_UTILITY).read_bytes())
                bsa['UtilityAinPath'] = 'Work/AI/Root/Enemy/' + Path(utility).name.removesuffix('.ainb') + '.ain'
            if source == DODONGO:
                utility = private(f'AI/{DODONGO_UTILITY_DONOR}', lambda _: (ASSETS / DODONGO_UTILITY).read_bytes())
                bsa['UtilityAinPath'] = 'Work/AI/Root/Enemy/' + Path(utility).name.removesuffix('.ainb') + '.ain'
            if source == MEG:
                navi_utility(bsa, 'NoCalcSkipUtilityAin', navi_balloon.MEG_AI)

        if source in (OCTO, MEG, DODONGO, JOELLE):
            fork_component('BSARef', fork_interrupt)
        if source == DARK_LINK:
            fork_component('BSARef', lambda bsa: navi_utility(bsa, 'PostSensorUtilityAinPath',
                                                            navi_balloon.DARK_LINK_AI))
        if source == OCTO:
            def blackboard(info):
                path = f'Component/Blackboard/BlackboardParamTable/{source}.engine__component__BlackboardParamTable.bgyml'

                def open_rear(table):
                    weak_point, = [entry for entry in table['BlackboardParamBoolArray']
                                   if entry['BBKey'] == 'Enemy_MiddleBoss_IsWeakPointOpen']
                    weak_point['InitVal'] = True

                tables_key = info['BlackboardParamTables']
                index = tables_key.index(api.fmt.work(path))
                tables_key[index] = api.fmt.work(param(path, open_rear))

            fork_component('BlackboardRef', blackboard)

            def physics(settings):
                controller_path = f'Phive/ControllerSetParam/{OCTO}.phive__ControllerSetParam.bgyml'

                def controller(settings):
                    # The stock rear cap and stun body stop projectiles before
                    # their sensors can reach WeakPoint_Ball. Keep their body
                    # collision against Link and let weapon contacts reach the sensor.
                    path = f'Phive/RigidBodyEntityParam/{OCTO}_AddBlockBack.phive__RigidBodyEntityParam.bgyml'
                    blocker = api.fmt.work(param(path, lambda body: body.update(EnableLayerHitMask='HitOnlyPlayer')))
                    for unit in settings['RigidBodyEntityNamePathAry']:
                        if unit['Name'] in ('AddBlockBack', 'StunBlockBody'):
                            unit['FilePath'] = blocker

                    path = f'Phive/RigidBodySensorParam/{OCTO}_WeakPoint.phive__RigidBodySensorParam.bgyml'
                    weak_point, = [unit for unit in settings['RigidBodySensorNamePathAry']
                                    if unit['Name'] == 'WeakPoint']
                    weak_point['FilePath'] = api.fmt.work(
                        param(path, lambda sensor: sensor.update(EnableLayerHitMask='EnemyReceipt')))

                settings['ControllerSetPath'] = api.fmt.work(param(controller_path, controller))

            fork_component('PhysicsRef', physics)

            def triple_health(settings):
                settings['MaxLife'] *= OCTO_HEALTH_MULTIPLIER

            def life(settings):
                health = f'Life/LifeParameters/{source}.game__life__LifeParameters.bgyml'
                settings['LifeParameters'] = api.fmt.work(param(health, triple_health))
                path = f'Life/DamageParameters/{source}.game__life__DamageParameters.bgyml'
                settings['DamageParameters'] = api.fmt.work(private(path, lambda data: octo_damage(data, byml)))

            fork_component('LifeRef', life)
        if source in (MEG, MEG_DUMMY, JOELLE):
            def life(settings):
                path = f'Life/DamageParameters/{stem}.game__life__DamageParameters.bgyml'
                settings['DamageParameters'] = api.fmt.work(
                    private(path.replace(stem, source), lambda data: set_damage_rate(data, arrow, seed, seed_multiplier, byml),
                            donor=path))

            fork_component('LifeRef', life)
        if source == JOELLE:
            def center_territory(settings):
                # The portrait room's offset would put her territory against
                # a wall. Center it around the old Floormaster position.
                settings['DefaultTerritory'].update(PosOffset={'X': 0., 'Y': 0., 'Z': 0.}, Radius=10., RadiusZ=10.)

            fork_component('NestRef', center_territory)
        if source == MEG:
            def holder(settings):
                settings['ActorHoldSettings']['MegDummy']['Actor'] = api.fmt.work(
                    api.fmt.actor_path(PRIVATE[MEG_DUMMY]))

            fork_component('ActorHolderRef', holder)
        if source != MEG_DUMMY:
            def parameters(settings):
                refs = settings['Components']

                def no_story_credit(common):
                    common.update(DefeatedNumGameDataHash=byml.U32(0), DefeatedNumGameDataName='')
                    if source in (DARK_LINK, JOELLE):
                        common['IsIncrementDefeatedNumOnDeath'] = False

                enemy = 'EnemyCommonParam'
                refs[enemy] = '?' + param(refs[enemy].removeprefix('?'), no_story_credit)
                if source == DARK_LINK:
                    reach = dark_link['battle_start_m']
                    refs['DarkLinkParam'] = '?' + param(refs['DarkLinkParam'].removeprefix('?'),
                                                       lambda value: value.update(BattleStartDistXZ=reach,
                                                                                  BattleStartDistXZAtPlayerAttack=reach + 2.))
                if source != DODONGO:
                    return

                def strip_story(common):
                    del common['EventStartParameters']['Die']
                    common['IsEnableBossSlowEffect'] = False

                key = 'DungeonBossCommonParam'
                refs[key] = '?' + param(refs[key].removeprefix('?'), strip_story)

            fork_component('GameParameterTableRef', parameters)

    output.update(clone_pack(source, resource, tables, raw, api, edit) for source in PRIVATE)
    return output


def barricade_bindings(count):
    return [f'{PREFIX}GerudoBarricade_{number}' for number in range(1, count + 1)]


def place_archery_host(scene, place, output, tables, raw, resource, api):
    import lake_talk

    actor_id, _ = fortress_visit.RIDING_STAFF[ARCHERY_DONOR]
    native, = [actor for actor in scene['Actors'] if actor['Hash'] == actor_id and actor['Gyaml'] == ARCHERY_DONOR]
    native['Presence'] = age(False)
    yaw = math.remainder(native['Rotate'][1] + math.pi, math.tau)
    host = place(scene, 'ArcheryHost', ARCHERY_HOST, native['Translate'], yaw, Presence=age(True))
    paths = (f'AI/{ARCHERY_HOST}.root.ainb', talk.flow_path(ARCHERY_HOST))
    compiled = {path: (ASSETS / Path(path).name).read_bytes() for path in paths}
    output.update(lake_talk.make_speaker(ARCHERY_HOST, ARCHERY_DONOR, ARCHERY_HOST_SHAPE, 'Wait', compiled,
                                         tables, resource, raw, api))
    return dict(hash=int(host['Hash']), donor_hash=int(actor_id), defeat_flag=flags.GERUDO_DODONGO_DEFEATED,
                position=host['Translate'], rotation=host['Rotate'])


def deku_panel(report, maps, api):
    donor = report['deku_fences']
    actor = donor['actor']
    scale = donor['placements']['boss']['scale']
    pack = api.zstool.Sarc(maps[f'Pack/Actor/{actor}.pack.zs'])
    shape = api.byml.loads(pack.read(api.paths(actor)['shape']))['AutoCalc']
    return actor, scale, shape


def place_dark_link(scene, config, arrival, place, group, output, report, maps, resource, api):
    position = config['position_xyz']
    x, _, z = arrival['position']
    yaw = math.atan2(x - position[0], z - position[2])
    room = quest.WELL_BASEMENT_ROOM
    boss = place(scene, 'DarkLink', PRIVATE[DARK_LINK], position, yaw,
                 Presence=age(False), Dynamic={'DefaultDungeonRoomIndex': room, 'Drop__DropTable': 'None'})

    shutter, = [a for a in scene['Actors'] if a['Hash'] == config['shutter_hash']
                and a['Gyaml'] == 'Obj_Well_SwitchShutter_A_01' and a['Dynamic']['DefaultDungeonRoomIndex'] == room]
    fence, scale, shape = deku_panel(report, maps, api)
    sink = .7
    ground = shutter['Translate'][1] + config['barricade_floor_offset_m']
    panel_pos = api.local_offset(shutter['Translate'], shutter['Rotate'], [0., 0., -config['barricade_offset_m']])
    panel_pos[1] = ground - shape['Min']['Y'] * scale[1] - .04 - sink
    panel = place(scene, 'WellBarricade', fence, panel_pos, shutter['Rotate'][1], scale,
                  Presence=age(False), Dynamic={'DefaultDungeonRoomIndex': room})
    group(scene, 'WellBarricade', f'Logic/Module/{WELL_GATE}/{WELL_LOGIC}.ain',
          ((PRIVATE[DARK_LINK], boss), (WELL_GATE, panel)))
    logic = f'Logic/{WELL_LOGIC}.ainb'
    output[logic] = (ASSETS / Path(logic).name).read_bytes()
    resource.need(logic, len(output[logic]) + 65536)
    return {'hash': int(boss['Hash']), 'actor': PRIVATE[DARK_LINK], 'room': room,
            'position': position, 'water_hash': config['water_hash'], 'defeat_flag': flags.WELL_DARK_LINK_DEFEATED,
            'shutter_hash': config['shutter_hash'], 'barricade': {'hash': int(panel['Hash']), 'actor': fence,
                                                               'ground_y': ground, 'sink_m': sink, 'logic': logic}}


def place_well_basin_floors(scene, source_scene, config, place, output, tables, resource, raw, api):
    from lake_details import make_runtime_actor

    pools = {a['Hash']: a for a in scene['Actors'] if a['Gyaml'] == WELL_BASIN_WATER}
    settings = config['basin_floors']
    surface = next(row for row in tables[api.fmt.ACTORINFO] if row['__RowId'] == WELL_BASIN_WATER)
    low, high = (surface[key] for key in ('ModelAabbMin', 'ModelAabbMax'))
    bounds = {'min': [low['X'], -.5, low['Z']], 'max': [high['X'], 0., high['Z']]}
    pack, _, _ = make_runtime_actor(WELL_BASIN_FLOOR, WELL_FLOOR_DONOR, None, tables, resource, raw, api,
                                    {'calc': 70., 'display': 70., 'load': 100.}, slab_bounds=bounds)
    output.update(pack)

    floors = []
    for pool_id in (config['water_hash'], *settings['other_pool_hashes']):
        pool = pools[pool_id]
        x, y, z = pool['Translate']
        rotation = pool.get('Rotate', [0.] * 3)
        sx, sy, sz = pool.get('Scale', [1.] * 3)
        if rotation[0] or rotation[2]:
            raise ValueError(f'Unexpected tilted Well basin {pool_id}')
        top = y + high['Y'] * sy - settings['below_surface_m']
        floor = place(scene, f'WellBasinFloor/{pool_id}', WELL_BASIN_FLOOR, [x, top, z], rotation[1],
                      (sx, 1., sz), Presence=age(False), Dynamic={'DefaultDungeonRoomIndex': quest.WELL_BASEMENT_ROOM})
        floors.append({'hash': int(floor['Hash']), 'water_hash': pool_id, 'position': floor['Translate'],
                       'rotation': rotation, 'scale': floor['Scale']})
    return {'actor': WELL_BASIN_FLOOR, 'model_donor': WELL_FLOOR_DONOR, 'source_scene': source_scene,
            'water_actor': WELL_BASIN_WATER, 'shape': api.paths(WELL_BASIN_FLOOR)['shape'],
            'below_surface_m': settings['below_surface_m'], 'placements': floors}


def barricade_layout(config, fortress, report, maps, api):
    """Line up the sunken Deku Tree fence panels across the road behind the owl."""
    arrival = report['warp_arrivals'][GERUDO]
    route, = [rail for rail in fortress['Rails'] if rail['Hash'] == arrival['approach_route_hash']]
    index, = [index for index, point in enumerate(route['Points'])
              if point['Hash'] == arrival['room_anchor_hash']]
    approach, beyond = [route['Points'][i]['Translate'] for i in (index, index - 1)]
    fraction = config['approach_fraction']
    center = [a + (b - a) * fraction for a, b in zip(approach, beyond, strict=True)]
    yaw = math.atan2(beyond[0] - approach[0], beyond[2] - approach[2])

    actor, scale, shape = deku_panel(report, maps, api)
    width = (shape['Max']['X'] - shape['Min']['X']) * scale[0]
    count = config['panels']
    overlap = config['overlap_m']
    if count < 1 or not 0 < overlap < width or not 0 < fraction < 1:
        raise ValueError('Invalid Gerudo barricade layout')
    # The Deku boss doorway placement embeds 0.7 m of panel below the floor.
    floor = center[1]
    center[1] = floor - shape['Min']['Y'] * scale[1] - .04 - .7
    pitch = width - overlap
    poses = [api.local_offset(center, [0., yaw, 0.], [(i - (count - 1) / 2) * pitch, 0., 0.])
             for i in range(count)]
    return actor, scale, poses, yaw, floor


def add(village, lake, shared, resource, raw, scene_path, api, config):
    import lake_details

    maps = village['maps']
    byml = api.byml
    tables = {path: byml.loads(shared[path]) for path in (api.fmt.ACTORINFO, api.fmt.GAMEACTORINFO)}
    output = enemy_packs(raw, resource, tables, api, config['dark_link'])

    def load(path):
        if path in maps:
            if lake['maps'].get(path) != maps[path]:
                raise ValueError(f'Expected shared encounter resource {path}')
            return byml.loads(maps[path])
        return byml.loads(raw(path))

    names = (DEKU, FOREST, GERUDO, MEADOW, 'KokiriForest_Adult', quest.FIRE, quest.SPIRIT)
    static, dynamic = ({name: load(scene_path(name, layer)) for name in names}
                       for layer in ('Static', 'Dynamic'))
    used, srts = farore_well.identity((*static.values(), *dynamic.values()))
    well_path = scene_path(quest.WELL, 'Static')
    well = load(well_path)
    well_dynamic = load(scene_path(quest.WELL, 'Dynamic'))
    well_ids, well_srts = farore_well.identity((well, well_dynamic))
    used.update(well_ids)
    srts.update(well_srts)
    start_positions = load(START_POS)
    arrivals = {}

    def place(scene, label, actor, pos, yaw=0., scale=(1., 1., 1.), **settings):
        lake_details.place(scene, actor, PREFIX + label, list(pos), [0., yaw, 0.], list(scale), used, srts, api)
        scene['Actors'][-1].update(settings)
        return scene['Actors'][-1]

    def links(actor, *targets):
        actor['Links'] = [{'Dst': a['Hash'], 'Gyaml': 'Reference', 'Name': 'Reference', 'Src': actor['Hash']}
                          for a in targets]

    def group(scene, label, logic, refs):
        scene['AiGroups'].append({
            'Hash': api.windmill_elevator.fresh_id(PREFIX + label + '/Logic', used),
            'Logic': logic,
            'References': [{'Id': name, 'Path': name, 'Reference': actor['Hash']} for name, actor in refs],
        })
        scene['AiGroups'].sort(key=lambda entry: entry['Hash'])

    def arrive(map_name, name, pos, yaw):
        actor_id = farore_well.place_start(start_positions[map_name], name, name, static[map_name],
                                           dynamic[map_name], list(pos), [0., yaw, 0.], api)
        arrivals[map_name] = {'name': name, 'hash': actor_id}
        path = scene_path(map_name, 'Dynamic')
        output[path] = byml.dumps(dynamic[map_name])

    fire_trial = volvagia.place(static[quest.FIRE], config['volvagia'], place, group, age(True), output, resource)
    fire_trial['scene'] = scene_path(quest.FIRE, 'Static')

    spirit = static[quest.SPIRIT]
    hand, = [actor for actor in dynamic[quest.SPIRIT]['Actors'] if actor['Hash'] == SPIRIT_FLOORMASTER]
    room = {'DefaultDungeonRoomIndex': SPIRIT_MIRROR_ROOM}
    if hand['Gyaml'] != 'Enemy_Floormaster_Truth' or hand['Dynamic'] != room or 'Presence' in hand:
        raise ValueError('Unexpected Floormaster in the Spirit Temple mirror room')
    hand['Presence'] = age(False)
    hand_path = scene_path(quest.SPIRIT, 'Dynamic')
    output[hand_path] = byml.dumps(dynamic[quest.SPIRIT])
    position = hand['Translate']
    joelle = place(spirit, 'Joelle', PRIVATE[JOELLE], position, -math.pi / 2, Presence=age(True),
                   Dynamic=dict(room, Drop__DropTable='None', IsStartForceBattle=True))
    home = place(spirit, 'JoelleHome', 'DestinationAnchor', position, -math.pi / 2,
                 Name='PoeSistersMoveToAnchor', Presence=age(True))
    links(joelle, home)
    request = place(spirit, 'JoelleDefeat', 'EventRequestActor', position, Presence=age(True),
                    Dynamic=dict(room, RequestEventName=JOELLE_EVENT))
    group(spirit, 'Joelle', f'Logic/Module/{PRIVATE[JOELLE]}/{JOELLE_LOGIC}.ain',
          ((PRIVATE[JOELLE], joelle), (JOELLE_REQUEST, request)))
    for path, overhead in ((f'Logic/{JOELLE_LOGIC}.ainb', 65536), (talk.flow_path(JOELLE_SPEECH), 8192)):
        output[path] = (ASSETS / Path(path).name).read_bytes()
        resource.need(path, len(output[path]) + overhead)

    def transition(origin, label, pos, yaw, destination, start, room=None):
        scene = static[origin]
        presence = age(True)
        area = place(scene, label + 'Area', 'Area', pos, yaw, (1.2, 2., 0.85), Presence=presence)
        x, y, z = pos
        anchor = place(scene, label + 'Go', 'DestinationAnchor',
                       (x + .25 * math.sin(yaw), y, z + .25 * math.cos(yaw)), yaw,
                       Name='FieldDungeonEntranceGo', Presence=presence)
        horse = place(scene, label + 'Horse', 'DestinationAnchor', pos, yaw,
                      Name='HorsePos', Presence=presence)
        # Child cannot mount here, but the common entrance actor expects HorsePos.
        request = place(scene, label, 'FieldAndDungeonEntranceEventRequestActor', pos, yaw,
                        Name=PREFIX + label, Presence=presence, Dynamic={
                            'FirstEventName': 'Dm_SY_BancChangeGo',
                            'NextBancParamNameAdult': destination,
                            'NextBancParamNameChild': destination,
                            'NextEventName': 'Dm_SY_BancChangeArrive',
                            'NextStartPosName': start,
                            'IsNoDisplayMapIcon': True,
                        })
        if room is not None:
            request['Dynamic']['DefaultDungeonRoomIndex'] = room
        links(request, anchor, horse)
        group(scene, label, ENTRANCE_LOGIC, (
            ('Area_6674', area), ('FieldAndDungeonEntranceEventRequestActor_57cf', request)))
        members = sorted(a['Hash'] for a in (area, anchor, horse, request))
        for key in ('SimultaneousGroups', 'FarDeleteGroups'):
            scene.setdefault(key, []).append(members)

    deku = static[DEKU]
    web, = [a for a in deku['Actors'] if a['Hash'] == 278772661473487189]
    x, y, z = web['Translate']
    center = [x, y + .18, z]
    octo_radius = config['big_octo']['orbit_radius_m']
    anchor = place(deku, 'OctoCenter', 'DestinationAnchor', center, Name='ReferenceStartPos',
                   Presence=age(False))
    octo_dynamic = {'DefaultDungeonRoomIndex': 0, 'Drop__DropTable': 'None', 'IsStartForceBattle': True}
    octo = place(deku, 'BigOcto', PRIVATE[OCTO], (x, center[1], z + octo_radius), math.pi / 2,
                 Dynamic=octo_dynamic, Presence=age(False))
    links(octo, anchor)
    group(deku, 'OctoCleanup', f'Logic/Module/{PREFIX}OctoCleanup/{OCTO_CLEANUP}.ain', ((PRIVATE[OCTO], octo),))
    octo_cleanup = f'Logic/{OCTO_CLEANUP}.ainb'
    output[octo_cleanup] = (ASSETS / Path(octo_cleanup).name).read_bytes()
    resource.need(octo_cleanup, len(output[octo_cleanup]) + 65536)
    door_spec = village['report']['deku_fences']['placements']['boss']
    door, = [actor for actor in deku['Actors'] if actor['Hash'] == door_spec['anchor']]
    if door_spec['room_id'] != quest.DEKU_BOSS_DOOR_ROOM:
        raise ValueError('Unexpected Deku Tree boss approach room')
    distance = config['big_octo']['boss_door_landing']['distance_m']
    rise = config['big_octo']['boss_door_landing']['rise_m']
    x, y, z = door['Translate']
    arrive(DEKU, quest.DEKU_BOSS_DOOR_START, (x, y + rise, z - distance), math.pi)

    kokiri = static['KokiriForest_Adult']
    mouth, = [a for a in kokiri['Actors'] if a['Hash'] == 5574516033530696245]
    mouth['Translate'] = config['big_octo']['adult_entrance_xyz']
    mouth['Scale'] = [2.9, 2., 1.9]
    entrance, = [a for a in kokiri['Actors'] if a['Hash'] == 11591212048579065524]
    entrance['Dynamic'].pop('InitEventFlag')
    entrance['Dynamic'].pop('InitEventName')
    go, = [a for a in kokiri['Actors'] if a['Hash'] == 15958844964917160656]
    mx, my, mz = mouth['Translate']
    go['Translate'] = [mx + .50, my, mz - .10]

    forest = static[FOREST]
    meg_config = config['meg']
    forest_actors = {actor['Hash']: actor for actor in forest['Actors']}
    bubbles = []
    for spec in meg_config['green_bubbles']:
        bubble = forest_actors[spec['hash']]
        native = bubble['Dynamic']
        if (bubble['Gyaml'], native['DefaultDungeonRoomIndex']) != ('Enemy_Bubble_Green', BLUE_CORRIDOR_ROOM):
            raise ValueError('Expected a green Bubble in the blue twisting corridor')
        # The original links put the skull on floors below the corridor after a fall.
        del bubble['Links']
        bubble['Translate'] = spec['position_xyz']
        native['DefaultDungeonRoomIndex'] = temple.POISON_ROOM
        bubbles.append(dict(hash=int(bubble['Hash']), room=temple.POISON_ROOM, position=bubble['Translate']))

    def place_meg(label, room, position, yaw, *, speaks_on_defeat=False):
        meg = place(forest, label, PRIVATE[MEG], position, yaw, Dynamic={
            'DefaultDungeonRoomIndex': room, 'Drop__DropTable': 'None', 'IsStartForceBattle': True})
        anchor = place(forest, label + 'Home', 'DestinationAnchor', position, Name='PoeSistersMoveToAnchor')
        links(meg, anchor)
        nodes = [(PRIVATE[MEG], meg)]
        module = MEG_LOGIC
        report = dict(room=room, hash=int(meg['Hash']), position=position)
        if speaks_on_defeat:
            request = place(forest, label + 'Defeat', 'EventRequestActor', position, Dynamic={
                'DefaultDungeonRoomIndex': room, 'RequestEventName': MEG_EVENT})
            nodes.append((MEG_REQUEST, request))
            module = MEG_DEFEAT_LOGIC
            report.update(defeat_request=int(request['Hash']), defeat_event=MEG_EVENT)
        group(forest, label, f'Logic/Module/{PREFIX}Meg/{module}.ain', nodes)
        return report

    meg = place_meg('Meg', temple.POISON_ROOM, meg_config['position_xyz'], -math.pi / 2)
    corridor_meg = place_meg('MegBlueCorridor', BLUE_CORRIDOR_END_ROOM, meg_config['second_appearance_xyz'],
                             math.pi, speaks_on_defeat=True)
    for module in (MEG_LOGIC, MEG_DEFEAT_LOGIC):
        path = f'Logic/{module}.ainb'
        output[path] = (ASSETS / f'{module}.ainb').read_bytes()
        resource.need(path, len(output[path]) + 65536)
    speech = talk.flow_path(MEG_SPEECH)
    output[speech] = (ASSETS / Path(speech).name).read_bytes()
    resource.need(speech, len(output[speech]) + 8192)

    # The normal temple door is above the meadow floor and needs the Hookshot.
    # The child entrance and exit land outside each other's trigger volumes.
    arrive(FOREST, temple.POISON_ROOM_START, (-8.31, 114.52, -59.5), math.pi / 2)
    arrive(MEADOW, PREFIX + 'MeadowReturn', (-6.95, 114.9, -97.1), math.pi)
    transition(MEADOW, 'PoisonRoomDoor', (-4.3, 114.4, -108.25), math.pi,
               FOREST, temple.POISON_ROOM_START)
    transition(FOREST, 'MeadowDoor', (-10.6, 114.5, -62.9), -math.pi / 2,
               MEADOW, PREFIX + 'MeadowReturn', room=temple.POISON_ROOM)

    fortress = static[GERUDO]
    track = config['king_dodongo']
    flowers = track['bomb_flower_positions']
    first_flower, *_, last_flower = flowers
    dx, dz = last_flower[0] - first_flower[0], last_flower[2] - first_flower[2]
    flower_span = math.hypot(dx, dz)
    southwest, northeast = track['southwest_runout_m'], track['northeast_runout_m']
    half_width = track['half_width_m']
    start_side = track['start_side_m']
    fraction = track['start_from_near_end']
    if (flower_span <= 0 or min(southwest, northeast) <= 0 or not 0 < fraction < 1
            or not 0 < half_width < (southwest + flower_span + northeast) / 2 or abs(start_side) >= half_width):
        raise ValueError('King Dodongo needs a rectangle centered on the bomb flowers')
    forward_x, forward_z = dx / flower_span, dz / flower_span

    def extend(pos, distance):
        return pos[0] + distance * forward_x, pos[1], pos[2] + distance * forward_z

    near, far = extend(first_flower, -southwest), extend(last_flower, northeast)

    def edge(pos, side):
        return pos[0] - side * forward_z, pos[1], pos[2] + side * forward_x

    # Native roll initialization expects four distinct, winding corners.
    # Two long legs carry the roll down the range and back with room for 90-degree turns.
    corners = (edge(far, half_width), edge(far, -half_width), edge(near, -half_width), edge(near, half_width))
    corner_actors = [place(fortress, 'Dodongo' + name + 'Corner', 'DestinationAnchor', pos,
                           Name='DodongoRoom' + name + 'Corner', Presence=age(True))
                     for name, pos in zip(('First', 'Second', 'Third', 'Fourth'), corners, strict=True)]
    center_pos = [a + fraction * (b - a) for a, b in zip(near, far, strict=True)]
    center_pos[1] += .1
    dodongo_pos = edge(center_pos, start_side)
    dodongo = place(fortress, 'KingDodongo', PRIVATE[DODONGO], dodongo_pos, math.atan2(dx, dz),
                    Presence=age(True), Dynamic={'Drop__DropTable': 'None', 'IsStartForceBattle': True})
    links(dodongo, *corner_actors)
    child_pos = track['child_arrival_xyz']
    child_yaw = math.atan2(dodongo_pos[0] - child_pos[0], dodongo_pos[2] - child_pos[2])
    arrive(GERUDO, quest.GERUDO_CHILD_START, child_pos, child_yaw)
    clock = place(fortress, 'GerudoMorning', GERUDO_CLOCK, flowers[1], Presence=age(True), Bakeable=False)
    flower_hashes = [int(place(fortress, f'GerudoBombFlower{index}', BOMB_FLOWER, pos,
                               Presence=age(True))['Hash'])
                     for index, pos in enumerate(flowers, 1)]

    wall_config = track['barricade']
    fence, scale, poses, yaw, floor = barricade_layout(wall_config, fortress, village['report'], maps, api)
    bindings = barricade_bindings(wall_config['panels'])
    panels = [place(fortress, binding.removeprefix(PREFIX), fence, pose, yaw, scale, Presence=age(True))
              for binding, pose in zip(bindings, poses, strict=True)]
    group(fortress, 'GerudoBarricade', f'Logic/Module/{PREFIX}GerudoBarricade/{DODONGO_LOGIC}.ain',
          ((PRIVATE[DODONGO], dodongo), *zip(bindings, panels, strict=True)))
    logic_path = f'Logic/{DODONGO_LOGIC}.ainb'
    output[logic_path] = (ASSETS / Path(logic_path).name).read_bytes()
    resource.need(logic_path, len(output[logic_path]) + 65536)
    host = place_archery_host(fortress, place, output, tables, raw, resource, api)
    dark_link = place_dark_link(well, config['dark_link'], village['report']['warp_arrivals'][quest.WELL],
                                place, group, output, village['report'], maps, resource, api)
    basin_floors = place_well_basin_floors(well, well_path, config['dark_link'], place, output, tables, resource, raw,
                                          api)
    output[well_path] = byml.dumps(well)
    for path, rows in tables.items():
        data = byml.dumps(sorted(rows, key=lambda row: row['__RowId']))
        resource.need(path, resource.get(path) + len(data) - len(shared[path]))
        shared[path] = data
    output.update({scene_path(name, 'Static'): byml.dumps(scene) for name, scene in static.items()})
    output[START_POS] = byml.dumps(start_positions)
    report = {
        'status': 'Experimental. Offline resource checks only. Dungeon placements use the standard maps.',
        'volvagia': fire_trial,
        'joelle': {'scene': scene_path(quest.SPIRIT, 'Static'), 'room': SPIRIT_MIRROR_ROOM,
                   'actor': PRIVATE[JOELLE], 'hash': int(joelle['Hash']), 'position': joelle['Translate'],
                   'age': 'child', 'donor_actor': JOELLE, 'donor_scene': scene_path(FOREST, 'Static'),
                   'donor_hash': JOELLE_DONOR_HASH, 'shapes': ['Enemy_Poe_Sisters_Standing', 'Enemy_Poe_Tgt'],
                   'adult_floormaster': {'scene': hand_path, 'hash': int(hand['Hash'])},
                   'defeat_request': int(request['Hash']), 'defeat_event': JOELLE_EVENT},
        'big_octo': {'scene': scene_path(DEKU, 'Static'), 'room': 0, 'hash': int(octo['Hash']),
                     'actor': PRIVATE[OCTO], 'donor_actor': OCTO,
                     'donor_scene': scene_path('InsideJabuJabuBelly', 'Static'),
                     'donor_hash': 16747964780562462032, 'center': center, 'radius_m': octo_radius,
                     'shapes': [OCTO, OCTO + '_WeakPoint'],
                     'age': 'adult', 'rear_collision': 'HitOnlyPlayer',
                     'health_multiplier': OCTO_HEALTH_MULTIPLIER,
                     'cleanup_seconds': OCTO_CLEANUP_SECONDS, 'cleanup_logic': octo_cleanup,
                     'boss_door_arrival': dict(arrivals[DEKU], room=quest.DEKU_BOSS_DOOR_ROOM)},
        'meg': {'scene': scene_path(FOREST, 'Static'), **meg,
                'actor': PRIVATE[MEG], 'donor_actor': MEG,
                'donor_scene': scene_path(FOREST, 'Static'), 'donor_hash': 15753608770233591832,
                'shapes': ['Enemy_Poe_Sisters_Standing', 'Enemy_Poe_Tgt'],
                'second_appearance': corridor_meg, 'moved_green_bubbles': bubbles,
                'slingshot_effect': 'Match regular arrow damage and hit reactions'},
        'dark_link': dict(dark_link, scene=well_path, donor_actor=DARK_LINK,
                          donor_scene=scene_path('WaterTemple', 'Static'), donor_hash=5292890785803316934,
                          shape=DARK_LINK + '_cct', age='adult', basin_floors=basin_floors),
        'king_dodongo': {'scene': scene_path(GERUDO, 'Static'), 'hash': int(dodongo['Hash']),
                         'actor': PRIVATE[DODONGO], 'donor_actor': DODONGO,
                         'donor_scene': scene_path('DodongoCavern', 'Static'),
                         'donor_hash': 14111865264241563730, 'age': 'child',
                         'shapes': [DODONGO + '_Tgt_Body', DODONGO + '_Tgt_Tongue'],
                         'corners_xyz': corners, 'position': dodongo_pos, 'half_width_m': half_width,
                         'child_arrival': dict(arrivals[GERUDO], position=child_pos, yaw=child_yaw), 'archery_host': host,
                         'entry_clock': {'actor': GERUDO_CLOCK, 'hash': int(clock['Hash']), 'hour': GERUDO_HOUR,
                                         'donor_actor': GERUDO_CLOCK_DONOR, 'donor_hash': volvagia.STOCK_ROCKS,
                                         'donor_scene': scene_path(quest.FIRE, 'Static')},
                         'bomb_flowers': {'hashes': flower_hashes, 'actor': BOMB_FLOWER,
                                          'donor_scene': scene_path('DodongoCavern', 'Static'),
                                          'donor_hash': 16232085853275649945},
                         'barricade': {'actor': fence, 'hashes': [int(panel['Hash']) for panel in panels],
                                       'ground_y': floor, 'sink_m': .7, 'logic': logic_path,
                                       'defeat_flag': flags.GERUDO_DODONGO_DEFEATED, 'clear_at_health': 0}},
        'arrivals': arrivals,
        'outputs': sorted(output),
    }
    for edition in (village, lake):
        edition['maps'].update(output)
        edition['report']['encounters'] = report


def compile_poe_logic(romfs):
    """Bind the Poe fights and request dialogue from their native defeat signals."""
    from ainb import AINB
    from evfl.common import ActorIdentifier

    def compile_module(module, donor, boss, kind, appear, request=None):
        native = AINB.from_binary((romfs / donor).read_bytes()).as_dict()
        stock_boss, = [node for node in native['Nodes'] if node['Name'] == kind]
        native.pop('Expressions', None)
        graph = dict(native, Filename=module, Nodes=[], Blackboard={'F32': []}, Modules=[],
                     **{'Blackboard ID': zlib.crc32(module.encode()), 'Replacement Table': []})

        def binding(template, name):
            node = fortress_visit.add_node(graph, template)
            node.update(Queries=[], Plugs={})
            node['Properties']['String'][0]['Default Value'] = name
            for slot in node['Parameters']['Inputs']['Bool']:
                slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
            return node

        poe = binding(stock_boss, boss)
        for slot in poe['Parameters']['Inputs']['Bool']:
            slot['Default Value'] = slot['Name'] in (appear, 'Logic_Create')
        if request is not None:
            stock_request, = [node for node in native['Nodes'] if node['Name'] == 'ActorLogicEventRequestActor'
                              and node['Properties']['String'][0]['Default Value'] == request[0]]
            event = binding(stock_request, request[1])
            dead_index, = [index for index, slot in enumerate(poe['Parameters']['Outputs']['Bool'])
                           if slot['Name'] == 'Dead' and slot['Is Output']]
            fortress_visit.bind_bool(event, 'EventRequestTrigger', (poe['Node Index'], dead_index))
        data = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(data).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{module} failed its round-trip check')
        (ASSETS / f'{module}.ainb').write_bytes(data)

    meg = (MEG_LOGIC_DONOR, PRIVATE[MEG], 'ActorLogicPoeMeg', 'IsStartForceBattle')
    compile_module(MEG_LOGIC, *meg)
    compile_module(MEG_DEFEAT_LOGIC, *meg, request=('EventRequestActor_bf1c', MEG_REQUEST))
    compile_module(JOELLE_LOGIC, JOELLE_LOGIC_DONOR, PRIVATE[JOELLE], 'ActorLogicPoeSisters', 'IsAppearWhenCreate',
                   request=('EventRequestActor_433c', JOELLE_REQUEST))

    def system_text(chart):
        # Keep the defeat text on a speaker that survives the enemy actor.
        speaker, = chart.actors
        speaker.identifier = ActorIdentifier('SystemTextNPC')
        del speaker.params.data['ExceptionalBindType']

    for name, pages in ((MEG_SPEECH, MEG_PAGES), (JOELLE_SPEECH, JOELLE_PAGES)):
        speech = talk.flowchart(name, talk.message_file(name), talk.pages_table(pages), configure=system_text)
        (ASSETS / Path(talk.flow_path(name)).name).write_bytes(speech)


def compile_gerudo_clock(romfs):
    from ainb import AINB
    from build_row import zsmod, zstool

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    donor = (romfs / 'Pack/Actor/EventWorldManagerController.pack.zs').read_bytes()
    pack = zstool.Sarc(zsmod.unzs(donor, dictionaries)[0])
    world = AINB.from_binary(pack.read('AI/EventWorldManagerController.event.root.ainb')).as_dict()
    trigger, = [cmd for cmd in world['Commands'] if cmd['Name'] == 'EventTrigger_SetTime']
    action, = world['Nodes'][trigger['Root Node Index']]['Plugs']['Child']
    setter = world['Nodes'][action['Node Index']]
    if setter['Name'] != 'ExecuteWmSetTime':
        raise ValueError('Unexpected world clock action')

    path = f'{GERUDO_CLOCK}.root.ainb'
    clock = talk.graph(path, 'Root')
    # The invisible child-only actor runs once when the fortress loads.
    # Keeping the clock out of the arrival events covers every entry route.
    root = talk.node(path, 0, 'Element_SplitTiming', props={'Int': [talk.prop('ChildStateSyncPolicy', 0)]})
    root['Plugs']['Child'] = [{'Name': phase, 'Node Index': index}
                              for phase, index in (('Enter', 1), ('Update', 2), ('Leave', 2))]
    clock['Nodes'] = [root, talk.node(path, 1, 'UserDefined', setter['Name'], inputs={
        'Int': [talk.input_value('TimeHour', GERUDO_HOUR), talk.input_value('TimeMin', 0)]}),
        talk.node(path, 2, 'UserDefined', 'ExecuteGenericDummyAction')]
    binary = AINB.from_dict(clock).to_binary()
    if AINB.from_binary(binary).as_dict()['Nodes'] != clock['Nodes']:
        raise ValueError('Gerudo clock failed its round-trip check')
    (ASSETS / path).write_bytes(binary)


def compile_archery_host():
    from evfl.util import make_index

    def configure(chart):
        alive, last_alive, defeated, *_ = chart.events
        last_alive.data.nxt = make_index(None)
        talk.select_talk_by_flag(chart, flags.GERUDO_DODONGO_DEFEATED, defeated, alive)

    actor = ARCHERY_HOST
    talk.compile_assets(actor, ASSETS, talk.message_file(actor), list(talk.pages_table(ARCHERY_HOST_PAGES)),
                        interaction=talk.interaction_graph(actor, actor), configure=configure)


def compile_octo_utility(romfs):
    from ainb import AINB
    from build_row import zstool, zsmod

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    pack_raw = zsmod.unzs((romfs / f'Pack/Actor/{OCTO}.pack.zs').read_bytes(), dictionaries)[0]
    pack = zstool.Sarc(pack_raw)
    graph = AINB.from_binary(pack.read(f'AI/{OCTO_UTILITY_DONOR}')).as_dict()
    material, = [node for node in graph['Nodes'] if node['Name'] == 'ExecuteBigOctoWeakPointMaterial']
    parent, = [node for node in graph['Nodes'] if any(plug['Node Index'] == material['Node Index']
                                                     for plug in node['Plugs'].get('Child', []))]
    # Skip the native utility that switches the weak point's material during
    # the run. The stock sphere and lock-on keep following the rear bone.
    parent['Plugs']['Child'] = [plug for plug in parent['Plugs']['Child']
                                if plug['Node Index'] != material['Node Index']]
    graph['Filename'] = OCTO_UTILITY.removesuffix('.ainb')
    data = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(data).as_dict() != graph:
        raise ValueError('Big Octo utility failed its round-trip check')
    (ASSETS / OCTO_UTILITY).write_bytes(data)


def compile_octo_cleanup(romfs):
    from ainb import AINB

    def graph_from(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    native = graph_from(OCTO_CLEANUP_DONOR)
    stock_octo, = [node for node in native['Nodes'] if node['Name'] == 'ActorLogicEnemyMiddleBossBigOcto']
    stage = graph_from('Logic/BigOctoStage_3c90.logic.root.ainb')
    delay, = [node for node in stage['Nodes'] if node['Name'] == 'HoldGeneralDelayBool']
    well = graph_from('Logic/BottomOfTheWell_Level_Room_10_Prefab_c648.logic.module.ainb')
    latch, = [node for node in well['Nodes'] if node['Name'] == 'OperateORFixInputTrue']
    native.pop('Expressions', None)
    graph = dict(native, Filename=OCTO_CLEANUP, Nodes=[], Blackboard={'F32': []}, Modules=[],
                 **{'Blackboard ID': zlib.crc32(OCTO_CLEANUP.encode()), 'Replacement Table': []})
    boss = fortress_visit.add_node(graph, stock_octo)
    boss.update(Queries=[], Plugs={})
    boss['Properties']['String'][0]['Default Value'] = PRIVATE[OCTO]
    for slot in boss['Parameters']['Inputs']['Bool']:
        slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})

    # In Jabu-Jabu the death request starts a cutscene. Latch it here so
    # deletion proceeds even when the defeat signal is only brief.
    outputs = boss['Parameters']['Outputs']['Bool']
    death = {slot['Name']: (boss['Node Index'], index) for index, slot in enumerate(outputs)
             if slot['Name'] in ('IsDeathEventPlay', 'Dead')}
    for _, port in death.values():
        outputs[port]['Is Output'] = True
    defeated = fortress_visit.bool_gate(graph, latch, death['IsDeathEventPlay'], death['Dead'])
    timer = fortress_visit.add_node(graph, delay)
    timer['Parameters']['Inputs']['Float'][0]['Default Value'] = 60.0 * OCTO_CLEANUP_SECONDS
    fortress_visit.bind_bool(timer, 'Bool', defeated)
    cleanup = timer['Node Index'], 0
    invert, = [node for node in graph_from(temple.INVERT_BOOL_DONOR)['Nodes'] if node['Name'] == 'OperateInvertBool']
    invert = fortress_visit.add_node(graph, invert)
    fortress_visit.bind_bool(invert, 'Bool', cleanup)
    fortress_visit.bind_bool(boss, 'Logic_Create', (invert['Node Index'], 0))
    fortress_visit.bind_bool(boss, 'Logic_Delete', cleanup)
    data = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(data).as_dict()['Nodes'] != graph['Nodes']:
        raise ValueError('Big Octo cleanup failed its round-trip check')
    (ASSETS / f'{OCTO_CLEANUP}.ainb').write_bytes(data)


def compile_dodongo_utility(romfs):
    from ainb import AINB
    from build_row import zstool, zsmod

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')

    def load_graph(pack_path, member):
        raw = zsmod.unzs((romfs / pack_path).read_bytes(), dictionaries)[0]
        return AINB.from_binary(zstool.Sarc(raw).read(member)).as_dict()

    graph = load_graph(f'Pack/Actor/{DODONGO}.pack.zs', f'AI/{DODONGO_UTILITY_DONOR}')
    graph['Filename'] = DODONGO_UTILITY.removesuffix('.ainb')
    nodes = graph['Nodes']
    root, = [command['Root Node Index'] for command in graph['Commands'] if command['Name'] == 'Root']

    # Volvagia's utility checks its own current life every frame, including
    # before its scripted death. Use the same check with a zero threshold.
    donor = load_graph('Pack/Actor/Enemy_DungeonBoss_Volvagia.pack.zs',
                       'AI/Enemy_DungeonBoss_Volvagia.utility.root.ainb')['Nodes']
    life, = [node for node in donor if node['Name'] == 'QueryGetLife']
    compare, = [node for node in donor if node['Name'] == 'QueryMathEqualS32' and life['Node Index'] in node['Queries']]
    selector = next(node for node in donor if node['Node Type'] == 'Element_BoolSelector' and 'Generic' in node['Plugs'])
    library = load_graph('Pack/AI.Global.Product.111.pack.zs', 'AI/Kokko.action.getangry.module.ainb')['Nodes']
    writer, = [node for node in library if node['Name'] == 'OneShotSetNonStructGameDataBool'
               and node['Parameters']['Inputs']['Bool'][0]['Default Value']]

    life = fortress_visit.add_node(graph, life)['Node Index']
    compare = fortress_visit.add_node(graph, compare)
    current, threshold = compare['Parameters']['Inputs']['Int']
    current['Node Index'] = life
    threshold['Default Value'] = 0
    compare['Plugs']['Int'][0]['Node Index'] = life
    compare['Queries'] = [life]
    writer = fortress_visit.add_node(graph, writer)
    writer['Parameters']['Inputs']['String'][0]['Default Value'] = flags.GERUDO_DODONGO_DEFEATED
    idle = fortress_visit.add_node(graph, next(node for node in nodes if node['Name'] == 'ExecuteGenericDummyAction'))
    branch = fortress_visit.add_node(graph, selector)
    fortress_visit.bind_bool(branch, 'Input', (compare['Node Index'], 0))
    branch['Plugs']['Child'] = [{'Name': 'True', 'Node Index': writer['Node Index']},
                                {'Name': 'False', 'Node Index': idle['Node Index']}]
    nodes[root]['Plugs']['Child'].append({'Name': '', 'Node Index': branch['Node Index']})
    data = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(data).as_dict() != graph:
        raise ValueError('King Dodongo utility failed its round-trip check')
    (ASSETS / DODONGO_UTILITY).write_bytes(data)


def compile_defeat_gate(romfs, module, boss_name, barricades, defeat_flag, *, dark_link=False):
    from ainb import AINB

    def graph_from(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = graph_from(DODONGO_LOGIC_DONOR)
    # The cavern uses ActorLogicSimpleActor for King Dodongo. Its corpse
    # binding provides the same input ports with only Logic_Create wired.
    actor = graph['Nodes'][2]
    native = graph_from(temple.FLAG_GATE_DONOR)['Nodes']
    gate = native[1]
    inv, = [node for node in graph_from(temple.INVERT_BOOL_DONOR)['Nodes']
            if node['Name'] == 'OperateInvertBool']
    writer = graph_from(DEFEAT_FLAG_DONOR)['Nodes'][13]
    if (actor['Name'], gate['Name'], writer['Name']) != (
            'ActorLogicSimpleActor', 'HoldGameDataGetBoolSimple', 'TriggerGameDataSetBoolTrue'):
        raise ValueError('Unexpected stock logic for the Gerudo barricade')
    boss_template = actor
    if dark_link:
        boss_template, = [node for node in graph_from(DARK_LINK_LOGIC_DONOR)['Nodes']
                          if node['Name'] == 'ActorLogicDarkLink']
    graph.update(Filename=module, Nodes=[], Modules=[], Blackboard={'F32': []})
    graph['Blackboard ID'] = zlib.crc32(module.encode())
    flag = fortress_visit.add_node(graph, gate)
    flag['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
    flag['Parameters']['Inputs']['String'][0]['Default Value'] = defeat_flag
    clear = flag['Node Index'], 0
    invert = fortress_visit.add_node(graph, inv)
    fortress_visit.bind_bool(invert, 'Bool', clear)
    uncleared = invert['Node Index'], 0
    boss_create = uncleared
    if not dark_link:
        # Remember the flag at map load. The boards respond immediately to
        # zero health, while the current Dodongo stays in his statue pose.
        stock = graph_from('Logic/InsideJabuJabuBelly_Level_Room_17_Prefab_25e3.logic.module.ainb')
        initial, = [node for node in stock['Nodes'] if node['Name'] == 'OperateAND'
                    and any(p['Name'] == 'UpdateOnce' and p['Default Value']
                            for p in node['Parameters']['Inputs']['Bool'])]
        initial = fortress_visit.add_node(graph, initial)
        fortress_visit.bind_bool(initial, 'BoolMulti', uncleared)
        boss_create = initial['Node Index'], 1

    for binding in (boss_name, *barricades):
        node = fortress_visit.add_node(graph, boss_template if binding == boss_name else actor)
        node['Properties']['String'][0]['Default Value'] = binding
        if binding == boss_name:
            fortress_visit.bind_bool(node, 'Logic_Create', boss_create)
            if dark_link:
                (port, dead), = [(index, value) for index, value in enumerate(node['Parameters']['Outputs']['Bool'])
                                 if value['Name'] == 'Dead']
                dead['Is Output'] = True
                boss_dead = node['Node Index'], port
        else:
            fortress_visit.bind_bool(node, 'Logic_Create', uncleared)
            fortress_visit.bind_bool(node, 'Logic_Delete', clear)

    if dark_link:
        both, age_check = native[2], native[4]
        if (both['Name'], age_check['Name']) != ('OperateAND', 'HoldIsChildhoodOrAdulthood'):
            raise ValueError('Unexpected stock age gate for the Well encounter')
        adult = fortress_visit.add_node(graph, age_check)['Node Index'], 0
        boss_dead = fortress_visit.bool_gate(graph, both, boss_dead, adult)
        write = fortress_visit.add_node(graph, writer)
        write['Parameters']['Inputs']['String'][0]['Default Value'] = defeat_flag
        fortress_visit.bind_bool(write, 'IsDrive', boss_dead)
    data = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(data).as_dict()['Nodes'] != graph['Nodes']:
        raise ValueError(f'{module} failed its round-trip check')
    (ASSETS / f'{module}.ainb').write_bytes(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--romfs', required=True, type=Path)
    romfs = parser.parse_args().romfs
    navi_balloon.compile_assets(romfs, ASSETS)
    compile_poe_logic(romfs)
    compile_archery_host()
    compile_gerudo_clock(romfs)
    compile_octo_utility(romfs)
    compile_octo_cleanup(romfs)
    compile_dodongo_utility(romfs)
    config = json.loads((ASSETS.parent.parent / 'row.json').read_text())
    volvagia.compile_assets(romfs, config['encounters']['volvagia'])
    farore_well.flow.compile_arrival_sequence(romfs, config['forest_courtyard']['room_id'])
    count = config['encounters']['king_dodongo']['barricade']['panels']
    compile_defeat_gate(romfs, DODONGO_LOGIC, PRIVATE[DODONGO], barricade_bindings(count), flags.GERUDO_DODONGO_DEFEATED)
    compile_defeat_gate(romfs, WELL_LOGIC, PRIVATE[DARK_LINK], (WELL_GATE,), flags.WELL_DARK_LINK_DEFEATED, dark_link=True)
    from evfl import EventFlow

    warp_asset = ASSETS / farore_well.flow.ASSET
    warp = EventFlow()
    warp.read(warp_asset.read_bytes())
    farore_well.flow.add_encounter_arrivals(warp.flowchart)
    warp_asset.write_bytes(farore_well.flow.encode_warp(warp))
