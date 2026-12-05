"""Shared mirror and hatch logic for the six Light Temple basements."""
import math
from pathlib import Path

import character_talk as talk
import fortress_visit as logic
import light_temple_encounters as combat
import light_temple_echo as echo
import light_temple_rauru as rauru
import light_temple_spell as spell
import light_temple_upgrades as upgrades
import navi_balloon


MODULE = 'Logic/LightTemple_Floor01Mirrors.logic.module.ainb'
MEMORY_MODULE = MODULE.replace('Floor01', 'Floor02')
LATER_MODULES = tuple(MODULE.replace('Floor01', f'Floor{floor:02d}') for floor in range(3, 7))
MODULES = (MODULE, MEMORY_MODULE, *LATER_MODULES)
MEMORY_FLAGS = ('LightTemple_02_WestNorthMemoryExposed', 'LightTemple_02_WestSouthMemoryExposed')
ZORA_MEMORY_FLAGS = ('LightTemple_03_WestNorthMemoryExposed', 'LightTemple_03_WestSouthMemoryExposed')
GORON_MEMORY_FLAGS = ('LightTemple_04_WestNorthMemoryExposed', 'LightTemple_04_WestSouthMemoryExposed')
KOKIRI_MEMORY_FLAGS = ('LightTemple_05_WestNorthMemoryExposed', 'LightTemple_05_WestSouthMemoryExposed')
KOKIRI_FLOOR = 4
REFLECTION_RECEIVER = 'LightTemple_KokiriReflectionReceiver'
SPIRIT = 'Banc/SpiritTemple/SpiritTemple_Static.bcett.byml.zs'
FLOOR_SWITCH = 'LightTemple_FloorSwitch'
SHORT_CUE_DONOR = 'Logic/FireTemple_Level_Room_05_Prefab_25b3.logic.module.ainb'
SWITCH_SOURCE = 'Obj_Stepswitch_A_03'
SWITCH_SCENE = 'Banc/DodongoCavern/DodongoCavern_Static.bcett.byml.zs'
MIRROR = 'Obj_SpiritTemple_CapstanMirror_A_01'
SHAFT = 'LightTemple_SideShaft'
STOCK_SHAFT = 'Obj_SpiritTemple_RayShaft_A_01'
OCCLUSION_DONOR = 'Obj_SpiritTemple_RayShaft_A_02'
BEAM = 'EftLoc_InsideTheDekuTree_DekuBrothers_LightShaft_00'
BEAM_SCENE = 'Banc/InsideTheDekuTree/InsideTheDekuTree_Static.bcett.byml.zs'
BEAM_HASH = 7915747167291383927
AMPLIFIER = 'LocationalLight_Amplifier_ParamChangeActor'
AMPLIFIER_HASH = 16750057598310896856
AMPLIFIER_SETTING = 'Game/LocationalLightAmplifierSetting/LightTemple_01_Alcove.game__gfx__LocationalLightAmplifierSetting.bgyml'
FLOOR_GLOW = 'LightTemple_FloorGlow'
FLOOR_GLOW_SETTING = AMPLIFIER_SETTING.replace('LightTemple_01_Alcove', FLOOR_GLOW)
ALCOVE_GLOWS = ('LightTemple_01_NorthGlow', 'LightTemple_01_SouthGlow')
GLOBE_POINT = 'System/GameGraphics/LocationalLightPointSetting/LightTemple_01_Globes.game__gfx__LocationalLightPointSetting.bgyml'
WITNESS_GLOW = 'LightTemple_01_WitnessGlow'
WITNESS_POINT = GLOBE_POINT.replace('Globes', 'Witness')
WITNESS_RAY = 'LightTemple_WitnessRay'
WITNESS_RAY_LENGTH = 7.5
WITNESS_RAY_RADIUS = .38
SUN = 'Obj_SolarSwitch_A_02'
SAGE_RECEIVER = 'LightTemple_SageLightReceiver'
FOG = 'VolumeFogArea'
FOG_BINDING = 'EntranceWhiteMist'
FOG_SOURCE_SCENE = 'Banc/WaterTemple/WaterTemple_Static.bcett.byml.zs'
FOG_SOURCE_HASH = 4244504384114051317
FOG_SOURCE_NAME = 'SceneConnectArea_WaterTemple_01'
FOG_NAME = 'LightTemple_01_WhiteMist'
FOG_PATH = f'System/GameGraphics/VolumeFogAreaParam/{FOG_NAME}.game__gfx__VolumeFogAreaParam.bgyml'
THIN_FOG_BINDING = 'ThinWhiteMist'
THIN_FOG_NAME = 'LightTemple_01_ThinMist'
THIN_FOG_PATH = FOG_PATH.replace(FOG_NAME, THIN_FOG_NAME)
VEIL = 'LightTemple_01_WitnessVeil'
VEIL_PATH = FOG_PATH.replace(FOG_NAME, VEIL)
FOG_LOGIC = 'Logic/BongoBongoStage_b408.logic.root.ainb'
DAIS = 'LightTemple_EmblemPedestal'
DAIS_SOURCE = 'Obj_TimeTemple_MasterSwordBase_A_01'
DAIS_SHAPE = DAIS_SOURCE + '__Physical'
DAIS_SCENE = 'Banc/Market/Market_Adult_Dynamic.bcett.byml.zs'
DAIS_HASH = 17243871934430695967
WINDOW_PANEL = 'LightTemple_PedestalTop'
WINDOW_PANEL_SOURCE = 'Land_Dream_BossPedestal_A_01'
WINDOW_PANEL_SCENE = 'Banc/DreamWorld/EnemyMuseum_Dynamic.bcett.byml.zs'
WINDOW_PANEL_HASH = 4128318131467394193
WINDOW_SOURCE = 'Land_ForestTemple_StainedGlass_A_02'
WINDOW_SCENE = 'Banc/ForestTemple/ForestTemple_Dynamic.bcett.byml.zs'
WINDOW_HASHES = (16437803214740169776, 12789530952767344838)
EMBLEM = 'LightTemple_LightEmblem'
EMBLEM_SOURCE = 'Item_Medal_Light'
TRAP = 'PedestalFloorHatch'
DROP_MASK = 'HatchDarkness'
DORMANT = 'LightTemple_DormantGlobe'
PACK_ACTORS = (DORMANT, SHAFT, DAIS, WINDOW_PANEL, EMBLEM, FLOOR_SWITCH, SAGE_RECEIVER, WITNESS_RAY,
               REFLECTION_RECEIVER, *rauru.PACK_ACTORS)
SIDES = ('WestNorth', 'WestSouth')
SIDE_REFLECTIONS = tuple(side + 'Reflection' for side in SIDES)
ROTATOR_MAGIC = 'ZeldaMagicAtRotator'
SWITCH_FLAGS = tuple(f'LightTemple_01_{side}Switch' for side in SIDES)
REVEALED = 'LightTemple_01_WomanRevealed'
DROPPED = 'LightTemple_01_PedestalReleased'
REVEAL_FLAGS = (REVEALED, *(f'LightTemple_{floor:02d}_SageRevealed' for floor in range(2, 7)))
DROP_FLAGS = (DROPPED, *(f'LightTemple_{floor:02d}_PedestalReleased' for floor in range(2, 7)))
CIRCUIT_FLAGS = tuple(f'LightTemple_{floor:02d}_CircuitCharged' for floor in range(1, 7))
ROUND_FLAGS = (*SWITCH_FLAGS, REVEALED, DROPPED, *MEMORY_FLAGS, *REVEAL_FLAGS[1:], *DROP_FLAGS[1:],
               *ZORA_MEMORY_FLAGS, *GORON_MEMORY_FLAGS, *combat.DEFEAT_FLAGS, *KOKIRI_MEMORY_FLAGS)

