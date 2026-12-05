"""Volvagia's airborne rockfall encounter in the Fire Temple blueprint room."""
from pathlib import Path
import zlib

import character_talk as talk
import fortress_visit as graphs
import pedestal_quest as quest

STOCK = 'Enemy_DungeonBoss_Volvagia'
ACTOR = 'HousingEncounter_Volvagia'
ROCKS = 'Obj_FallingRockManager_A_03'
ROCK_INSTANCE = 'HousingEncounter_VolvagiaRocks'
ROOM_CENTER = 15299156458899307718
CEILING = 15662498142993907821
STOCK_BOSS = 2161486807533192031
STOCK_ROCKS = 12822720980913961
LOGIC = 'HousingEncounter_Volvagia.logic.module'
LOGIC_DONOR = 'Logic/Enemy_DungeonBoss_Volvagia_Main_e0cf.logic.module.ainb'
BRAIN = ACTOR + '.brain.root'
ACTION = ACTOR + '.action.root'
SEQUENCE = ACTOR + '_LandBattle.actionseq.root'
FLIGHT = ACTOR + '.action.airborne.module'
FLY_DONOR = 'DungeonBossVolvagia.action.firebreathattack.module'
STOCK_SEQUENCE = STOCK + '_LandBattle.actionseq.root'


def edit(components, param, private, api):
    def actor_component(key, change):
        components[key] = '?' + param(components[key].removeprefix('?'), change)

    def boss_params(table):
        def no_story(params):
            params['EventStartParameters'] = {}
            params['IsEnableBossSlowEffect'] = False

        def no_credit(params):
            params.update(DefeatedNumGameDataHash=api.byml.U32(0), DefeatedNumGameDataName='',
                          IsIncrementDefeatedNumOnDeath=False)

        for key, change in (('DungeonBossCommonParam', no_story), ('EnemyCommonParam', no_credit)):
            refs = table['Components']
            refs[key] = '?' + param(refs[key].removeprefix('?'), change)

    def bsa(settings):
        def scheduler(data):
            stock = f'Game/BSA/ActionSeqContainer/{STOCK}_LandBattle.game__bsa__ActionSeqContainer.bgyml'
            battle, = [verb for verb in data['BrainVerbs'] if verb['ActionSeqContainer'] == api.fmt.work(stock)]

            def sequence(container):
                action, = container['ActionSeqs']
                action['AinPath'] = action['AinPath'].replace(STOCK_SEQUENCE, SEQUENCE)

            battle['ActionSeqContainer'] = api.fmt.work(param(stock, sequence))

        for field, module in (('BrainAinPath', 'brain.root'), ('ActionSlotMainAin', 'action.root')):
            path = private(f'AI/{STOCK}.{module}.ainb',
                           lambda _: (talk.ASSETS / f'{ACTOR}.{module}.ainb').read_bytes())
            settings[field] = 'Work/AI/Root/Enemy/' + Path(path).stem + '.ain'
        path = f'BSA/SchedulerParam/{STOCK}.game__bsa__SchedulerParam.bgyml'
        settings['SchedulerParamPath'] = api.fmt.work(param(path, scheduler))
        settings['UtilityAinPath'] = ''

    actor_component('GameParameterTableRef', boss_params)
    actor_component('BSARef', bsa)
    private(f'AI/{STOCK_SEQUENCE}.ainb', lambda _: (talk.ASSETS / f'{SEQUENCE}.ainb').read_bytes())
    private(f'AI/{STOCK}.action.airborne.module.ainb', lambda _: (talk.ASSETS / f'{FLIGHT}.ainb').read_bytes(),
            donor=f'AI/{FLY_DONOR}.ainb')