# One-shot requests and hatch state must survive a same-floor age reload.
SUPPLIES = ((), MEMORY_FLAGS, ZORA_MEMORY_FLAGS, GORON_MEMORY_FLAGS, KOKIRI_MEMORY_FLAGS, rauru.EXPOSED)
MIRROR_FLOORS = len(SUPPLIES)
RAURU_FLOOR = MIRROR_FLOORS - 1
PRESSURE_FLOORS = RAURU_FLOOR
SWITCH_DONOR = 1607199957418968783
SWITCH_HEIGHT_DONOR = 16307801953552794659
ICE_SWITCH = 18179844149316132602
ICE_LANDING = 8513760029041498297
ICE_ROOM_FLOOR = 15083725867192847458
WEST_ROOMS = (11747553739289439692, 17509129639297155897)
CAPSTAN_DONOR = 10089077959982954475
SHAFT_DONOR = 1972033915652881658
OCCLUSION_HASH = 8122718205418168246
SUN_DONOR = 6341196896176554684
SPIRIT_SOLAR = 'Logic/SpiritTemple_Level_Room_32_Prefab_a8f7.logic.module.ainb'
SPIRIT_MIRROR = 'Logic/SpiritTemple_Level_Room_32_Prefab_f60b.logic.module.ainb'
SPIRIT_RELAY = 'Logic/SpiritTemple_Level_Room_31_Prefab_61d0.logic.module.ainb'
SPIRIT_WALL = 'Logic/SpiritTemple_Level_Room_07_Prefab_7380.logic.module.ainb'
BOOL_COUNT_DONOR = 'Logic/WaterTemple_Level_Room_00_Prefab_5b80.logic.module.ainb'
SPIRIT_AREA = 'Logic/SpiritTemple_Level_Room_32_Prefab_1be1.logic.module.ainb'
FOREST_SWITCH = 'Logic/ForestTemple_Level_Room_17_Prefab_60db.logic.module.ainb'
MOMENTARY_SWITCH = 'Logic/DodongoCavern_Level_Room_02_Prefab_d250.logic.module.ainb'
INACTIVE_MIRROR = 'DormantCenter'
ACTIVE_MIRROR = 'PoweredCenter'
TARGET = 'IceRoomSun'
REQUEST = 'IceRoomReaction'
REVEAL_FRAMES = 12.
REVEAL_SETTLE_FRAMES = 45.
NATIVE_GLOBE_HEIGHT = 2.3
NATIVE_GLOBE_TOP = 3.5


def plate_centers(center, run):
    x, y, z = center
    return ([x - run, y + .1, z - run], [x - run, y + .1, z + run])


def arrival_requirements(floor):
    from light_temple_memories import KOKIRI_TALK_FLAGS

    if floor == 0:
        return (upgrades.WELCOME_COMPLETE,)
    if floor == 4:
        return KOKIRI_TALK_FLAGS
    if floor == RAURU_FLOOR:
        return combat.STALCHILD_FLAGS
    return tuple(enemy.flag for enemy in combat.ENEMIES[floor])


def reset_floor_entry(event, name, floor, following):
    requirements = (upgrades.LOWER_GATE,) if floor == 0 else arrival_requirements(floor)
    # Reset the drop and floor encounter while keeping Sheik's completed welcome.
    reset = (*requirements, REVEAL_FLAGS[floor], DROP_FLAGS[floor])
    return echo.set_flags(event, name, ((flag, False) for flag in reset), following)


def milestones(floor):
    groups = [arrival_requirements(floor)]
    if floor == 4:
        groups.append(tuple(enemy.flag for enemy in combat.ENEMIES[floor]))
    if floor == RAURU_FLOOR:
        groups.append((rauru.SOLVED,))
    groups.extend((flag,) for flag in SUPPLIES[floor])
    return (*groups, (CIRCUIT_FLAGS[floor],), (REVEAL_FLAGS[floor],))


def atmosphere_fog(step, total):
    if step == 0:
        return FOG_BINDING, FOG_NAME, FOG_PATH
    if step == total:
        return THIN_FOG_BINDING, THIN_FOG_NAME, THIN_FOG_PATH
    name = f'LightTemple_Mist_{step}Of{total}'
    return f'MistStage{step}', name, FOG_PATH.replace(FOG_NAME, name)


def atmosphere_light(step):
    return f'FloorLightStage{step}'


def compile_logic(romfs, destination):
    for floor, module in enumerate(MODULES):
        compile_floor_logic(romfs, destination, floor, module)


def compile_floor_logic(romfs, destination, floor, module):
    from ainb import AINB
    from light_temple import DARK_WITNESS, SAGES, SHEIK
    import light_temple_memories as memories

    def read(path):
        return AINB.from_binary((romfs / path).read_bytes()).as_dict()

    graph = read(SPIRIT_RELAY)
    _, actor, and_template, *_ = graph['Nodes']
    capstan, _ = read(SPIRIT_MIRROR)['Nodes']
    request, shaft, or_template, amplifier, delay = (read(SPIRIT_WALL)['Nodes'][index] for index in (2, 8, 9, 10, 13))
    area, observer, *_ = read(SPIRIT_AREA)['Nodes']
    solar = read(SPIRIT_SOLAR)['Nodes'][2]
    _, _, _, write_switch, read_switch, *_ = read(FOREST_SWITCH)['Nodes']
    switch = next(n for n in read(MOMENTARY_SWITCH)['Nodes'] if n['Name'] == 'ActorLogicStepSwitchSteppingOn')
    fog = read(FOG_LOGIC)['Nodes'][7]
    templates = (actor, and_template, write_switch, capstan, solar, request, read_switch, switch,
                 shaft, or_template, amplifier, area, observer, fog, delay)
    if [node['Name'] for node in templates] != [
        'ActorLogicSimpleActor', 'OperateAND', 'TriggerGameDataSetBoolTrue',
        'ActorLogicCapstanMirror', 'ActorLogicSolarSwitch', 'ActorLogicEventRequestActor',
        'HoldGameDataGetBoolSimple', 'ActorLogicStepSwitchSteppingOn', 'ActorLogicSimpleActor', 'OperateOR',
        'ActorLogicLocationalLightParamChangeActor', 'ActorLogicAreaActor', 'HoldActorObserverBySensorHitInfo',
        'ActorLogicSimpleActor', 'HoldGeneralDelayBool',
    ]:
        raise ValueError('Unexpected stock mirror puzzle templates')
    graph.update(Filename=Path(module).stem, Nodes=[], Modules=[], Blackboard={'F32': []})

    def add(template, binding=None):
        node = logic.add_node(graph, template)
        node['Queries'].clear()
        node['Plugs'].clear()
        for slot in node['Parameters']['Inputs'].get('Bool', ()):
            if slot.get('Node Index', -1) >= 0:
                slot.update({'Node Index': -1, 'Output Index': 0, 'Flags': ['Uses Default']})
        if binding:
            name, = [p for p in node['Properties']['String'] if p['Name'] == 'InstanceName']
            name['Default Value'] = binding
        return node

    def output(node, name):
        index, slot = next((i, v) for i, v in enumerate(node['Parameters']['Outputs']['Bool']) if v['Name'] == name)
        slot['Is Output'] = True
        return node['Node Index'], index

    def multisource(node, conditions):
        slot = node['Parameters']['Inputs']['Bool'][0]
        for key in ('Node Index', 'Output Index', 'Flags'):
            slot.pop(key, None)
        slot['Sources'] = [{'Node Index': index, 'Output Index': port, 'Flags': []}
                           for index, port in conditions]
        node['Queries'] = list(dict.fromkeys(index for index, _ in conditions))
        node['Plugs']['Generic'] = [{'Node Index': conditions[0][0], 'Name': 'BoolMulti'}]

    def gate(first, second, *remaining, template=and_template):
        node = add(template)
        multisource(node, (first, second, *remaining))
        return output(node, 'True'), output(node, 'False')

    def controlled(template, binding, enabled, disabled):
        node = add(template, binding)
        logic.bind_bool(node, 'Logic_Create', enabled)
        logic.bind_bool(node, 'Logic_Delete', disabled)
        return node

    def flag_node(template, flag):
        node = add(template)
        node['Parameters']['Inputs']['Int'][0]['Default Value'] = -1
        node['Parameters']['Inputs']['String'][0]['Default Value'] = flag
        return node

    def occupants(binding, *names, layer=None):
        tile = add(area, binding)
        if layer:
            setting = next(p for p in tile['Properties']['String'] if p['Name'] == 'Layer')
            setting['Default Value'] = layer
        sources = []
        for actor_name in names:
            sensor = add(observer)
            sensor['Parameters']['Inputs']['String'][0]['Default Value'] = actor_name
            sensor['Parameters']['Inputs']['Pointer'][0]['Node Index'] = tile['Node Index']
            sensor['Queries'] = [tile['Node Index']]
            tile['Plugs'].setdefault('Generic', []).append({'Node Index': sensor['Node Index'], 'Name': 'SensorHitInfo'})
            sources.append(output(sensor, 'IsHit'))
        return sources[0] if len(sources) == 1 else gate(*sources, template=or_template)[0]

    def deferred(condition, frames):
        timer = add(delay)
        timer['Parameters']['Inputs']['Float'][0]['Default Value'] = frames
        logic.bind_bool(timer, 'Bool', condition)
        return output(timer, 'Bool')

    revealed = output(flag_node(read_switch, REVEAL_FLAGS[floor]), 'Bool')
    dropped = output(flag_node(read_switch, DROP_FLAGS[floor]), 'Bool')
    done, standing = gate(dropped, dropped)
    menu = output(flag_node(read_switch, spell.REQUESTED), 'Bool')
    open_menu, _ = gate(menu, standing)
    logic.bind_bool(add(request, spell.REQUEST), 'EventRequestTrigger', open_menu)
    active_echo = output(flag_node(read_switch, echo.ACTIVE), 'Bool')
    visible_echo = output(flag_node(read_switch, echo.VISIBLE), 'Bool')
    from forest_temple_warp import FLAG_GATE_DONOR

    age = next(n for n in read(FLAG_GATE_DONOR)['Nodes'] if n['Name'] == 'HoldIsChildhoodOrAdulthood')
    era = add(age)
    child = output(era, 'Childhood')
    adult = gate(child, child)[1]
    spirit_enabled, spirit_hidden = gate(active_echo, standing)
    controlled(actor, 'SummonedSage', spirit_enabled, spirit_hidden)
    spirit_present, _ = gate(active_echo, visible_echo, standing)
    departing = output(flag_node(read_switch, echo.TRANSFER_READY), 'Bool')
    transfer_now, _ = gate(departing, standing)
    logic.bind_bool(add(request, echo.RETURN_REQUEST), 'EventRequestTrigger', transfer_now)

    exposures = [output(flag_node(read_switch, flag), 'Bool') for flag in SUPPLIES[floor]]
    if floor == RAURU_FLOOR:
        optics_solved = output(flag_node(read_switch, rauru.SOLVED), 'Bool')
        controlled(actor, rauru.UPPER, standing, done)
        captured_in_lane = output(flag_node(read_switch, rauru.ECHO_SHADOW), 'Bool')
        spirit_shadow, _ = gate(spirit_present, captured_in_lane)
        live_shadow = output(flag_node(read_switch, rauru.LANE_OCCUPIED), 'Bool')
        blocked, clear = gate(spirit_shadow, live_shadow, template=or_template)
        full_ray, no_full_ray = gate(clear, standing)
        controlled(actor, rauru.LOWER, full_ray, no_full_ray)
        reflection = output(add(solar, rauru.X1), 'LightHit')
        at_shield = output(flag_node(read_switch, rauru.REFLECTION_LANE), 'Bool')
        add(solar, rauru.X2)
        matched, _ = gate(standing, adult, blocked, at_shield, reflection)
        logic.bind_bool(flag_node(write_switch, rauru.SOLVED), 'IsDrive', deferred(matched, rauru.SOLVE_FRAMES))
        for link, exposed in zip(rauru.LINKS, exposures, strict=True):
            _, unexposed = gate(exposed, exposed)
            present, _ = gate(optics_solved, unexposed, standing)
            controlled(actor, link, present, exposed)

    if floor == RAURU_FLOOR:
        lamps = [gate(exposed, optics_solved, standing) for exposed in exposures]
        powered, _ = gate(*(on for on, _ in lamps))
    else:
        pressure = []
        for index, side in enumerate(SIDES):
            unlocked, locked = gate(exposures[index], standing) if exposures else (standing, done)
            plate = controlled(switch, side + 'Plate', unlocked, locked)
            body = occupants(side + 'PadSensor', 'Player', layer='Player')
            under_spirit = output(flag_node(read_switch, echo.STONE_PLATES[index]), 'Bool')
            spirit_weight, _ = gate(spirit_present, under_spirit)
            weighted, _ = gate(body, spirit_weight, template=or_template)
            pressed, _ = gate(unlocked, weighted)
            logic.bind_bool(plate, 'BootUp', pressed)
            pressure.append(pressed)
        powered, unpowered = gate(*pressure)
        lamps = [(powered, unpowered)] * len(SIDES)

    for side, glow, (on, off) in zip(SIDES, ALCOVE_GLOWS, lamps, strict=True):
        for suffix in ('Shaft', 'Beam'):
            controlled(shaft, side + suffix, on, off)
        logic.bind_bool(add(amplifier, glow), 'ChangeParam', on)
        add(capstan, side + 'Globe')

    def gate_chime(opened):
        cue = next(n for n in read(SHORT_CUE_DONOR)['Nodes'] if n['Name'] == 'TriggerGeneralStartReadRiddle')
        logic.bind_bool(add(cue), 'IsDrive', opened)

    requirements = tuple(output(flag_node(read_switch, flag), 'Bool') for flag in arrival_requirements(floor))
    arrival_open, arrival_closed = gate(*(requirements * 2 if len(requirements) == 1 else requirements))
    for binding in combat.ARENA_BINDINGS:
        controlled(actor, binding, arrival_closed, arrival_open)
    gate_chime(arrival_open)
    if floor in (0, 2):
        powered, _ = gate(powered, arrival_open)
    if floor == 0:
        add(actor, SHEIK)  # Keep native Logic_Create on even after Sheik's welcome has been completed.

    defeated = []
    if floor == 1:
        enemy_template, = [n for n in read(combat.POE_LOGIC)['Nodes'] if n['Name'] == combat.POE_NODE]
    elif floor == 2:
        enemy_template, = [n for n in read(combat.TENTACLE_LOGIC)['Nodes'] if n['Name'] == combat.TENTACLE_NODE]
    elif floor == 4:
        stalfos, = [n for n in read(combat.STALFOS_LOGIC)['Nodes'] if n['Name'] == 'ActorLogicSimpleEnemy']
        bubble, = [n for n in read(combat.BUBBLE_LOGIC)['Nodes'] if n['Name'] == 'ActorLogicEnemyBubbleBase']
    else:
        enemy_template = actor
    for enemy in combat.ENEMIES.get(floor, ()):
        cleared = output(flag_node(read_switch, enemy.flag), 'Bool')
        defeated.append(cleared)
        _, pending = gate(cleared, cleared)
        if floor == 4:
            enemy_template = stalfos if enemy == combat.STALFOS else bubble
            pending, _ = gate(pending, arrival_open)
        fighter = add(enemy_template, enemy.binding)
        logic.bind_bool(fighter, 'Logic_Create', pending)
        if enemy in combat.POES:
            appear, = [slot for slot in fighter['Parameters']['Inputs']['Bool'] if slot['Name'] == 'IsAppearWhenCreate']
            appear['Default Value'] = True
        death = output(fighter, 'Dead')
        if floor == 2:
            death, _ = gate(death, child)
        logic.bind_bool(flag_node(write_switch, enemy.flag), 'IsDrive', death)
    if floor == 4:
        side_open, side_closed = gate(*defeated)
        for binding in combat.SIDE_ROOM_BINDINGS:
            controlled(actor, binding, side_closed, side_open)
        gate_chime(side_open)
    if floor == RAURU_FLOOR:
        stalchild = next(n for n in read(combat.STALFOS_LOGIC)['Nodes'] if n['Name'] == 'ActorLogicSimpleEnemy')
        pending_stalchildren = []
        for binding, flag in zip(combat.STALCHILD_BINDINGS, combat.STALCHILD_FLAGS, strict=True):
            down = output(flag_node(read_switch, flag), 'Bool')
            _, pending = gate(down, down)
            pending_stalchildren.append(pending)
            fighter = add(stalchild, binding)
            logic.bind_bool(fighter, 'Logic_Create', pending)
            logic.bind_bool(flag_node(write_switch, flag), 'IsDrive', output(fighter, 'Dead'))
        under_attack, _ = gate(*pending_stalchildren, template=or_template)
        navi_balloon.logic_request(graph, romfs, navi_balloon.STALCHILDREN, deferred(under_attack, 45.))
        gate_chime(optics_solved)
        for exposed in exposures:
            gate_chime(exposed)

    for witness in memories.FLOORS.get(floor, ()):
        if witness.false_memory:
            exposed = exposures[SUPPLIES[floor].index(witness.false_memory[2])]
            _, present = gate(exposed, exposed)
            if floor == KOKIRI_FLOOR:
                present, _ = gate(present, side_open)
            controlled(actor, witness.actor, present, deferred(exposed, memories.WITNESS_DELETE_FRAMES))

    if floor == RAURU_FLOOR:
        unlocked, locked = gate(optics_solved, *exposures, standing)
        dormant, no_dormant = gate(locked, standing)
        controlled(actor, INACTIVE_MIRROR, dormant, no_dormant)
        controlled(capstan, ACTIVE_MIRROR, unlocked, locked)
    else:
        # Players can set the center mirror even while the light circuit is off.
        controlled(capstan, ACTIVE_MIRROR, standing, done)
    for name in (DAIS, EMBLEM, TRAP):
        logic.bind_bool(add(actor, name), 'Logic_Delete', dropped)
    logic.bind_bool(add(actor, DROP_MASK), 'Logic_Create', done)
    shadow = controlled(actor, DARK_WITNESS, standing, done)
    arriving = output(add(solar, TARGET), 'LightHit')
    reflected = tuple(output(add(solar, name), 'LightHit') for name in SIDE_REFLECTIONS)
    sides_hit, _ = gate(*reflected)
    # The reveal records a successful hit from both sides and keeps the
    # effect visible as the shafts switch off during the drop.
    glowing, dark = gate(sides_hit, revealed, template=or_template)
    controlled(actor, ROTATOR_MAGIC, glowing, dark)
    beam_on_shadow, _ = gate(powered, arriving, *reflected)
    logic.bind_bool(flag_node(write_switch, REVEAL_FLAGS[floor]), 'IsDrive', beam_on_shadow)
    charged = output(flag_node(read_switch, CIRCUIT_FLAGS[floor]), 'Bool')
    _, uncharged = gate(charged, charged)
    new_charge, _ = gate(powered, uncharged)
    logic.bind_bool(flag_node(write_switch, CIRCUIT_FLAGS[floor]), 'IsDrive', new_charge)
    # Save the beam hit immediately so losing power cannot undo it.
    settled = deferred(revealed, REVEAL_SETTLE_FRAMES)
    hold_ray, _ = gate(settled, standing)
    controlled(shaft, WITNESS_RAY, hold_ray, done)

    # The Water Temple uses this counter to match the number of completed
    # conditions. The fog and light use the same count regardless of order.
    count_template, compare_template = (read(BOOL_COUNT_DONOR)['Nodes'][index] for index in (32, 33))
    if (count_template['Name'], compare_template['Name']) != ('OperateBoolCount', 'OperateCompareInt'):
        raise ValueError('Unexpected stock progress counter templates')
    completed = []
    for flags in milestones(floor):
        values = [settled if flag == REVEAL_FLAGS[floor] else output(flag_node(read_switch, flag), 'Bool')
                  for flag in flags]
        completed.append(gate(*values)[0] if len(values) > 1 else values[0])
    count = add(count_template)
    multisource(count, completed)
    total = len(completed)
    for step in range(total + 1):
        compare = add(compare_template)
        actual, expected = compare['Parameters']['Inputs']['Int']
        actual['Node Index'] = count['Node Index']
        expected['Default Value'] = step
        compare['Queries'] = [count['Node Index']]
        compare['Plugs']['Int'] = [{'Node Index': count['Node Index'], 'Name': 'Int_A'}]
        stage = output(compare, 'Equal')
        binding, _, _ = atmosphere_fog(step, total)
        _, no_stage = gate(stage, stage)
        controlled(fog, binding, stage, no_stage)
        logic.bind_bool(add(amplifier, atmosphere_light(step)), 'ChangeParam', stage)
    logic.bind_bool(add(fog, VEIL), 'Logic_Delete', settled)
    logic.bind_bool(add(amplifier, WITNESS_GLOW), 'ChangeParam', settled)
    complete, _ = gate(deferred(settled, REVEAL_FRAMES), standing)
    sage = controlled(actor, SAGES[floor][0], complete, done)
    cast_ready, _ = gate(complete, output(shadow, 'Logic_Alive'), output(sage, 'Logic_Alive'))
    logic.bind_bool(add(request, REQUEST), 'EventRequestTrigger', deferred(cast_ready, 12.))

    binary = AINB.from_dict(graph).to_binary()
    if AINB.from_binary(binary).to_binary() != binary:
        raise ValueError('Light Temple mirror logic failed its round trip')
    (destination / Path(module).name).write_bytes(binary)