def place(scene, layout, place_actor, group, presence, output, resource):
    stock = {a['Hash']: a for a in scene['Actors']}
    center, ceiling = stock[ROOM_CENTER], stock[CEILING]
    if (center['Gyaml'], ceiling['Gyaml']) != ('DungeonRoomCenterAnchor', 'Land_FireTemple_08_Ceiling_A_01'):
        raise ValueError('Unexpected Fire Temple blueprint room geometry')
    x, y, z = center['Translate']
    sky_y = y + layout['flight_height_m']
    rock_y = ceiling['Translate'][1] - layout['rock_height_below_ceiling_m']
    radius = layout['orbit_radius_m']
    if not y < sky_y < rock_y < ceiling['Translate'][1] or not 0 < radius <= layout['rock_radius_m']:
        raise ValueError('Volvagia and the rockfall must fit below the blueprint room ceiling')
    room = {'DefaultDungeonRoomIndex': quest.FIRE_UPPER_ROOM}

    def add(label, actor, position, **params):
        return place_actor(scene, label, actor, position, Dynamic=dict(room, **params), Presence=presence)

    def reference(source, label, target):
        source['Links'] = [{'Gyaml': 'Reference', 'Name': label, 'Src': source['Hash'], 'Dst': target['Hash']}]

    orbit = add('VolvagiaCenter', 'DestinationAnchor', (x, sky_y, z))
    dragon = add('Volvagia', ACTOR, (x + radius, sky_y, z), IsStartForceBattle=True, Drop__DropTable='None')
    reference(dragon, 'RoomCenter', orbit)
    # The manager arms a falling rock below its reference height. Let rocks
    # hit on the upper chest platform as well as the bottom of the room.
    rock_limit = add('VolvagiaRockAnchor', 'DestinationAnchor', (x, sky_y, z))
    manager = stock[STOCK_ROCKS]
    if manager['Gyaml'] != ROCKS or stock[STOCK_BOSS]['Gyaml'] != STOCK:
        raise ValueError('Unexpected stock Volvagia or falling-rock manager')
    rock_params = dict(manager['Dynamic'], FallIntervalFrameMin=32., FallIntervalFrameMax=52.,
                       FallRangeXZ=layout['rock_radius_m'], Shadow_TransHeight=rock_y - y,
                       TargetAdvFrame=24., RockScale=.75)
    rocks = add('VolvagiaRocks', ROCKS, (x, rock_y, z), **rock_params)
    reference(rocks, 'Reference', rock_limit)
    group(scene, 'Volvagia', f'Logic/Module/{ACTOR}/{LOGIC}.ain', ((ACTOR, dragon), (ROCK_INSTANCE, rocks)))
    path = f'Logic/{LOGIC}.ainb'
    data = (talk.ASSETS / Path(path).name).read_bytes()
    output[path] = data
    resource.need(path, len(data) + 65536)
    return {'actor': ACTOR, 'hash': int(dragon['Hash']), 'donor_actor': STOCK, 'donor_hash': STOCK_BOSS,
            'shapes': [STOCK + '_Cct_Standing', STOCK + '_TgtHead'], 'room': quest.FIRE_UPPER_ROOM,
            'position': dragon['Translate'], 'orbit_center': orbit['Translate'], 'orbit_radius_m': radius,
            'rock_actor': ROCKS, 'rock_hash': int(rocks['Hash']), 'rock_donor_hash': STOCK_ROCKS,
            'rock_height': rock_y, 'rock_radius_m': layout['rock_radius_m'], 'logic': path, 'age': 'child'}


def children(node, *indices):
    node['Plugs']['Child'] = [{'Name': '', 'Node Index': index} for index in indices]


def replace_input(node, name, *, value=None, source=-1, port=0):
    slot, = [slot for slots in node['Parameters']['Inputs'].values() for slot in slots if slot['Name'] == name]
    if value is not None:
        slot['Default Value'] = value
    for key in ('Blackboard Index', 'Expression Index'):
        slot.pop(key, None)
    slot.update({'Node Index': source, 'Output Index': port, 'Flags': ['Uses Default'] if source < 0 else []})
    if source >= 0:
        node['Queries'].append(source)
        node['Plugs'].setdefault('Generic', []).append({'Name': name, 'Node Index': source})


def flight_graph(load, radius):
    flight = load(FLY_DONOR)['Nodes']
    rock = load('DungeonBossVolvagia.action.rockfallattack.module')['Nodes']
    jump = load('DungeonBossVolvagia.action.fallrockjumpout.module')['Nodes']
    sequence = load(STOCK_SEQUENCE)['Nodes']
    graph = talk.graph(f'{FLIGHT}.ainb', 'Root')
    graph['Nodes'].clear()

    def add(template):
        node = graphs.add_node(graph, template)
        node.update(Flags=[flag for flag in node['Flags'] if flag != 'Is Root Node'], Queries=[], Plugs={})
        return node

    def split(template, enter, update, leave):
        template['Plugs']['Child'] = [{'Name': name, 'Node Index': node['Node Index']}
                                      for name, node in zip(('Enter', 'Update', 'Leave'), (enter, update, leave), strict=True)]

    def simultaneous(*nodes):
        action = add(flight[43])
        children(action, *(node['Node Index'] for node in nodes))
        return action

    def signal(name, value):
        node = add(rock[20])
        replace_input(node, 'PlugName', value=name)
        replace_input(node, 'Bool', value=value)
        return node

    def signals(value):
        return simultaneous(signal('FallRockActivate', value), signal('FallRockEffectActivate', value))

    def timer(frames):
        node = add(flight[105])
        duration, = [p for p in node['Properties']['Float'] if p['Name'] == 'BaseFrameTime']
        duration['Default Value'] = float(frames)
        return node

    root = add(rock[31])
    root['Flags'] = ['Is Root Node']
    invincible = add(talk.node(FLIGHT, 1, 'UserDefined', 'OneShotLifeSetInvincible',
                              inputs={'Bool': [talk.input_value('Bool', True)]},
                              props={'Bool': [talk.prop('ExecuteEveryFrame', False)]}))
    enter = simultaneous(add(jump[8]), add(sequence[22]), add(flight[76]), add(flight[140]), invincible)
    center = add(flight[50])['Node Index']
    xyz = add(flight[9])
    replace_input(xyz, 'Vector', source=center)
    circle = add(flight[49])
    replace_input(circle, 'CenterPos', source=center)
    replace_input(circle, 'Height', source=xyz['Node Index'], port=1)
    replace_input(circle, 'Radius', value=radius)
    replace_input(circle, 'AngularSpeed', value=.75)
    position = add(flight[28])
    heading = add(flight[51])
    replace_input(heading, 'StartPosition', source=position['Node Index'])
    replace_input(heading, 'TargetPosition', source=circle['Node Index'])
    heading['Properties']['Bool'][0]['Default Value'] = False
    body = add(flight[52])
    move = add(flight[48])
    replace_input(move, 'AngularVelocityScale', value=1.)
    replace_input(move, 'LinearVelocity', value=7.)
    replace_input(move, 'LerpRate', value=.125)
    replace_input(move, 'TargetDir', source=heading['Node Index'])
    replace_input(move, 'RigidBodyEntity', source=body['Node Index'])

    burst = add(rock[31])
    split(burst, signals(True), timer(260), signals(False))
    cadence = add(sequence[30])
    cadence['Properties'] = talk.sequence(True)
    children(cadence, timer(120)['Node Index'], burst['Node Index'])
    split(root, enter, simultaneous(add(flight[38]), move, cadence), signals(False))
    return graph