def fog_params(config, target, maps, resource, raw, api, *, emission_scale=1.):
    donor, = [a for a in api.byml.loads(raw(FOG_SOURCE_SCENE))['Actors'] if a['Hash'] == FOG_SOURCE_HASH]
    if donor['Gyaml'] != FOG or donor['Dynamic']['FogParams'] != FOG_SOURCE_NAME:
        raise ValueError('Unexpected Water Temple fog reference')
    path = FOG_PATH.replace(FOG_NAME, FOG_SOURCE_NAME)
    stock = raw(path)
    params = api.byml.loads(stock)
    for layer, (start, end) in zip(('Fog1Params', 'Fog2Params'), config['far_fade_m'], strict=True):
        params[layer].update(FarFadeStart=start, FarFadeEnd=end)
        params[layer]['FarDensity'] *= config['far_density_scale']
        params[layer]['EmissionRate']['A'] *= emission_scale
    params['Fog2Params']['NearDensity'] = config['near_density']
    maps[target] = api.byml.dumps(params)
    resource.need(target, len(maps[target]) + max(resource.get(path) - len(stock), 8192))
    return dict(source_scene=FOG_SOURCE_SCENE, source_hash=FOG_SOURCE_HASH, source_params=path,
                clear_logic_donor=FOG_LOGIC)


def add_globe_lights(lighting, layout, maps, resource, raw, api):
    from lake_details import place_points, point_template

    positions = {}
    for side in SIDES:
        x, y, z = layout['sides'][side]['globe']['position']
        yaw = layout['sides'][side]['globe']['rotation'][1]
        positions[side] = api.local_offset([x, y + 3.05, z], [0., yaw, 0.], [0., 0., .7])
    place_points(lighting, ({'setting': GLOBE_POINT, 'lights': [
        {'name': 'LightTemple_01_Globe_' + side, 'position': position} for side, position in positions.items()
    ]},), point_template(raw, api), raw, api)
    maps[GLOBE_POINT] = api.byml.dumps(dict(Name='Light Temple Alcoves', Intensity=23., SourceRadius=.8,
                                          IsEnableExposure=False, IsUseColorTemperature=True, ColorTemperature=4600.))
    resource.need(GLOBE_POINT, len(maps[GLOBE_POINT]) + 8192)
    witness = layout['witness']['light_position']
    place_points(lighting, ({'setting': WITNESS_POINT, 'lights': [
        {'name': WITNESS_GLOW + '_Point', 'position': witness}
    ]},), point_template(raw, api), raw, api)
    maps[WITNESS_POINT] = api.byml.dumps(dict(Name='Light Temple Sage', Intensity=18., SourceRadius=1.4,
                                            IsEnableExposure=False, IsUseColorTemperature=True, ColorTemperature=5100.))
    resource.need(WITNESS_POINT, len(maps[WITNESS_POINT]) + 8192)

    donor = api.byml.loads(raw(api.LIGHT_SCENE.format('SpiritTemple')))['GroupSetting']['Amplifier']
    room = donor['PlacementSetting']['Amplifier_Room07']
    placements = {name: dict(room, SearchHash=name, Position=api.fmt.f3(position),
                             AmplifierLightSetting=api.fmt.work(AMPLIFIER_SETTING))
                  for name, position in zip((*ALCOVE_GLOWS, WITNESS_GLOW), (*positions.values(), witness), strict=True)}
    atmosphere = layout['atmosphere']
    placements[FLOOR_GLOW] = dict(room, SearchHash=FLOOR_GLOW, IsSetPositionDirect=True,
                                 Position=api.fmt.f3(atmosphere['center']),
                                 AmplifierLightSetting=api.fmt.work(FLOOR_GLOW_SETTING))
    size = [axis / 2. for axis in atmosphere['scale']]
    maps[FLOOR_GLOW_SETTING] = api.byml.dumps(dict(
        InitAmplifyCoef=atmosphere['initial_brightness'], Rot=api.fmt.f3([0.] * 3),
        Scale=api.fmt.f3([axis + 6. for axis in size]),
        StartChangeDist=api.fmt.f3([axis + 2. for axis in size]),
        EndShangeDist=api.fmt.f3([axis + 6. for axis in size])))
    resource.need(FLOOR_GLOW_SETTING, len(maps[FLOOR_GLOW_SETTING]) + 8192)
    lighting['GroupSetting']['Amplifier'] = dict(donor, PlacementSetting=placements)
    maps[AMPLIFIER_SETTING] = api.byml.dumps(dict(
        InitAmplifyCoef=.05, Rot=api.fmt.f3([0.] * 3), Scale=api.fmt.f3([3., 3., 3.]),
        StartChangeDist=api.fmt.f3([1.5, 1.5, 1.5]), EndShangeDist=api.fmt.f3([3., 3., 3.])))
    resource.need(AMPLIFIER_SETTING, len(maps[AMPLIFIER_SETTING]) + 8192)


def prepare_windows(maps, tables, resource, raw, api):
    source, = [a for a in api.byml.loads(raw(WINDOW_PANEL_SCENE))['Actors'] if a['Hash'] == WINDOW_PANEL_HASH]
    if source['Gyaml'] != WINDOW_PANEL_SOURCE:
        raise ValueError('Unexpected gold panel donor')
    pack, asset = api.static_props.make(WINDOW_PANEL, WINDOW_PANEL_SOURCE, None, tables, resource, raw, api,
                                       radii={'calc': 24., 'display': 40., 'load': 56.})
    maps.update(pack)
    asset.update(source_scene=WINDOW_PANEL_SCENE, source_hash=WINDOW_PANEL_HASH)
    window_placements = {a['Hash']: a for a in api.byml.loads(raw(WINDOW_SCENE))['Actors'] if a['Hash'] in WINDOW_HASHES}
    windows = {side: window_placements[key] for side, key in zip(SIDES, WINDOW_HASHES, strict=True)}
    if any(a['Gyaml'] != WINDOW_SOURCE for a in windows.values()):
        raise ValueError('Unexpected Forest Temple alcove window donor')
    models = {a['__RowId']: a for a in tables[api.fmt.ACTORINFO] if a['__RowId'] in (WINDOW_PANEL_SOURCE, WINDOW_SOURCE)}
    return asset, windows, models[WINDOW_PANEL_SOURCE], models[WINDOW_SOURCE]


def fill_window(side, yaw, config, assets, prop, api):
    panel_asset, windows, panel, frame = assets
    window = windows[side]
    rotation = [0., yaw, 0.]
    panel_rotation = [math.pi / 2., yaw, 0.]
    frame_lo, frame_hi = frame['ModelAabbMin'], frame['ModelAabbMax']
    panel_lo, panel_hi = panel['ModelAabbMin'], panel['ModelAabbMax']
    width, height = [frame_hi[k] - frame_lo[k] + 2. * config['border_m'] for k in 'XY']
    depth = config['depth_m']
    panel_scale = [target / (panel_hi[k] - panel_lo[k]) for k, target in zip('XYZ', (width, depth, height), strict=True)]
    frame_center = [(frame_lo[k] + frame_hi[k]) / 2. for k in 'XY']
    midpoint = api.local_offset(window['Translate'], rotation, [*frame_center, 0.05])
    recenter = [-(panel_lo[k] + panel_hi[k]) * scale / 2. for k, scale in zip('XYZ', panel_scale, strict=True)]
    panel_position = api.local_offset(midpoint, panel_rotation, recenter)
    gold = prop(WINDOW_PANEL, side + 'WindowPanel', panel_position, panel_rotation, scale=panel_scale, bind=False)
    emblem_position = api.local_offset(midpoint, rotation, [0., 0., depth / 2. + .025])
    size = config['emblem_scale']
    emblem = prop(EMBLEM, side + 'WindowEmblem', emblem_position, rotation, scale=[size, size, .35], bind=False)
    return dict(panel=dict(panel_asset, **gold), emblem=emblem, center=midpoint, source_scene=WINDOW_SCENE,
                source_actor=WINDOW_SOURCE, source_hash=window['Hash'])