def compile_assets(romfs, layout):
    from ainb import AINB
    from build_row import zsmod, zstool

    dictionaries = zsmod.dicts_by_id(romfs / 'Pack/ZsDic.pack.zs')
    raw = zsmod.unzs((romfs / f'Pack/Actor/{STOCK}.pack.zs').read_bytes(), dictionaries)[0]
    pack = zstool.Sarc(raw)

    def load(stem):
        return AINB.from_binary(pack.read(f'AI/{stem}.ainb')).as_dict()

    brain = load(STOCK + '.brain.root')
    brain['Filename'] = BRAIN
    nodes = brain['Nodes']
    # Enter the native Battle verb directly, and keep player perception.
    # The stock death-event request and territory return are bypassed.
    children(nodes[15], 17, 16, 18, 22, 40)
    children(nodes[0], 2)
    children(nodes[26], 30)

    sequence = load(STOCK_SEQUENCE)
    sequence['Filename'] = SEQUENCE
    nodes = sequence['Nodes']
    nodes[27]['Plugs']['Child'][0]['Node Index'] = 21
    nodes[14]['Plugs']['Child'][0]['Node Index'] = 7  # HoverBasicAttack

    action = load(STOCK + '.action.root')
    action['Filename'] = ACTION
    command, = [cmd for cmd in action['Commands'] if cmd['Name'] == 'HoverBasicAttack']
    node = action['Nodes'][command['Root Node Index']]
    stock_module = node['Name']
    module, = [m for m in action['Modules'] if m['Path'] == stock_module + '.ainb']
    node['Name'], module['Path'] = FLIGHT, FLIGHT + '.ainb'

    native = AINB.from_binary((romfs / LOGIC_DONOR).read_bytes()).as_dict()
    logic = dict(native, Filename=LOGIC, Nodes=[], Blackboard={'F32': []}, Modules=[],
                 **{'Blackboard ID': zlib.crc32(LOGIC.encode()), 'Replacement Table': []})
    stock_boss, stock_rocks, stock_invert = (native['Nodes'][i] for i in (0, 8, 9))
    boss = graphs.add_node(logic, stock_boss)
    boss.update(Queries=[], Plugs={})
    boss['Properties']['String'][0]['Default Value'] = ACTOR
    for name in ('Logic_Create', 'Logic_Delete'):
        replace_input(boss, name)
    invert = graphs.add_node(logic, stock_invert)
    # The boss remains node 0, as it is in the donor. Remap the manager's
    # second source to the transplanted inverse node.
    rocks = graphs.add_node(logic, stock_rocks)
    rocks['Properties']['String'][0]['Default Value'] = ROCK_INSTANCE
    graphs.bind_bool(rocks, 'IsFadeRockFire', (invert['Node Index'], 0))

    for graph in (brain, sequence, action, flight_graph(load, layout['orbit_radius_m']), logic):
        binary = AINB.from_dict(graph).to_binary()
        if AINB.from_binary(binary).as_dict()['Nodes'] != graph['Nodes']:
            raise ValueError(f'{graph["Filename"]} failed its round-trip check')
        (talk.ASSETS / f'{graph["Filename"]}.ainb').write_bytes(binary)