def prepare(config, maps, tables, resource, raw, api):
    from ainb import AINB
    from encounters import clone_pack
    from light_temple import add_shell
    from light_temple_decor import REPEATED_PROP_HEADROOM

    pack, dormant = api.static_props.make(DORMANT, MIRROR, MIRROR + '__Physical', tables, resource, raw, api)
    maps.update(pack)
    donor_dais, = [a for a in api.byml.loads(raw(DAIS_SCENE))['Actors'] if a['Hash'] == DAIS_HASH]
    if donor_dais['Gyaml'] != DAIS_SOURCE:
        raise ValueError('Unexpected Light Temple pedestal donor')
    files, dais_asset = add_shell(DAIS, DAIS_SOURCE, tables, resource, raw, api,
                                  {'calc': 40., 'display': 65., 'load': 80.})
    maps.update(files)
    dais_asset.update(source_hash=DAIS_HASH, source_scene=DAIS_SCENE, source_actor=DAIS_SOURCE,
                      collision_shape=DAIS_SHAPE)
    model, = [actor for actor in tables[api.fmt.ACTORINFO] if actor['__RowId'] == DAIS_SOURCE]
    dais_height = model['ModelAabbMax']['Y']
    window_assets = prepare_windows(maps, tables, resource, raw, api)
    pack, emblem_asset = api.static_props.make(EMBLEM, EMBLEM_SOURCE, None, tables, resource, raw, api,
                                               instance_headroom=REPEATED_PROP_HEADROOM)
    maps.update(pack)

    pack, data = clone_pack(SWITCH_SOURCE, resource, tables, raw, api, lambda *_: None, name=FLOOR_SWITCH)
    maps[pack] = data

    common = api.zstool.Sarc(raw(spell.GLOBAL_AI))

    def hidden_receiver(source, components, param, private, *, name=SAGE_RECEIVER):
        def hide_model(binary):
            data = AINB.from_binary(binary).as_dict()
            data['Filename'] = name + '.root'
            graph = echo.Graph(data, common)
            root = graph.nodes[data['Commands'][0]['Root Node Index']]
            visibility = graph.native('Common.event.root', 'OneShotGameModelControllerSetVisible', IsVisible=False)
            root['Plugs']['Child'].append({'Node Index': visibility['Node Index'], 'Name': ''})
            for node in graph.nodes:
                if node['Name'] == 'OneShotXLinkSearchAndEmit':
                    for pin in node['Parameters']['Inputs']['Bool']:
                        if pin['Name'] in ('ELinkCall', 'SLinkCall'):
                            pin['Default Value'] = False
            return graph.binary()

        root = private(f'AI/{source}.root.ainb', hide_model)
        components['AIInfoRef'] = '?' + param(components['AIInfoRef'][1:], lambda info: info.update(
            RootAIRef=f'Work/AI/Root/{Path(root).stem}.ain'))

    pack, data = clone_pack(SUN, resource, tables, raw, api, hidden_receiver, name=SAGE_RECEIVER)
    maps[pack] = data

    def reflection_receiver(source, components, param, private):
        hidden_receiver(source, components, param, private, name=REFLECTION_RECEIVER)
        # Keep the native chemical receiver and remove the solid body from the beam path.
        parent = 'Obj_SolarSwitch_A_01'
        base = api.paths(parent)
        paths = api.paths(source)

        def remove_body(controller):
            controller.pop('ControllerEntityNamePathAry')
            controller.pop('RigidBodyEntityNamePathAry')

        controller = param(paths['controller'], remove_body, donor=base['controller'])
        physics = param(paths['physics'], lambda data: data.update(ControllerSetPath=api.fmt.work(controller)),
                        donor=base['physics'])
        components['PhysicsRef'] = '?' + physics

    pack, data = clone_pack(SUN, resource, tables, raw, api, reflection_receiver, name=REFLECTION_RECEIVER)
    maps[pack] = data
    clear_shaft = api.zstool.Sarc(raw(f'Pack/Actor/{OCCLUSION_DONOR}.pack.zs'))
    material_path = f'Component/ChemicalParam/{OCCLUSION_DONOR}.game__component__ChemicalParam.bgyml'
    material = api.byml.loads(clear_shaft.read(material_path))['Object'][0]['ChemicalMaterial']

    def open_shaft(source, components, param, private):
        def aim_below_ceiling(data):
            data['Object'][0].update(ChemicalMaterial=material,
                                     LightRadiateLength=config['shaft_height_m'] + .1, LightRadiateRadius=1.35)
        components['ChemicalRef'] = '?' + param(components['ChemicalRef'][1:], aim_below_ceiling)

    pack, data = clone_pack(OCCLUSION_DONOR, resource, tables, raw, api, open_shaft, name=SHAFT)
    maps[pack] = data

    def hold_on_witness(source, components, param, private):
        def frame_beam(data):
            data['Object'][0].update(LightRadiateLength=WITNESS_RAY_LENGTH,
                                     LightRadiateRadius=WITNESS_RAY_RADIUS, IgnorePhysPause_ForLightRadiate=True)
        components['ChemicalRef'] = '?' + param(components['ChemicalRef'][1:], frame_beam)

    pack, data = clone_pack(OCCLUSION_DONOR, resource, tables, raw, api, hold_on_witness, name=WITNESS_RAY)
    maps[pack] = data

    rauru.prepare(config['rauru'], maps, tables, resource, raw, api)
    mirror = api.zstool.Sarc(raw(f'Pack/Actor/{MIRROR}.pack.zs'))
    capstan = api.byml.loads(mirror.read(f'GameParameter/CapstanParam/{MIRROR}.game__object__CapstanParam.bgyml'))
    ray = api.byml.loads(mirror.read(f'Component/ChemicalParam/{MIRROR}.game__component__ChemicalParam.bgyml'))
    for module in MODULES:
        maps[module] = (talk.ASSETS / Path(module).name).read_bytes()
        resource.need(module, len(maps[module]) + 65536)
    return (dormant, dais_asset, emblem_asset, dais_height, window_assets, capstan['PushPerLap'],
            ray['Object'][0]['LightRadiateLength'])


def build(static, area, floor_index, config, combat_config, infill, stock, forest_path, advance, spell_menu, sage,
          used, srts, maps, assets, resource, raw, api):
    from lake_details import place
    from light_temple import (DARK_MAGIC_LOCATOR_HASH, DARK_MAGIC_LOCATOR_SCENE, DARK_MAGIC_LOCATOR_SOURCE,
                              DARK_WITNESS, DARK_WITNESS_HASH, DARK_WITNESS_MAGIC, DARK_WITNESS_SCENE,
                              DARK_WITNESS_SOURCE)

    dormant, dais_asset, emblem_asset, dais_height, window_assets, mirror_steps, beam_range = assets
    ice_landing = stock[ICE_LANDING]
    if (ice_landing['Gyaml'], ice_landing.get('Name')) != ('DestinationAnchor', 'PL_Point01'):
        raise ValueError('Unexpected Forest Temple ice platform reference')

    spirit_path = SPIRIT.replace('_Static', '_Dynamic')
    spirit = {a['Hash']: a for scene in (SPIRIT, spirit_path) for a in api.byml.loads(raw(scene))['Actors']}
    deku = {a['Hash']: a for a in api.byml.loads(raw(BEAM_SCENE))['Actors']}
    switch_scene = {a['Hash']: a for a in api.byml.loads(raw(SWITCH_SCENE))['Actors']}
    donors = ((SWITCH_SOURCE, SWITCH_DONOR, SWITCH_SCENE, switch_scene, '__Physical, __Button'),
              (MIRROR, CAPSTAN_DONOR, SPIRIT, spirit, '__Physical, __Chemical'),
              (STOCK_SHAFT, SHAFT_DONOR, SPIRIT, spirit, None),
              (OCCLUSION_DONOR, OCCLUSION_HASH, spirit_path, spirit, None),
              (BEAM, BEAM_HASH, BEAM_SCENE, deku, None),
              (AMPLIFIER, AMPLIFIER_HASH, SPIRIT, spirit, None),
              (SUN, SUN_DONOR, SPIRIT, spirit, 'Obj_SolarSwitch_A_01__Chemical'))
    for source, hash_, _, actors, _ in donors:
        if actors[hash_]['Gyaml'] != source:
            raise ValueError(f'Unexpected Light Temple puzzle donor {source}')

    references = []

    def prop(actor, name, position, rotation=None, dynamic=None, scale=None, *, bind=True):
        result = place(static, actor, area + '/' + name, position, rotation or [0.] * 3,
                       scale or [1.] * 3, used, srts, api)
        if dynamic:
            static['Actors'][-1]['Dynamic'] = dynamic
        if bind:
            references.append({'Id': name, 'Path': name, 'Reference': api.byml.U64(result['hash'])})
        return result

    x, floor, z = infill['center']
    pedestal = config['pedestal']
    rise = pedestal['rise_m']
    top = floor + rise
    base = [x, top, z]
    turns = config['initial_globe_turns'][floor_index]
    step = math.tau / mirror_steps
    west = [0., -math.pi / 2, 0.]
    side_floor = stock[SWITCH_HEIGHT_DONOR]['Translate'][1]
    vertical = [math.pi / 2, 0., 0.]
    pairs = {}
    plates = plate_centers(infill['center'], config['plate_run_m'])
    for side, sign, anchor, glow, plate_pos in zip(SIDES, (-1, 1), WEST_ROOMS, ALCOVE_GLOWS, plates, strict=True):
        run = config['side_run_m']
        side_pos = [x - run, side_floor, z + sign * run]
        stock_room = stock[anchor]['Translate']
        if math.dist([side_pos[0], side_pos[2]], [stock_room[0], stock_room[2]]) > 2.4:
            raise ValueError('A side globe left its angled Forest Temple room')
        aim = math.atan2(x - side_pos[0], z - side_pos[2])
        globe = prop(MIRROR, side + 'Globe', side_pos, [0., aim - turns[side] * step, 0.])
        plate_parts = {}
        if floor_index < PRESSURE_FLOORS:
            plate = prop(FLOOR_SWITCH, side + 'Plate', plate_pos, [0., aim, 0.])
            px, py, pz = plate['position']
            pad = prop('Area', side + 'PadSensor', [px, py + .54, pz], [0., aim, 0.], scale=[.9, 1.5, .9])
            plate_parts.update(plate=plate, pad_sensor=pad)
        shaft = prop(SHAFT, side + 'Shaft', [side_pos[0], side_pos[1] + config['shaft_height_m'], side_pos[2]],
                     vertical)
        beam = prop(BEAM, side + 'Beam', shaft['position'], scale=[.50, .48, .50])
        prop(AMPLIFIER, glow, side_pos, dynamic={
            'LightSearchHash01': glow, 'AmplifyCoef01': 3.0, 'TransitionFrame01': 25.,
        })
        window = fill_window(side, aim, config['alcove_window'], window_assets, prop, api)
        pairs[side] = dict(globe=globe, shaft=shaft, beam=beam, window=window, room_anchor=anchor, **plate_parts)
        toward_side = [0., aim - math.pi, 0.]
        position = api.local_offset([x, side_floor + NATIVE_GLOBE_HEIGHT, z], toward_side, [0., 0., 2.6])
        pairs[side]['reflection_receiver'] = prop(REFLECTION_RECEIVER, side + 'Reflection', position, toward_side)

    span = pedestal['horizontal_scale']
    foot_y = floor - pedestal['sink_m']
    carved_top = top + pedestal['sword_slot_overlap_m']
    dais = prop(DAIS, DAIS, [x, foot_y, z], scale=[span, (carved_top - foot_y) / dais_height, span])
    emblem = prop(EMBLEM, EMBLEM, [x, top + pedestal['emblem_lift_m'], z], [-math.pi / 2, 0., 0.],
                  scale=[pedestal['emblem_scale'], pedestal['emblem_scale'], .13])
    references.append({'Id': TRAP, 'Path': TRAP, 'Reference': api.byml.U64(infill['hash'])})
    references.append({'Id': DROP_MASK, 'Path': DROP_MASK,
                       'Reference': api.byml.U64(infill['drop_backing']['mask']['hash'])})
    beam_y = base[1] + NATIVE_GLOBE_HEIGHT
    ice = stock[ICE_SWITCH]
    if ice['Gyaml'] != 'Obj_EyeSwitch_A_02':
        raise ValueError('Unexpected Forest Temple ice-room anchor')
    target_x, _, target_z = ice['Translate']
    target_pos = [target_x - config['target_wall_gap_m'], beam_y, target_z]
    center_heading = math.atan2(target_pos[0] - x, target_pos[2] - z)
    rotation = [0., center_heading - turns['center'] * step, 0.]
    off = prop(DORMANT, INACTIVE_MIRROR, base, rotation) if floor_index == RAURU_FLOOR else None
    center = prop(MIRROR, ACTIVE_MIRROR, base, rotation)
    target = prop(SAGE_RECEIVER, TARGET, target_pos, ice['Rotate'])
    request = prop('EventRequestActor', REQUEST, target_pos, dynamic={'RequestEventName': talk.event_name(advance)})
    spell_request = prop('EventRequestActor', spell.REQUEST, base,
                         dynamic={'RequestEventName': talk.event_name(spell_menu)})
    echo_request = prop('EventRequestActor', echo.RETURN_REQUEST, base,
                        dynamic={'RequestEventName': talk.event_name(echo.return_flow(area))})
    gallery = stock[combat.GALLERY_CENTER]['Translate']
    spirit = echo.spirit_actor(sage[0])
    spirit_placement = prop(spirit, 'SummonedSage', [gallery[0], floor - 4., gallery[2]])
    wx, _, _ = ice_landing['Translate']
    actor, source, *_ = sage
    witness_y = stock[ICE_ROOM_FLOOR]['Translate'][1] + .02
    witness = prop(actor, actor, [wx - 2.9, witness_y, target_z], west)
    witness.update(actor=actor, source_actor=source, source_pack=f'Pack/Actor/{source}.pack.zs',
                   light_position=[wx - 5.0, witness_y + 2.6, target_z + .85])
    shadow = prop(DARK_WITNESS, DARK_WITNESS, [wx, beam_y - 1.1, target_z], west)
    magic = prop(DARK_WITNESS_MAGIC, DARK_WITNESS_MAGIC, [wx, beam_y, target_z], west, bind=False)
    magic.update(actor=DARK_WITNESS_MAGIC, source_actor=DARK_MAGIC_LOCATOR_SOURCE,
                 source_scene=DARK_MAGIC_LOCATOR_SCENE, source_hash=DARK_MAGIC_LOCATOR_HASH, collision_shape=None)
    # Stop the cutscene ray at Dark Link, before the real puzzle receiver.
    ray_start = [wx - WITNESS_RAY_LENGTH, beam_y, target_z]
    if target_x - config['target_wall_gap_m'] <= wx + WITNESS_RAY_RADIUS:
        raise ValueError('The cutscene beam would reach the puzzle receiver')
    witness_ray = prop(WITNESS_RAY, WITNESS_RAY, ray_start, [0., math.pi / 2., 0.])
    witness_ray.update(actor=WITNESS_RAY, source_actor=OCCLUSION_DONOR,
                       source_scene=spirit_path, source_hash=OCCLUSION_HASH,
                       impact=[wx, beam_y, target_z], length_m=WITNESS_RAY_LENGTH, radius_m=WITNESS_RAY_RADIUS)
    donor, = [a for a in api.byml.loads(raw(DARK_WITNESS_SCENE))['Actors'] if a['Hash'] == DARK_WITNESS_HASH]
    if donor['Gyaml'] != DARK_WITNESS_SOURCE:
        raise ValueError('Unexpected Dark Link display donor')
    shadow.update(actor=DARK_WITNESS, source_actor=DARK_WITNESS_SOURCE,
                  source_pack=f'Pack/Actor/{DARK_WITNESS_SOURCE}.pack.zs', source_scene=DARK_WITNESS_SCENE,
                  source_hash=DARK_WITNESS_HASH, platform_scene=forest_path, platform_anchor=ICE_LANDING,
                  collision_shape=None)

    def anchor(name, position, rotation, *, instance=None):
        result = place(static, 'DestinationAnchor', area + '/' + name, position, rotation, [1.] * 3, used, srts, api)
        static['Actors'][-1]['Name'] = instance or name
        return result

    side_room = rauru.build(config['rauru'], prop, raw, api) if floor_index == RAURU_FLOOR else None
    if side_room:
        positions = config['rauru']['link_positions']
        side_room['links'] = []
        for actor, flag, position, other in zip(rauru.LINKS, rauru.EXPOSED, positions, reversed(positions), strict=True):
            yaw = math.atan2(other[0] - position[0], other[2] - position[2])
            side_room['links'].append(dict(prop(actor, actor, position, [0., yaw, 0.]), actor=actor, exposed=flag))
    gate_actor = upgrades.GATE if floor_index == 0 else combat.GATE
    encounter = combat.arrival_gate(combat_config, stock, prop, raw, api, gate_actor=gate_actor)
    encounter.update(combat.add(floor_index, combat_config, static, stock, prop, anchor, raw, api))
    stalchildren = combat.place_stalchildren(prop, gallery, combat_config, raw, api) if side_room else None
    prop(AMPLIFIER, WITNESS_GLOW, witness['light_position'], dynamic={
        'LightSearchHash01': WITNESS_GLOW, 'AmplifyCoef01': 1.0, 'TransitionFrame01': 18.,
    })
    fog = config['fog']
    progress = milestones(floor_index)
    total = len(progress)
    stages = []
    low, high = fog['brightness']
    dense, thin = fog['dense'], fog['thin']
    for step in range(total + 1):
        fraction = step / total
        brightness = low + (high - low) * fraction
        density = fog['initial_density_scale'] * (1. - fraction) + thin['density_fraction'] * fraction
        light = prop(AMPLIFIER, atmosphere_light(step), fog['center'], dynamic={
            'LightSearchHash01': FLOOR_GLOW, 'AmplifyCoef01': brightness,
            'TransitionFrame01': float(fog['light_transition_frames']),
        })
        binding, name, path = atmosphere_fog(step, total)
        params = {key: dense[key] * density for key in ('near_density', 'far_density_scale')}
        params['far_fade_m'] = [[a + (b - a) * fraction for a, b in zip(old, new, strict=True)]
                               for old, new in zip(dense['far_fade_m'], thin['far_fade_m'], strict=True)]
        mist = prop(FOG, binding, fog['center'], dynamic={'FogParams': name}, scale=fog['scale'])
        mist.update(fog_params(params, path, maps, resource, raw, api, emission_scale=fog['emission_scale']),
                    params=path)
        stages.append(dict(completed=step, brightness=brightness, light_fraction=brightness / high,
                           fog_fraction=density, light=light, mist=mist))
    atmosphere = dict(stages=stages, milestones=progress, center=fog['center'], scale=fog['scale'],
                      initial_brightness=fog['brightness'][0], light_setting=FLOOR_GLOW_SETTING)
    veil = prop(FOG, VEIL, [wx, shadow['position'][1] + .9, target_z],
                dynamic={'FogParams': VEIL}, scale=[3.4, 2.8, 3.])
    veil.update(fog_params(fog['witness'], VEIL_PATH, maps, resource, raw, api), params=VEIL_PATH)
    module = MODULES[floor_index]
    group = api.windmill_elevator.fresh_id(area + '/MirrorsLogic', used)
    static.setdefault('AiGroups', []).append({'Hash': group, 'Logic': logic.work_path(module),
                                              'References': references})
    return dict(request=request, spell=spell_request,
                event=talk.event_name(advance), group=int(group), target=target,
                echo=dict(spirit=dict(spirit_placement, actor=spirit, source_actor=source,
                                      placement_source_scene=forest_path,
                                      placement_source_hash=stock[combat.GALLERY_CENTER]['Hash'], collision_shape=None),
                          return_request=echo_request),
                **({'encounter': encounter} if encounter else {}),
                **({'stalchildren': stalchildren} if stalchildren else {}),
                **({'rauru': side_room} if side_room else {}),
                target_source=dict(scene=forest_path, hash=ICE_SWITCH),
                puzzle=dict(module=module, sides=pairs, dormant=off, center=center,
                            mirror_steps=mirror_steps, beam_range=beam_range,
                            dormant_asset=dormant, supply_flags=SUPPLIES[floor_index], atmosphere=atmosphere,
                            mist=stages[0]['mist'], thin_mist=stages[-1]['mist'],
                            simultaneous_switches=floor_index < PRESSURE_FLOORS,
                            pedestal=dict(dais, asset=dais_asset, surface_y=top, carved_top_y=carved_top,
                                          emblem=dict(emblem_asset, **emblem)),
                            witness=dict(witness, shadow=shadow, veil=veil, beam=witness_ray, magic=magic),
                            donors=[dict(actor=a, hash=h, scene=path, collision_shape=shape)
                                    for a, h, path, _, shape in donors]))
